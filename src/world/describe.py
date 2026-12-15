"""Check a business and show the world it would open into.

Usage (from the project root):
    python -m src.world.describe --business config/businesses/takeaway_pizza.yaml
    python -m src.world.describe --business my_cafe.yaml --start 2027-02-01

Prints the business as the simulation reads it, the nearby competitors, the
calendar, the size of the local market and a naive fair-share baseline.
Problems in the business file are listed one per line.
"""
import argparse
import sys
from datetime import date

import pandas as pd

from .business import BusinessError
from .competitors import competitor_table
from .world import World


def main(argv=None):
    p = argparse.ArgumentParser(description="Describe the world a business opens into")
    p.add_argument("--business", required=True, help="business YAML file")
    p.add_argument("--agents", default="data/processed/agents.csv")
    p.add_argument("--config", default="config/world.yaml")
    p.add_argument("--start", help="first day, YYYY-MM-DD (default: next Monday)")
    p.add_argument("--weeks", type=int)
    a = p.parse_args(argv)
    try:
        world = World.load(a.business, a.agents, a.config,
                           start=date.fromisoformat(a.start) if a.start else None, weeks=a.weeks)
    except BusinessError as e:
        print(e)
        sys.exit(1)

    pd.set_option("display.width", 200)
    pd.set_option("display.max_colwidth", 60)
    print("BUSINESS")
    for k, v in world.business.summary(world.cfg).items():
        print(f"  {k}: {v}")
    print(f"\nNEARBY COMPETITORS ({len(world.competitors)})")
    print(competitor_table(world.competitors).to_string(index=False))
    cal = world.calendar
    print(f"\nCALENDAR: {cal['date'].iloc[0]:%a %d %b %Y} to {cal['date'].iloc[-1]:%a %d %b %Y}, "
          f"{cal['week'].max()} weeks")
    print("\nMARKET")
    for k, v in world.market_summary().items():
        print(f"  {k}: {v}")
    print("\nThe fair-share baseline assumes customers split evenly between every option open at that hour.\n"
          "It ignores price, quality and fit; the simulation (Phase 4) replaces it with agent decisions.")


if __name__ == "__main__":
    main()
