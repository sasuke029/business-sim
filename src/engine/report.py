"""Everything a simulation produces, as one JSON-ready dict (plan section 8).

    report = build_report(world, ecfg, impressions, quotes)

This is what the command line prints, and what the API (Phase 7) and the
dashboard (Phase 8) will return and show. It holds:

- business and market: the business as read, catchment, fair-share baseline
- scenarios: "rules only", and "with first impressions" when they exist, each
  with headline numbers (median and range), week by week, who bought, why
  others did not, and how people heard
- price_response: weekly sales if the price were 20% lower to 20% higher
- assumptions: the assumptions panel (src/engine/assumptions.py)
- quotes: why-not quotes in agents' voices, if collected
- summary_text: a plain-language summary written from the numbers by a
  template, not by a language model, so it cannot add anything the numbers
  do not say
"""
from dataclasses import replace

import numpy as np

from src.world.world import World
from . import assumptions
from .results import Results

PRICE_POINTS = (0.8, 0.9, 1.0, 1.1, 1.2)
ADVICE = {
    "closed_then": "it is closed at times when many people buy; longer or different hours would reach them",
    "not_aware": "many people have not heard of it yet; awareness is still growing",
    "price": "many people find other places better value",
    "quality": "many people expect better food elsewhere",
    "liking": "many locals do not like this cuisine, which limits the market",
    "habit": "many people stick with their regular place",
    "novelty": "many people prefer places they already know",
    "halal": "people who eat halal go elsewhere",
    "vegetarian": "vegetarians go elsewhere",
    "family_deals": "families go to places with family deals",
    "no_delivery": "people ordering delivery cannot find it on the apps",
    "cuisine": "people choose food closer to their own background",
    "concept": "the idea of the business does not appeal to many people",
    "chance": "people simply felt like something else",
}
SEGMENT_WORDS = {"age": "people aged {g}", "income": "the {g} income group", "household": "{g} households",
                 "background": "people with a {g} background", "delivery app user": "delivery app users",
                 "looks for halal": "people who eat halal", "vegetarian": "vegetarians"}


def _plain(x):
    """numpy and pandas values -> plain Python, for JSON."""
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (np.floating, float)):
        return None if np.isnan(x) else float(x)
    if isinstance(x, np.bool_):
        return bool(x)
    if hasattr(x, "isoformat"):
        return x.isoformat()
    return x


def _scenario(res: Results) -> dict:
    weekly = res.weekly().reset_index()
    return {
        "summary": res.summary(),
        "weekly": weekly.to_dict("records"),
        "segments": res.segments().to_dict("records"),
        "reasons": res.reasons().to_dict("records"),
        "awareness_sources": res.awareness_sources().to_dict(),
    }


def price_response(world: World, ecfg: dict, appeal: float, runs: int, points=PRICE_POINTS, tick=None) -> list:
    """Weekly sales in the last 4 weeks at each price, same seeds for every price.

    A cheaper pizza costs the same to make, so each price is also judged by what
    is left after food and packaging: sales minus visits x the cost per visit at
    today's price (cost of goods share x today's average spend)."""
    rows = []
    b = world.business
    cogs = world.cfg["default_cost_of_goods_pct"] if b.cost_of_goods_pct is None else b.cost_of_goods_pct
    cost_per_visit = cogs * b.average_spend_per_person
    for m in points:
        w = World(business=replace(b, average_spend_per_person=round(b.average_spend_per_person * m, 2)),
                  agents=world.agents, competitors=world.competitors, calendar=world.calendar, cfg=world.cfg)
        res = Results.run(w, {**ecfg, "concept_appeal": appeal}, runs, progress=tick)
        s = res.summary()
        per_run = [(r.daily.groupby("week")["sales"].sum().iloc[-4:].mean(),
                    r.daily.groupby("week")["visits"].sum().iloc[-4:].mean()) for r in res.runs]
        after_food = [sales - visits * cost_per_visit for sales, visits in per_run]
        fixed = b.weekly_fixed_costs()
        rows.append({"price_change_pct": round(100 * (m - 1)), "average_spend": round(b.average_spend_per_person * m, 2),
                     "weekly_sales": s["weekly sales, last 4 weeks"],
                     "weekly_visits": float(np.median([v for _, v in per_run])),
                     "weekly_after_food_costs": float(np.median(after_food)),
                     "covers_fixed_costs_share": (float(np.mean([x >= fixed for x in after_food]))
                                                  if b.fixed_costs_weekly else None)})
    return rows


