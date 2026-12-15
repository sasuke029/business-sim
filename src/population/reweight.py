"""Reweighting the 2,000 residents to match a real area.

The residents were built to match NSW as a whole. For a chosen set of suburbs, each
resident gets a weight so that, together, they match those suburbs' Census counts:
age by sex, income, work, household role and country of birth (raking, also called
iterative proportional fitting, the method that built the population). Nobody new is
created and nobody's details change; a resident who is typical of the area counts for
more, one who is unusual there counts for less.

Weights are capped (no resident counts for more than CAP times the average), so a few
people can't stand for a whole suburb. The price is that unusual areas are matched less
exactly; `fit` reports how far off each table is, and `effective_residents` how many
residents effectively carry the result (fewer means rougher results).
"""
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from .suburbs import MARGINS, OUT, agent_cells

CAP = 8.0            # most any resident can count for, in multiples of the average
FLOOR = 0.02         # residents weighted below this are left out of the simulation
ITERATIONS = 100


@dataclass
class Fit:
    weights: np.ndarray                      # one per agent, mean 1 over the kept agents (0 = left out)
    effective_residents: int                 # (sum w)^2 / sum w^2
    gaps: dict = field(default_factory=dict)  # per table: share of the area's adults placed in the wrong cell
    unreachable: float = 0.0                 # share of adults in cells no resident belongs to
    skipped: list = field(default_factory=list)  # tables left out because the Census has (almost) nobody in them

    @property
    def worst_gap(self) -> float:
        return max(self.gaps.values()) if self.gaps else 0.0

    def quality(self) -> str:
        """good, fair or rough: how closely the reweighted residents can stand for the area."""
        if self.effective_residents >= 400 and self.worst_gap <= 0.05:
            return "good"
        if self.effective_residents >= 150 and self.worst_gap <= 0.12:
            return "fair"
        return "rough"


@lru_cache
def load(directory=str(OUT)) -> tuple[pd.DataFrame, pd.DataFrame]:
    d = Path(directory)
    if not (d / "suburbs.csv").exists():
        raise FileNotFoundError(f"No suburb data in {d}. Build it with: python -m src.population.suburbs")
    suburbs = pd.read_csv(d / "suburbs.csv", index_col="code")
    margins = pd.read_csv(d / "margins.csv", index_col="code")
    return suburbs, margins


def targets_for(codes: list[str], directory=str(OUT)) -> pd.Series:
    """The Census counts of the chosen suburbs added together."""
    _, margins = load(directory)
    missing = [c for c in codes if c not in margins.index]
    if missing:
        raise KeyError(f"unknown suburb codes: {missing}")
    return margins.loc[codes].sum()


def rake(agents: pd.DataFrame, targets: pd.Series, cap: float = CAP, iterations: int = ITERATIONS) -> Fit:
    cells = agent_cells(agents)
    total = float(targets[[c for c in targets.index if c.startswith("age_sex:")]].sum())
    n = len(agents)
    w = np.full(n, total / n)
    groups, skipped = {}, []
    for m in MARGINS:
        t = targets[[c for c in targets.index if c.startswith(m + ":")]]
        t.index = [c.split(":", 1)[1] for c in t.index]
        # e.g. the household table counts private homes only, so it is empty for a university
        # campus, a nursing home or an army base: match the other tables instead
        if t.sum() < 0.5 * total:
            skipped.append(m)
            continue
        groups[m] = (cells[m].to_numpy(), t)
    for _ in range(iterations):
        before = w.copy()
        for m, (codes, t) in groups.items():
            current = pd.Series(w).groupby(codes).sum()
            factor = (t.reindex(current.index).fillna(0) / current).replace([np.inf, -np.inf], 0).fillna(0)
            new = w * pd.Series(codes).map(factor).fillna(0).to_numpy()
            if new.sum() <= 0:              # nobody left: this table contradicts the others, skip it this round
                continue
            # cells with people in the area but no resident like them can't be matched: keep the total right
            w = new * total / new.sum()
        w = np.minimum(w, cap * total / n)
        w *= total / w.sum()
        if np.abs(w - before).max() <= 1e-6 * total / n:
            break

    gaps, unreachable = {}, 0.0
    for m, (codes, t) in groups.items():
        got = pd.Series(w).groupby(codes).sum().reindex(t.index).fillna(0)
        gaps[m] = round(float((got - t).abs().sum() / 2 / total), 3) if total else 0.0
        present = set(codes)
        unreachable = max(unreachable, float(t[[c not in present for c in t.index]].sum() / total) if total else 0.0)
    rel = w / w.mean()
    rel[rel < FLOOR] = 0.0
    rel = rel / rel[rel > 0].mean()
    eff = int(round(rel.sum() ** 2 / (rel ** 2).sum()))
    return Fit(weights=rel, effective_residents=eff, gaps=gaps, unreachable=round(unreachable, 3), skipped=skipped)


@lru_cache(maxsize=256)
def _cached(agents_key: int, codes: tuple, directory: str):
    return rake(_AGENTS[agents_key], targets_for(list(codes), directory))


_AGENTS: dict[int, pd.DataFrame] = {}


def fit_for(agents: pd.DataFrame, codes: list[str], directory=str(OUT)) -> Fit:
    """Raking is quick (well under a second) but the same areas come up again and again."""
    key = id(agents)
    _AGENTS[key] = agents
    return _cached(key, tuple(sorted(codes)), directory)
