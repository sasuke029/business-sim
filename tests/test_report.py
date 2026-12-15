import json
from datetime import date

import pandas as pd
import pytest

from src.engine.report import build_report
from src.engine.simulate import load_engine_config
from src.world.business import Business
from src.world.world import World, load_config

CFG = load_config("config/world.yaml")
ECFG = load_engine_config("config/engine.yaml")
AGENTS = pd.read_csv("data/processed/agents.csv", keep_default_na=False)
PIZZA = {"name": "Test Pizza", "category": "takeaway", "cuisine": "pizza", "location": "greater_sydney",
         "average_spend_per_person": 18, "opening_hours": "16:00-22:00", "features": ["halal"],
         "channels": ["walk_in", "delivery_apps"], "fixed_costs_weekly": {"rent": 1500, "wages": 5500}}
IMPRESSIONS = {"agents": 10, "concept_appeal": 0.5, "concept_appeal_low": 0.1, "concept_appeal_high": 0.9}


@pytest.fixture(scope="module")
def report():
    w = World.build(Business.from_dict(PIZZA, CFG), AGENTS, CFG, start=date(2027, 3, 1), weeks=4)
    return build_report(w, ECFG, IMPRESSIONS, {"stuck with their regular place": [{"name": "Al", "quote": "Habit."}]},
                        runs=2, price_runs=2, price_points=(0.9, 1.0, 1.1))


def test_report_is_json_and_complete(report):
    json.dumps(report)                                            # plain Python only
    assert set(report["scenarios"]) == {"rules only", "with first impressions"}
    for s in report["scenarios"].values():
        assert len(s["weekly"]) == 4 and s["reasons"] and s["segments"]
    assert report["break_even_weekly_sales"] == pytest.approx(7000 / 0.7)
    assert report["quotes"] and report["first_impressions"]["concept_appeal"] == 0.5


def test_price_response_counts_food_costs(report):
    rows = report["price_response"]["rules only"]
    assert [r["price_change_pct"] for r in rows] == [-10, 0, 10]
    for r in rows:
        assert r["weekly_after_food_costs"] < r["weekly_sales"]["median"]
    # higher price, fewer customers
    assert rows[0]["weekly_visits"] > rows[2]["weekly_visits"]


def test_assumptions_show_values_used(report):
    rows = {r["assumption"]: r for r in report["assumptions"]}
    assert rows["Adults per outlet of this kind (sets the catchment)"]["value"] == "825"
    assert rows["Nearby competitors"]["value"] == "10"
    assert "+0.50 from 10 agents" in rows["Concept appeal from first impressions"]["value"]
    assert all(r["basis"] for r in report["assumptions"])


def test_summary_text_says_only_what_the_numbers_say(report):
    text = report["summary_text"]
    assert text.startswith("Test Pizza is a mid-priced pizza takeaway in Greater Sydney.")
    rules = report["scenarios"]["rules only"]["summary"]["weekly sales, last 4 weeks"]["median"]
    assert f"${rules:,.0f}" in text
    assert "likely in between" in text


def test_without_impressions_one_version():
    w = World.build(Business.from_dict(PIZZA, CFG), AGENTS, CFG, start=date(2027, 3, 1), weeks=2)
    r = build_report(w, ECFG, None, None, runs=2, price_points=None)
    assert list(r["scenarios"]) == ["rules only"] and r["price_response"] == {}
    assert "range" in r["summary_text"] and "language model" not in r["summary_text"]
