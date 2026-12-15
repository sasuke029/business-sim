"""Sensitivity analysis (plan section 9): change one assumption at a time by
-25% and +25% and see how much the result moves.

The result measured is weekly sales in the last 4 weeks (median over runs).
Every variant uses the same seeds as the base case, so differences come from
the assumption, not from luck. The noise floor (the same base case with other
seeds) is reported too: effects smaller than it cannot be told apart.

Usage: python -m src.validation.sensitivity [--runs 5] [--business takeaway_pizza]
Writes outputs/validation/sensitivity_<business>.csv and .png
"""
import argparse
import copy
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

from src.engine.simulate import load_engine_config, simulate
from src.world.business import Business
from src.world.world import World, load_config

START = date(2027, 3, 1)
# (label, where, key path, basis)
PARAMS = [
    ("Choice: weight on quality", "engine", "choice.quality", "assumption"),
    ("Choice: weight on price", "engine", "choice.price", "assumption"),
    ("Choice: habit (regular place)", "engine", "choice.habit", "assumption"),
    ("Choice: novelty", "engine", "choice.novelty", "assumption"),
    ("Choice: halal missing penalty", "engine", "choice.halal_missing", "assumption"),
    ("Choice: vegetarian missing penalty", "engine", "choice.vegetarian_missing", "assumption"),
    ("Choice: family deals", "engine", "choice.family_deals", "assumption"),
    ("Choice: cuisine matches background", "engine", "choice.cuisine_match", "assumption"),
    ("Choice: dislikes the cuisine", "engine", "choice.cuisine_dislike", "assumption"),
    ("Awareness: notices shopfront", "engine", "awareness.signage_daily", "assumption"),
    ("Awareness: flyer recall", "engine", "awareness.flyer_recall", "assumption"),
    ("Awareness: social media recall", "engine", "awareness.social_recall", "assumption"),
    ("Awareness: noticed on delivery apps", "engine", "awareness.delivery_app_daily", "assumption"),
    ("Word of mouth: talk share", "engine", "word_of_mouth.talk_share", "assumption"),
    ("Experience: quality noise", "engine", "experience.quality_noise", "assumption"),
    ("Experience: price raises expectations", "engine", "experience.price_expectation", "assumption"),
    ("Delivery share of app users' orders", "engine", "delivery_share_for_app_users", "assumption"),
    ("Market: adults per outlet (catchment)", "world", "categories.{category}.adults_per_outlet", "data + assumption"),
    ("Market: reference spend per visit", "world", "categories.{category}.reference_spend_per_person", "data anchor"),
    ("Market: number of nearby competitors", "world", "competitors.nearby.{location}.{category}", "assumption"),
    ("Agents: price sensitivity", "agents", "price_sensitivity", "Layer C assumption"),
    ("Agents: novelty seeking", "agents", "novelty_seeking", "Layer C assumption"),
    ("Agents: habit loyalty", "agents", "habit_loyalty", "Layer C assumption"),
    ("Agents: word-of-mouth reach", "agents", "word_of_mouth_reach", "Layer C assumption"),
    ("Agents: eating-out spending", "agents", "spend_eating_out", "survey data + CPI"),
    ("Business: price (average spend)", "business", "average_spend_per_person", "user input"),
]
EATING_OUT = ["spend_restaurants_weekly", "spend_takeaway_weekly", "spend_takeaway_coffee_weekly"]
UNIT_SHARE = {"novelty_seeking", "habit_loyalty", "price_sensitivity"}


def _set(d: dict, path: str, factor: float):
    keys = path.split(".")
    for k in keys[:-1]:
        d = d[k]
    v = d[keys[-1]] * factor
    if isinstance(d[keys[-1]], int) and not isinstance(d[keys[-1]], bool):
        v = max(1, int(round(v)))
    elif "daily" in keys[-1] or "recall" in keys[-1] or "share" in keys[-1]:
        v = min(v, 1.0)
    d[keys[-1]] = v


def variant(business: dict, cfg, ecfg, agents, where, path, factor):
    b, c, e, a = dict(business), copy.deepcopy(cfg), copy.deepcopy(ecfg), agents
    path = path.format(category=b["category"], location=b["location"])
    if where == "engine":
        _set(e, path, factor)
    elif where == "world":
        _set(c, path, factor)
    elif where == "business":
        b[path] = b[path] * factor
    elif where == "agents":
        a = agents.copy()
        cols = EATING_OUT if path == "spend_eating_out" else [path]
        for col in cols:
            a[col] = a[col].astype(float) * factor
            if col in UNIT_SHARE:
                a[col] = a[col].clip(0, 1)
    return b, c, e, a


