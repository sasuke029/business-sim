"""Repeated runs and what they add up to.

Every number is reported as a median and a range (10th to 90th percentile)
across runs with different seeds, as the project plan requires.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.population.background import region_of
from .simulate import REASON_TEXT, simulate

SEGMENTS = {"age": "age", "income": "income_quintile", "household": "household_type",
            "background": "background_region", "delivery app user": "uses_delivery_apps",
            "looks for halal": "diet_halal", "vegetarian": "diet_vegetarian"}
REASON_EXTRA = {"not_aware": "had not heard of it", "closed_then": "it was closed when they wanted to buy",
                "no_delivery": "wanted delivery and it is not on the apps"}


def _range(values) -> dict:
    v = np.asarray(values, float)
    return {"median": float(np.median(v)), "low": float(np.percentile(v, 10)), "high": float(np.percentile(v, 90))}


@dataclass
class Results:
    runs: list
    world: object

    @classmethod
    def run(cls, world, ecfg, n_runs=None, first_seed=0, progress=None) -> "Results":
        runs = []
        for k in range(n_runs or ecfg["runs"]):
            runs.append(simulate(world, ecfg, seed=first_seed + k))
            if progress:
                progress(k + 1)
        return cls(runs, world)

    # ---------------------------------------------------------------- weekly
    def weekly(self) -> pd.DataFrame:
        cols = ["visits", "new_customers", "sales"]
        per_run = [r.daily.groupby("week")[cols].sum().assign(aware_share=r.daily.groupby("week")["aware_share"].last())
                   for r in self.runs]
        stacked = pd.concat(per_run, keys=range(len(per_run)), names=["run", "week"])
        out = stacked.groupby("week").agg(["median", lambda s: s.quantile(0.1), lambda s: s.quantile(0.9)])
        out.columns = [f"{c}_{s}" for c, s in zip(out.columns.get_level_values(0),
                                                   ["median", "low", "high"] * (len(out.columns) // 3))]
        base = self.world.fair_share_baseline().groupby("week")["fair_share_sales"].sum()
        out["fair_share_sales"] = base
        return out.round(2)

    # ---------------------------------------------------------------- headline
    def summary(self) -> dict:
        b, cfg = self.world.business, self.world.cfg
        weeks = [r.daily.groupby("week")["sales"].sum() for r in self.runs]
        last4 = [w.iloc[-4:].mean() for w in weeks]
        total = [w.sum() for w in weeks]
        w = self.world.agents["weight"].to_numpy(float)        # people each agent stands for (relative)

        def share(mask, among):
            return float(np.average(mask[among], weights=w[among])) if among.any() else 0.0

        customers = [float(w[r.agents["visits"].to_numpy() > 0].sum()) * r.people_per_agent for r in self.runs]
        repeat = [share(r.agents["visits"].to_numpy() > 1, r.agents["visits"].to_numpy() > 0) for r in self.runs]
        aware = [float(r.daily["aware_share"].iloc[-1]) for r in self.runs]
        satisfied = [share(r.agents["mean_satisfaction"].to_numpy() > 0, r.agents["visits"].to_numpy() > 0)
                     for r in self.runs]
        out = {
            "runs": len(self.runs),
            "weekly sales, last 4 weeks": _range(last4),
            "total sales, all weeks": _range(total),
            "people who bought at least once": _range(customers),
            "repeat rate (customers who came back)": _range(repeat),
            "satisfied customers": _range(satisfied),
            "aware of the business by the end": _range(aware),
            "fair-share weekly sales (baseline)": float(self.world.fair_share_baseline()
                                                        .groupby("week")["fair_share_sales"].sum().median()),
        }
        if b.fixed_costs_weekly:
            be = b.break_even_weekly_sales(cfg)
            out["break-even weekly sales"] = be
            out["runs at or above break-even in the last 4 weeks"] = float(np.mean([x >= be for x in last4]))
        return out

    # ---------------------------------------------------------------- who bought
    def segments(self) -> pd.DataFrame:
        """For each group: share of the local population, share of customers, and
        an index (100 = buys in proportion to its size)."""
        a = self.world.agents.copy()
        a["background_region"] = a["cultural_background"].map(region_of) if "cultural_background" in a else "unknown"
        rows = []
        w = a["weight"].astype(float)
        for label, col in SEGMENTS.items():
            if col not in a:
                continue
            groups = a[col].astype(str)
            pop = w.groupby(groups).sum() / w.sum()
            pop = pop[pop > 0].sort_values(ascending=False)
            shares = []
            for r in self.runs:
                bought = r.agents["visits"].to_numpy() > 0
                got = w[bought].groupby(groups[bought]).sum()
                shares.append((got / got.sum() if got.sum() else got).reindex(pop.index).fillna(0))
            cust = pd.concat(shares, axis=1).median(axis=1)
            for group in pop.index:
                rows.append({"segment": label, "group": group, "population_share": round(pop[group], 3),
                             "customer_share": round(cust[group], 3),
                             "index": round(100 * cust[group] / pop[group]) if pop[group] else np.nan})
        return pd.DataFrame(rows)

    # ---------------------------------------------------------------- why not
    def reasons(self) -> pd.DataFrame:
        """Why agents bought elsewhere when they wanted this kind of food:
        share of those occasions per reason, median across runs."""
        shares = []
        for r in self.runs:
            d = r.decisions[r.decisions["outcome"] == "went_elsewhere"]
            shares.append(d["reason"].value_counts(normalize=True))
        out = pd.concat(shares, axis=1).fillna(0).median(axis=1).sort_values(ascending=False)
        text = {**REASON_TEXT, **REASON_EXTRA}
        return pd.DataFrame({"reason": out.index, "share": out.round(3).to_numpy(),
                             "meaning": [text.get(k, k) for k in out.index]})

    def awareness_sources(self) -> pd.Series:
        w = self.world.agents["weight"].astype(float).to_numpy()
        shares = []
        for r in self.runs:
            heard = r.agents["aware_source"].to_numpy() != ""
            s = pd.Series(w[heard]).groupby(r.agents["aware_source"].to_numpy()[heard]).sum()
            shares.append(s / s.sum() if s.sum() else s)
        return pd.concat(shares, axis=1).fillna(0).median(axis=1).sort_values(ascending=False).round(3)
