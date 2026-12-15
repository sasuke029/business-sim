from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.world.business import Business, BusinessError
from src.world.calendar import build_calendar, next_monday
from src.world.competitors import make_competitors
from src.world.hours import coverage, format_range, hourly_demand, open_fraction, parse_range, parse_week
from src.world.world import World, category_spend, load_config

CFG = load_config("config/world.yaml")
AGENTS = pd.read_csv("data/processed/agents.csv", keep_default_na=False)
PIZZA = {"name": "Test Pizza", "category": "takeaway", "cuisine": "pizza", "location": "greater_sydney",
         "average_spend_per_person": 18, "opening_hours": "16:00-22:00", "features": ["halal"],
         "channels": ["walk_in", "delivery_apps"], "fixed_costs_weekly": {"rent": 1400, "wages": 5600}}


# ---------------------------------------------------------------- hours
def test_parse_range_and_midnight():
    assert parse_range("16:00-22:00") == (16.0, 22.0)
    assert parse_range("17:30-01:00") == (17.5, 25.0)
    assert format_range((17.5, 25.0)) == "17:30-01:00"
    with pytest.raises(ValueError):
        parse_range("4pm-10pm")


def test_parse_week_defaults_and_closed_days():
    week = parse_week({"default": "16:00-22:00", "mon": "closed", "fri": "16:00-23:00"})
    assert week["mon"] is None and week["tue"] == (16, 22) and week["fri"] == (16, 23)
    with pytest.raises(ValueError):
        parse_week({"default": "closed"})
    with pytest.raises(ValueError):
        parse_week({"monday": "09:00-17:00"})


def test_open_fraction_and_coverage():
    f = open_fraction((16.5, 22.0))
    assert f[16] == pytest.approx(0.5) and f[17] == 1 and f[22] == 0 and f.sum() == pytest.approx(5.5)
    assert open_fraction((22.0, 26.0))[[22, 23, 0, 1]].tolist() == [1, 1, 1, 1]
    for category in CFG["categories"]:
        assert hourly_demand(category, CFG).sum() == pytest.approx(1.0)
        assert coverage((0.0, 24.0), category, CFG) == pytest.approx(1.0)
    # a cafe open only in the evening misses most cafe customers
    assert coverage((17.0, 21.0), "cafe", CFG) < 0.05


# ---------------------------------------------------------------- calendar
def test_calendar_holidays_and_demand():
    cal = build_calendar(date(2027, 3, 1), 12, CFG)
    assert len(cal) == 84 and cal["week"].max() == 12
    assert cal.loc[cal["date"] == date(2027, 3, 26), "public_holiday"].item() == "Good Friday"
    normal = cal[(cal["week"] == 1)]
    for category in CFG["categories"]:
        assert normal[f"demand_{category}"].mean() == pytest.approx(1.0)
    assert next_monday(date(2026, 12, 1)) == date(2026, 12, 7)
    assert next_monday(date(2026, 12, 7)) == date(2026, 12, 14)


# ---------------------------------------------------------------- business
def test_example_businesses_load():
    for name in ["takeaway_pizza", "cafe_regional", "restaurant_thai"]:
        b = Business.load(f"config/businesses/{name}.yaml", CFG)
        assert b.price_level(CFG) in CFG["price_levels"]


def test_business_values():
    b = Business.from_dict(PIZZA, CFG)
    assert b.price_index(CFG) == pytest.approx(18 / 17)
    assert b.price_level(CFG) == "mid"
    assert b.has_delivery()
    assert b.break_even_weekly_sales(CFG) == pytest.approx(7000 / 0.7)
    assert np.isnan(Business.from_dict({**PIZZA, "fixed_costs_weekly": {}}, CFG).break_even_weekly_sales(CFG))


def test_business_lists_every_problem():
    bad = {**PIZZA, "category": "bakery", "location": "melbourne", "features": ["wifi"],
           "average_spend_per_person": "cheap", "colour": "red", "marketing": {"flyers": -1}}
    with pytest.raises(BusinessError) as e:
        Business.from_dict(bad, CFG)
    message = str(e.value)
    for expected in ["bakery", "melbourne", "wifi", "number of dollars", "colour", "negative"]:
        assert expected in message
    with pytest.raises(BusinessError, match="'name' is required"):
        Business.from_dict({k: v for k, v in PIZZA.items() if k != "name"}, CFG)


# ---------------------------------------------------------------- competitors
def test_competitors():
    sydney = make_competitors("greater_sydney", "takeaway", CFG)
    assert len(sydney) == CFG["competitors"]["nearby"]["greater_sydney"]["takeaway"]
    assert len(make_competitors("rest_of_nsw", "takeaway", CFG)) == CFG["competitors"]["nearby"]["rest_of_nsw"]["takeaway"]
    again = make_competitors("greater_sydney", "takeaway", CFG)
    assert [c.name for c in sydney] == [c.name for c in again]          # repeatable
    many = [c for s in range(40) for c in make_competitors("greater_sydney", "takeaway", CFG, seed=s)]
    assert all(0.05 <= c.quality <= 0.98 and c.price_index >= 0.4 for c in many)
    halal_rate = lambda cuisine: np.mean([("halal" in c.features) for c in many if c.cuisine == cuisine])
    assert halal_rate("middle_eastern") > halal_rate("pizza")


# ---------------------------------------------------------------- world
def test_world_market_size():
    w = World.build(Business.from_dict(PIZZA, CFG), AGENTS, CFG, start=date(2027, 3, 1))
    assert (w.agents["location"] == "greater_sydney").all()
    assert w.catchment_adults() == (len(w.competitors) + 1) * CFG["categories"]["takeaway"]["adults_per_outlet"]
    assert w.people_per_agent() == pytest.approx(w.catchment_adults() / len(w.agents))
    base = w.fair_share_baseline()
    assert (base["fair_share_visits"] <= base["category_visits"]).all()
    assert base["fair_share_visits"].sum() > 0
    assert category_spend(w.agents, "cafe", CFG).mean() > w.agents["spend_takeaway_coffee_weekly"].mean()


def test_baseline_moves_the_right_way():
    def weekly(**changes):
        w = World.build(Business.from_dict({**PIZZA, **changes}, CFG), AGENTS, CFG, start=date(2027, 3, 1))
        return w.fair_share_baseline()["fair_share_visits"].sum()
    normal = weekly()
    assert weekly(opening_hours="11:00-23:00") > normal                     # longer hours
    assert weekly(opening_hours={"default": "16:00-22:00", "mon": "closed", "tue": "closed"}) < normal
    # open only 2-5 am: little demand, but no competitor is open, so it gets all of it
    assert weekly(opening_hours="02:00-05:00") < 0.2 * normal
