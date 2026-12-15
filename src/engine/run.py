"""Simulate a business and print the results.

Usage (from the project root):
    python -m src.engine.run --business config/businesses/takeaway_pizza.yaml
    python -m src.engine.run --business my_shop.yaml --runs 20 --start 2027-03-01 --no-price-response

If first impressions exist for the business (src/engine/impressions.py), it
runs two versions side by side: rules only, and with first impressions.

Writes outputs/runs/<business file name>/report.json (everything, the same
data the API and dashboard use), weekly_<version>.csv and decisions_run0.csv
(every decision of the first run, with its reason).
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from src.world.business import BusinessError
from src.world.world import World
from .impressions import business_key, find_summary
from .report import build_report
from .simulate import load_engine_config


def money(x):
    return f"${x:,.0f}"


def show_range(r, fmt=money):
    return f"{fmt(r['median'])} (range {fmt(r['low'])} to {fmt(r['high'])})"


def load_quotes(business_path) -> dict:
    """Quotes saved by src.engine.quotes, keyed by the reason's meaning; {} if none."""
    p = Path("outputs/impressions") / business_key(business_path) / "quotes.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}


def print_report(r: dict):
    pct = lambda x: f"{100 * x:.0f}%"
    sc = r["scenarios"]
    labels = list(sc)
    print("\nSUMMARY")
    print("  " + r["summary_text"])
    print("\nRESULT (median, with the range across runs)")
    if len(labels) == 2:
        print("  'rules only' assumes the name and description add nothing beyond price, menu and features;\n"
              "  'with first impressions' assumes real people respond to them as strongly as the language\n"
              "  model did. Expect the real result between the two.")
    rows = [("Weekly sales, last 4 weeks", "weekly sales, last 4 weeks", show_range),
            ("Total sales, all weeks", "total sales, all weeks", show_range),
            ("People who bought at least once", "people who bought at least once",
             lambda x: show_range(x, lambda v: f"{v:,.0f}")),
            ("Repeat rate", "repeat rate (customers who came back)", lambda x: show_range(x, pct)),
            ("Satisfied customers", "satisfied customers", lambda x: show_range(x, pct)),
            ("Aware of it by the end", "aware of the business by the end", lambda x: show_range(x, pct))]
    for title, key, fmt in rows:
        print(f"  {title}:")
        for label in labels:
            print(f"      {label:<23} {fmt(sc[label]['summary'][key])}")
    print(f"  Fair-share baseline:            {money(r['fair_share_weekly_sales'])} a week")
    if r["break_even_weekly_sales"]:
        print(f"  Break-even:                     {money(r['break_even_weekly_sales'])} a week; runs reaching it: "
              + ", ".join(f"{l} {pct(sc[l]['summary']['runs at or above break-even in the last 4 weeks'])}"
                          for l in labels))

    print("\nWEEK BY WEEK (median sales)")
    print("  week  " + "  ".join(f"{l:>22}" for l in labels))
    for k, row in enumerate(sc[labels[0]]["weekly"]):
        print(f"  {row['week']:>4}  " + "  ".join(f"{money(sc[l]['weekly'][k]['sales_median']):>22}" for l in labels))

    if r["price_response"]:
        print("\nPRICE RESPONSE (median per week, last 4 weeks; 'after food' = sales minus food and packaging,\n"
              "  which cost the same per customer whatever the price)")
        print("  price          " + "".join(f"  {l + ': visits, sales, after food':>46}" for l in labels))
        for k, row in enumerate(r["price_response"][labels[0]]):
            change = f"{row['price_change_pct']:+d}%" if row["price_change_pct"] else "now"
            cells = []
            for l in labels:
                x = r["price_response"][l][k]
                cells.append(f"{x['weekly_visits']:>16,.0f}  {money(x['weekly_sales']['median']):>12}  "
                             f"{money(x['weekly_after_food_costs']):>12}")
            print(f"  {change:>5} ({money(row['average_spend']):>4})" + "".join(f"  {c:>46}" for c in cells))

    detail = labels[-1]
    print(f"\nWHO BOUGHT ({detail}; index: 100 = in proportion to their share of the local population)")
    seg = pd.DataFrame(sc[detail]["segments"])
    for name, g in seg.groupby("segment", sort=False):
        top = g.sort_values("index", ascending=False)
        print(f"  {name}: " + ", ".join(f"{x.group} {x.index:.0f}" for x in top.itertuples() if x.population_share >= 0.02))

    print(f"\nWHY PEOPLE BOUGHT ELSEWHERE ({detail}; share of occasions when they wanted this kind of food)")
    for x in sc[detail]["reasons"]:
        if x["share"] >= 0.01:
            print(f"  {pct(x['share']):>4}  {x['meaning']}")
            for q in r["quotes"].get(x["meaning"], [])[:1]:
                print(f"          \"{q['quote']}\" - {q['name']}")
    print("\nHOW PEOPLE HEARD ABOUT IT")
    print("  " + ", ".join(f"{k.replace('_', ' ')} {pct(v)}" for k, v in sc[detail]["awareness_sources"].items()))

    print("\nASSUMPTIONS (* moved results most in the sensitivity analysis)")
    group = None
    for x in r["assumptions"]:
        if x["group"] != group:
            group = x["group"]
            print(f"  {group}")
        value = f": {x['value']}" if x["value"] else ""
        print(f"    {'*' if x['matters_most'] else ' '} {x['assumption']}{value}  [{x['basis']}]")


def main(argv=None):
    p = argparse.ArgumentParser(description="Simulate a business")
    p.add_argument("--business", required=True)
    p.add_argument("--agents", default="data/processed/agents.csv")
    p.add_argument("--world", default="config/world.yaml")
    p.add_argument("--engine", default="config/engine.yaml")
    p.add_argument("--runs", type=int)
    p.add_argument("--start", help="first day, YYYY-MM-DD (default: next Monday)")
    p.add_argument("--out", default="outputs/runs")
    p.add_argument("--no-impressions", action="store_true", help="ignore saved first impressions")
    p.add_argument("--no-price-response", action="store_true", help="skip the price response (faster)")
    a = p.parse_args(argv)
    try:
        world = World.load(a.business, a.agents, a.world, start=date.fromisoformat(a.start) if a.start else None)
    except BusinessError as e:
        print(e)
        sys.exit(1)
    ecfg = load_engine_config(a.engine)
    impressions = None if a.no_impressions else find_summary(a.business)
    if impressions:
        print(f"First impressions from {impressions['agents']} agents: concept appeal "
              f"{impressions['concept_appeal']:+.2f} (range {impressions['concept_appeal_low']:+.2f} to "
              f"{impressions['concept_appeal_high']:+.2f})")
    else:
        print("No first impressions for this business yet. To add them:\n"
              f"  python -m src.engine.impressions --business {a.business}")
    print(f"Simulating {world.business.name} ...")
    report = build_report(world, ecfg, impressions, load_quotes(a.business), a.runs,
                          price_points=None if a.no_price_response else (0.8, 0.9, 1.0, 1.1, 1.2),
                          progress=lambda m, done, total: print(f"  {m}: {done}/{total} runs", end="\r"))
    print_report(report)

    out = Path(a.out) / Path(a.business).stem
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False))
    for label, s in report["scenarios"].items():
        pd.DataFrame(s["weekly"]).to_csv(out / f"weekly_{label.replace(' ', '_')}.csv", index=False)
    print(f"\nSaved to {out}/report.json")


if __name__ == "__main__":
    main()
