"""Ranking test (plan section 9): does the simulation rank popular formats
above niche ones?

The same takeaway shop is simulated with different cuisines. Everything else
is identical. The simulated order is compared with Uber Eats' published
order counts for Australia over 2016-2026 (burgers about 123 million, pizza
about 69.8 million, Mexican about 35 million: the top three). Cuisine liking
in the engine comes from a different source (Roy Morgan survey), so this is
not the engine checking its own input.

Usage: python -m src.validation.ranking [--runs 10]
Writes outputs/validation/ranking_test.csv
"""
import argparse
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from src.engine.results import Results
from src.engine.simulate import load_engine_config
from src.world.business import Business
from src.world.world import World, load_config

CUISINES = ["burgers", "pizza", "mexican", "chinese", "thai", "indian", "japanese", "korean", "greek",
            "middle_eastern", "nepalese"]
UBER_TOP3 = ["burgers", "pizza", "mexican"]       # Uber Eats Australia, orders 2016-2026
TEMPLATE = {"name": "Ranking test shop", "category": "takeaway", "location": "greater_sydney",
            "average_spend_per_person": 17, "opening_hours": "11:00-22:00", "features": ["vegetarian_options"],
            "channels": ["walk_in", "phone", "delivery_apps"], "quality": "good",
            "marketing": {"launch_weeks": 4, "flyers": 4000, "social_media_weekly": 100}}


def ranking_table(agents, cfg, ecfg, runs=10, start=date(2027, 3, 1)) -> pd.DataFrame:
    rows = []
    for cuisine in CUISINES:
        world = World.build(Business.from_dict({**TEMPLATE, "cuisine": cuisine}, cfg), agents, cfg, start=start)
        res = Results.run(world, ecfg, runs)
        sales = [r.daily.groupby("week")["sales"].sum().iloc[-4:].mean() for r in res.runs]
        delivery = [((r.decisions["outcome"] == "visited") & (r.decisions["channel"] == "delivery")).sum()
                    * r.people_per_agent for r in res.runs]
        rows.append({"cuisine": cuisine, "liked_by": ecfg["cuisine_liking"].get(cuisine),
                     "weekly_sales_median": float(np.median(sales)), "weekly_sales_low": float(np.percentile(sales, 10)),
                     "weekly_sales_high": float(np.percentile(sales, 90)),
                     "delivery_orders_median": float(np.median(delivery))})
    t = pd.DataFrame(rows)
    t["rank_sales"] = t["weekly_sales_median"].rank(ascending=False).astype(int)
    t["rank_delivery"] = t["delivery_orders_median"].rank(ascending=False).astype(int)
    return t.sort_values("rank_delivery")


def verdict(t: pd.DataFrame) -> dict:
    order = t.sort_values("rank_delivery")["cuisine"].tolist()
    pos = {c: order.index(c) + 1 for c in order}
    return {
        "simulated delivery order": order,
        "burgers first": pos["burgers"] == 1,
        "burgers > pizza > mexican": pos["burgers"] < pos["pizza"] < pos["mexican"],
        "Uber top 3 are the simulated top 3": set(order[:3]) == set(UBER_TOP3),
        "Uber top 3 all in the simulated top half": all(pos[c] <= len(order) / 2 for c in UBER_TOP3),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=int, default=10)
    a = p.parse_args()
    cfg, ecfg = load_config(), load_engine_config()
    agents = pd.read_csv("data/processed/agents.csv", keep_default_na=False)
    t = ranking_table(agents, cfg, ecfg, a.runs)
    out = Path("outputs/validation")
    out.mkdir(parents=True, exist_ok=True)
    t.to_csv(out / "ranking_test.csv", index=False)
    pd.set_option("display.width", 200)
    print(t.round(1).to_string(index=False))
    for k, v in verdict(t).items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