def build_report(world: World, ecfg: dict, impressions=None, quotes=None, runs=None, price_runs=5,
                 price_points=PRICE_POINTS, progress=None) -> dict:
    """progress, if given, is called as progress(message, runs_done, runs_total)."""
    runs = runs or ecfg["runs"]
    versions = {"rules only": 0.0}
    if impressions:
        versions["with first impressions"] = impressions["concept_appeal"]
    total = len(versions) * (runs + (price_runs * len(price_points) if price_points else 0))
    state = {"done": 0, "message": ""}

    def tick(_=None):
        state["done"] += 1
        if progress:
            progress(state["message"], state["done"], total)

    def stage(message):
        state["message"] = message
        if progress:
            progress(message, state["done"], total)

    scenarios, prices = {}, {}
    for label, appeal in versions.items():
        stage(f"simulating ({label})")
        scenarios[label] = _scenario(Results.run(world, {**ecfg, "concept_appeal": appeal}, runs, progress=tick))
        if price_points:
            stage(f"price response ({label})")
            prices[label] = price_response(world, ecfg, appeal, price_runs, price_points, tick=tick)
    b = world.business
    report = {
        "business": b.summary(world.cfg),
        "market": world.market_summary(),
        "fair_share_weekly_sales": float(world.fair_share_baseline().groupby("week")["fair_share_sales"].sum().median()),
        "break_even_weekly_sales": b.break_even_weekly_sales(world.cfg) if b.fixed_costs_weekly else None,
        "first_impressions": impressions,
        "scenarios": scenarios,
        "price_response": prices,
        "assumptions": assumptions.collect(world, ecfg, impressions),
        "quotes": quotes or {},
        "runs": runs,
    }
    report["summary_text"] = summary_text(report)
    return _plain(report)


# ---------------------------------------------------------------------------- plain-language summary
def _money(x):
    return f"${x:,.0f}"


def summary_text(report: dict) -> str:
    b = report["business"]
    sc = report["scenarios"]
    labels = list(sc)
    first, last = sc[labels[0]], sc[labels[-1]]
    sales = [sc[l]["summary"]["weekly sales, last 4 weeks"]["median"] for l in labels]
    fair = report["fair_share_weekly_sales"]
    lines = [f"{b['name']} is a {b['price level'].split(' ')[0]}-priced {b['cuisine'].replace('_', ' ')} "
             f"{b['category']} in {b['location'].replace('_', ' ').replace('greater sydney', 'Greater Sydney').replace('rest of nsw', 'regional NSW')}."]
    if len(labels) == 2:
        lines.append(f"By the last month of the 12 weeks it sells about {_money(sales[0])} a week if its name and "
                     f"description add nothing, and about {_money(sales[1])} if people respond to them as strongly "
                     f"as the language model did; the real figure is likely in between.")
    else:
        lines.append(f"By the last month of the 12 weeks it sells about {_money(sales[0])} a week "
                     f"(range {_money(first['summary']['weekly sales, last 4 weeks']['low'])} to "
                     f"{_money(first['summary']['weekly sales, last 4 weeks']['high'])}).")
    lines.append(f"An even share of the local market at its opening hours would be {_money(fair)} a week.")
    be = report["break_even_weekly_sales"]
    if be:
        shares = [sc[l]["summary"]["runs at or above break-even in the last 4 weeks"] for l in labels]
        if len(labels) == 2:
            lines.append(f"It covers its costs ({_money(be)} a week) in {shares[0]:.0%} of runs on rules only and "
                         f"{shares[1]:.0%} with first impressions.")
        else:
            lines.append(f"It covers its costs ({_money(be)} a week) in {shares[0]:.0%} of runs.")
    reasons = [r for r in last["reasons"] if r["share"] >= 0.05][:2]
    if reasons:
        lines.append("When people wanted this kind of food and went elsewhere, the main reasons were that "
                     + " and ".join(f"{ADVICE.get(r['reason'], r['meaning'])} ({r['share']:.0%})" for r in reasons) + ".")
    seg = [s for s in last["segments"] if s["population_share"] >= 0.03 and s["index"] == s["index"]]
    if seg:
        top = sorted(seg, key=lambda s: -s["index"])[:2]
        low = sorted(seg, key=lambda s: s["index"])[0]
        word = lambda s: SEGMENT_WORDS.get(s["segment"], "{g}").format(g=str(s["group"]).replace("_", " "))
        lines.append(f"It does best with {word(top[0])} and {word(top[1])}, and worst with {word(low)}.")
    pr = report["price_response"].get(labels[0])
    if pr:
        best = max(pr, key=lambda r: r["weekly_after_food_costs"])
        now = next(r for r in pr if r["price_change_pct"] == 0)
        gain = best["weekly_after_food_costs"] / now["weekly_after_food_costs"] - 1
        cheap = min(pr, key=lambda r: r["price_change_pct"])
        busier = cheap["weekly_visits"] / now["weekly_visits"] - 1
        if best["price_change_pct"] == 0 or abs(gain) < 0.04:
            lines.append(f"Changing the price by up to 20% would not clearly leave more money after food costs; "
                         f"a {abs(cheap['price_change_pct'])}% lower price brings about {busier:.0%} more customers "
                         f"for about the same money.")
        else:
            lines.append(f"A price {abs(best['price_change_pct'])}% {'lower' if best['price_change_pct'] < 0 else 'higher'} "
                         f"(about {_money(best['average_spend'])} a head) would leave about {gain:.0%} more a week after "
                         f"food costs on rules only.")
    return " ".join(lines)
