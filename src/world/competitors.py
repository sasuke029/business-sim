"""Typical competitors near a new business.

Agents have no street address, so a business does not compete with every
cafe in NSW. It competes with a set of nearby competitors whose number, kind,
price, quality, cuisine and features are drawn from config/world.yaml.
"""
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import numpy as np

from .hours import DAYS, coverage, format_range, parse_week

if TYPE_CHECKING:                      # pandas is only imported when a table is asked for
    import pandas as pd


@dataclass
class Competitor:
    name: str
    category: str
    cuisine: str
    archetype: str
    price_index: float
    quality: float
    features: list
    channels: list
    opening_hours: dict = field(repr=False)

    def coverage(self, day: str, cfg) -> float:
        return coverage(self.opening_hours[day], self.category, cfg)

    def has_delivery(self) -> bool:
        return "delivery_apps" in self.channels


def _pick(rng, shares: dict) -> str:
    names = list(shares)
    p = np.array([shares[n] for n in names], dtype=float)
    return names[rng.choice(len(names), p=p / p.sum())]


def typical_count(location: str, category: str, cfg: dict) -> int:
    return int(cfg["competitors"]["nearby"][location][category])


def make_competitors(location: str, category: str, cfg: dict, seed: int = None, n: int = None) -> list:
    """`n` nearby competitors (the business owner's number), or the typical number for the area."""
    c = cfg["competitors"]
    rng = np.random.default_rng(cfg["seed"] if seed is None else seed)
    n = typical_count(location, category, cfg) if n is None else n
    archetypes = c["archetypes"][category]
    cuisines = c["cuisine_mix"][category][location]
    out = []
    for i in range(1, n + 1):
        kind = _pick(rng, {k: v["share"] for k, v in archetypes.items()})
        a = archetypes[kind]
        cuisine = _pick(rng, cuisines)
        features = [f for f, p in a.get("features", {}).items() if rng.random() < p]
        if rng.random() < c["halal_by_cuisine"].get(cuisine, 0.0):
            features.append("halal")
        channels = ["walk_in"] + (["delivery_apps"] if rng.random() < a.get("delivery", 0.0) else [])
        out.append(Competitor(
            name=f"{category.title()} {i} ({kind}, {cuisine.replace('_', ' ')})",
            category=category, cuisine=cuisine, archetype=kind,
            price_index=round(float(max(0.4, rng.normal(*a["price_index"]))), 2),
            quality=round(float(np.clip(rng.normal(*a["quality"]), 0.05, 0.98)), 2),
            features=features, channels=channels, opening_hours=parse_week(a["hours"])))
    return out


def competitor_table(competitors) -> "pd.DataFrame":
    import pandas as pd
    return pd.DataFrame([{"name": x.name, "price_index": x.price_index, "quality": x.quality,
                          "delivery": x.has_delivery(), "features": ", ".join(x.features),
                          "hours": format_range(x.opening_hours[DAYS[0]])} for x in competitors])
