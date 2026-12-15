"""Stability (plan section 9): how much results change between runs that
differ only in their random seed, and how many runs are needed.

Usage: python -m src.validation.stability [--runs 30]
Writes outputs/validation/stability.csv
"""
import argparse
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from src.engine.results import Results
from src.engine.simulate import load_engine_config
from src.world.world import World

BUSINESSES = ["takeaway_pizza", "cafe_regional", "restaurant_thai"]


def stability(name, runs=30, start=date(2027, 3, 1), seed=0) -> dict:
    world = World.load(f"config/businesses/{name}.yaml", start=start)
    res = Results.run(world, load_engine_config(), runs)
    last4 = np.array([r.daily.groupby("week")["sales"].sum().iloc[-4:].mean() for r in res.runs])
    rng = np.random.default_rng(seed)
    # how far the median of 10 runs can move: resample 10 runs many times
    medians10 = [np.median(rng.choice(last4, 10, replace=True)) for _ in range(2000)]
    return {"business": name, "runs": runs, "median": float(np.median(last4)),
            "spread_cv_pct": float(100 * last4.std(ddof=1) / last4.mean()),
            "range_10_90_pct_of_median": float(100 * (np.percentile(last4, 90) - np.percentile(last4, 10))
                                               / np.median(last4)),
            "median_of_10_runs_moves_pct": float(100 * np.std(medians10) / np.median(last4))}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=int, default=30)
    a = p.parse_args()
    t = pd.DataFrame([stability(b, a.runs) for b in BUSINESSES])
    Path("outputs/validation").mkdir(parents=True, exist_ok=True)
    t.to_csv("outputs/validation/stability.csv", index=False)
    print(t.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
