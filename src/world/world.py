"""The world for one simulation: the local population, the calendar, the
nearby competitors and the user's business.

The simulation engine (Phase 4) runs on a World. This module also works out
the size of the local market and a naive "fair share" baseline: what the
business would sell if customers split evenly between every option open at
that hour. The engine's result should be read against that baseline.
"""
from dataclasses import dataclass, field
from datetime import date

import numpy as np
import pandas as pd
import yaml

from .business import Business
from .calendar import build_calendar, next_monday
from .competitors import make_competitors
from .hours import hourly_demand, open_fraction


def load_config(path="config/world.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def category_spend(agents: pd.DataFrame, category: str, cfg: dict) -> pd.Series:
    """Each agent's weekly spending on the category, from Layer B and C columns."""
    sources = cfg["categories"][category]["spend_sources"]
    return sum(agents[col] * share for col, share in sources.items())


@dataclass
class Area:
    """The real suburbs a business draws on, and how well the residents could be matched to them."""
    codes: list
    names: list
    adults: int                    # aged 15+, 2021 Census
    effective_residents: int
    quality: str                   # good, fair or rough
    gaps: dict = field(default_factory=dict)
    skipped: list = field(default_factory=list)


def estimated_competitors(adults: int, category: dict) -> int:
    """How many places of this kind an area of this size usually has (NSW average), not counting yours."""
    return int(max(0, min(60, round(adults / category["adults_per_outlet"]) - 1)))


PLACE = {"greater_sydney": "Greater Sydney", "rest_of_nsw": "regional NSW"}


def check_suburbs(business, suburbs) -> None:
    """The chosen suburbs exist, and sit in the business's location (Greater Sydney or regional NSW)."""
    from .business import BusinessError
    unknown = [c for c in business.suburbs if c not in suburbs.index]
    if unknown:
        raise BusinessError("The business has problems:\n- suburbs: no NSW suburb with the code " + ", ".join(unknown))
    if "region" not in suburbs:
        return
    elsewhere = suburbs.loc[business.suburbs]
    elsewhere = elsewhere[elsewhere["region"] != business.location]
    if len(elsewhere):
        names, region = ", ".join(elsewhere["name"]), elsewhere["region"].iloc[0]
        raise BusinessError(f"The business has problems:\n- suburbs: {names} {'is' if len(elsewhere) == 1 else 'are'} "
                            f"in {PLACE.get(region, region)}, but the location is {PLACE.get(business.location, business.location)}. "
                            "Choose suburbs in the same location, or change the location.")


@dataclass
class World:
    business: Business
    agents: pd.DataFrame          # the residents in the catchment, with a weight each
    competitors: list
    calendar: pd.DataFrame
    cfg: dict
    area: Area = None             # set when the business chose real suburbs

    @classmethod
    def build(cls, business, agents, cfg, start: date = None, weeks: int = None, seed: int = None) -> "World":
        area = None
        rivals = business.competitors_nearby
        if business.suburbs:
            # every resident, reweighted to match the chosen suburbs' Census counts
            from src.population import reweight
            suburbs, _ = reweight.load(cfg.get("suburbs_dir", "data/processed/suburbs"))
            check_suburbs(business, suburbs)
            fit = reweight.fit_for(agents, business.suburbs, cfg.get("suburbs_dir", "data/processed/suburbs"))
            local = agents.assign(weight=fit.weights)
            local = local[local["weight"] > 0].reset_index(drop=True)
            area = Area(codes=list(business.suburbs), names=[suburbs.loc[c, "name"] for c in business.suburbs],
                        adults=int(suburbs.loc[business.suburbs, "adults"].sum()),
                        effective_residents=fit.effective_residents, quality=fit.quality(), gaps=fit.gaps,
                        skipped=fit.skipped)
            if rivals is None:
                adults = business.catchment_adults or area.adults
                rivals = estimated_competitors(adults, cfg["categories"][business.category])
        else:
            local = agents[agents["location"] == business.location].reset_index(drop=True)
        if local.empty:
            raise ValueError(f"no agents live in {business.location}")
        return cls(business=business, agents=local,
                   competitors=make_competitors(business.location, business.category, cfg, seed, n=rivals),
                   calendar=build_calendar(start or next_monday(), weeks or cfg["simulation_weeks"], cfg),
                   cfg=cfg, area=area)

    @classmethod
    def load(cls, business_path, agents_path="data/processed/agents.csv", config_path="config/world.yaml",
             start: date = None, weeks: int = None, seed: int = None) -> "World":
        cfg = load_config(config_path)
        return cls.build(Business.load(business_path, cfg), pd.read_csv(agents_path, keep_default_na=False),
                         cfg, start, weeks, seed)

    # ---------------------------------------------------------------- market size
    @property
    def category(self) -> dict:
        return self.cfg["categories"][self.business.category]

    def catchment_adults(self) -> int:
        """Adults within reach: the owner's number if they gave one; otherwise the business plus
        its nearby competitors, times the number of NSW adults per outlet of this kind (an
        average trade area, not a count of a real place)."""
        if self.business.catchment_adults:
            return int(self.business.catchment_adults)
        if self.area is not None:
            return self.area.adults
        return int((len(self.competitors) + 1) * self.category["adults_per_outlet"])

    def people_per_agent(self) -> float:
        return self.catchment_adults() / self.agents["weight"].sum()

    def weekly_category_visits(self) -> float:
        """Visits per week to all businesses of this category, by people in the catchment."""
        spend = category_spend(self.agents, self.business.category, self.cfg) * self.agents["weight"]
        return float(spend.sum() / self.category["reference_spend_per_person"] * self.people_per_agent())

    def fair_share_baseline(self) -> pd.DataFrame:
        """Per day: category visits in the catchment, and the business's share if
        every open option got an equal share of each hour's customers."""
        hourly = hourly_demand(self.business.category, self.cfg)
        weekly = self.weekly_category_visits()
        rows = []
        for day in self.calendar.itertuples(index=False):
            visits = weekly / 7 * getattr(day, f"demand_{self.business.category}")
            mine = open_fraction(self.business.opening_hours[day.day])
            others = sum(open_fraction(c.opening_hours[day.day]) for c in self.competitors)
            share = np.divide(mine, mine + others, out=np.zeros(24), where=(mine + others) > 0)
            rows.append({"date": day.date, "week": day.week, "day": day.day, "public_holiday": day.public_holiday,
                         "category_visits": visits, "fair_share_visits": float(visits * (hourly * share).sum())})
        out = pd.DataFrame(rows)
        out["fair_share_sales"] = out["fair_share_visits"] * self.business.average_spend_per_person
        return out

    def market_summary(self) -> dict:
        base = self.fair_share_baseline()
        weeks = base.groupby("week")[["fair_share_visits", "fair_share_sales"]].sum()
        spend = category_spend(self.agents, self.business.category, self.cfg)
        b = self.business
        out = {
            "agents in this location": len(self.agents),
            "nearby competitors": len(self.competitors),
            "catchment (adults)": self.catchment_adults(),
            "real people per agent": round(self.people_per_agent(), 1),
            "category spend per adult per week": f"${spend.mean():,.2f}",
            "category visits per week in catchment": round(self.weekly_category_visits()),
            "fair-share visits per week (median week)": round(weeks["fair_share_visits"].median()),
            "fair-share sales per week (median week)": f"${weeks['fair_share_sales'].median():,.0f}",
        }
        if b.fixed_costs_weekly:
            out["weekly fixed costs"] = f"${b.weekly_fixed_costs():,.0f}"
            out["break-even sales per week"] = f"${b.break_even_weekly_sales(self.cfg):,.0f}"
        holidays = self.calendar[self.calendar["public_holiday"] != ""]
        out["public holidays in the run"] = ", ".join(f"{h.public_holiday} ({h.date:%a %d %b})"
                                                      for h in holidays.itertuples()) or "none"
        return out