def weekly_sales(business, cfg, ecfg, agents, seeds) -> float:
    world = World.build(Business.from_dict(business, cfg), agents, cfg, start=START)
    return float(np.median([simulate(world, ecfg, seed=s).daily.groupby("week")["sales"].sum().iloc[-4:].mean()
                            for s in seeds]))


def sensitivity(name, runs=5, change=0.25) -> tuple:
    import yaml
    with open(f"config/businesses/{name}.yaml", encoding="utf-8") as f:
        business = yaml.safe_load(f)
    cfg, ecfg = load_config(), load_engine_config()
    agents = pd.read_csv("data/processed/agents.csv", keep_default_na=False)
    seeds = list(range(runs))
    base = weekly_sales(business, cfg, ecfg, agents, seeds)
    # noise: how much the median of `runs` runs moves with other seeds; the gap
    # between two such medians has sqrt(2) times that spread
    others = [weekly_sales(business, cfg, ecfg, agents, [s + 100 * k for s in seeds]) for k in range(1, 5)]
    noise = np.sqrt(2) * np.std(others + [base], ddof=1) / base
    rows = []
    for label, where, path, basis in PARAMS:
        out = {"assumption": label, "basis": basis}
        for tag, f in (("low", 1 - change), ("high", 1 + change)):
            sales = weekly_sales(*variant(business, cfg, ecfg, agents, where, path, f), seeds)
            out[f"{tag}_pct"] = 100 * (sales / base - 1)
        out["swing_pct"] = max(abs(out["low_pct"]), abs(out["high_pct"]))
        rows.append(out)
    # the business's own claim about its quality: basic (low) and excellent (high) instead of a +-25% change
    out = {"assumption": "Business: stated quality (basic / excellent)", "basis": "user input"}
    for tag, q in (("low", "basic"), ("high", "excellent")):
        out[f"{tag}_pct"] = 100 * (weekly_sales({**business, "quality": q}, cfg, ecfg, agents, seeds) / base - 1)
    out["swing_pct"] = max(abs(out["low_pct"]), abs(out["high_pct"]))
    rows.append(out)
    t = pd.DataFrame(rows).sort_values("swing_pct", ascending=False)
    t["above_noise"] = t["swing_pct"] > 100 * noise
    return t, base, 100 * noise


def tornado(t, base, noise, title, path, top=14):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    blue, orange, ink, muted, grid = "#257de0", "#f47230", "#191919", "#666666", "#e6e6e6"
    d = t.head(top).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 0.42 * len(d) + 1.6), dpi=150)
    y = np.arange(len(d))
    h = 0.36
    ax.barh(y + h / 2 + 0.01, d["low_pct"], height=h, color=blue, label="25% lower (quality: basic)")
    ax.barh(y - h / 2 - 0.01, d["high_pct"], height=h, color=orange, label="25% higher (quality: excellent)")
    ax.axvspan(-noise, noise, color="#f2f2f2", zorder=0, label=f"noise floor (±{noise:.1f}%)")
    ax.axvline(0, color=muted, lw=1)
    ax.set_yticks(y, d["assumption"], color=ink, fontsize=9)
    ax.set_xlabel("change in weekly sales, last 4 weeks (%)", color=muted, fontsize=9)
    ax.tick_params(axis="x", colors=muted, labelsize=8)
    ax.grid(axis="x", color=grid, lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(grid)
    ax.set_title(f"{title}: which assumptions move the result\nbase case ${base:,.0f} a week",
                 loc="left", color=ink, fontsize=11)
    ax.legend(loc="lower right", fontsize=8, frameon=False)
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=int, default=5)
    p.add_argument("--business", default="takeaway_pizza")
    a = p.parse_args()
    t, base, noise = sensitivity(a.business, a.runs)
    out = Path("outputs/validation")
    out.mkdir(parents=True, exist_ok=True)
    t.round(2).to_csv(out / f"sensitivity_{a.business}.csv", index=False)
    tornado(t, base, noise, a.business.replace("_", " ").capitalize(), out / f"sensitivity_{a.business}.png")
    print(f"base ${base:,.0f} a week, noise floor ±{noise:.1f}%")
    print(t.round(1).to_string(index=False))


if __name__ == "__main__":
    main()
