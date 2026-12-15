"""The engine should (1) reproduce the fair-share baseline when every choice
weight is zero and everyone knows the business, and (2) move in the expected
direction when one thing about the business changes (plan section 9,
'directional tests')."""
import copy
from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.engine.results import Results
from src.engine.simulate import load_engine_config, simulate
from src.world.business import Business
from src.world.world import World, load_config

CFG = load_config("config/world.yaml")
ECFG = load_engine_config("config/engine.yaml")
AGENTS = pd.read_csv("data/processed/agents.csv", keep_default_na=False)
PIZZA = {"name": "Test Pizza", "category": "takeaway", "cuisine": "pizza", "location": "greater_sydney",
         "average_spend_per_person": 18, "opening_hours": "16:00-22:00",
         "features": ["halal", "family_deals", "vegetarian_options"], "channels": ["walk_in", "phone", "delivery_apps"],
         "marketing": {"launch_weeks": 3, "flyers": 4000, "social_media_weekly": 100}}
SEEDS = [0, 1, 2]


def world(weeks=6, **changes):
    marketing = {**PIZZA["marketing"], **changes.pop("marketing", {})}
    b = Business.from_dict({**PIZZA, **changes, "marketing": marketing}, CFG)
    return World.build(b, AGENTS, CFG, start=date(2027, 3, 1), weeks=weeks)


def mean_over_seeds(w, ecfg, measure):
    return np.mean([measure(simulate(w, ecfg, seed=s)) for s in SEEDS])


visits = lambda r: r.daily["visits"].sum()


def test_all_weights_zero_reproduces_fair_share():
    e = copy.deepcopy(ECFG)
    e["choice"] = {k: 0.0 for k in e["choice"]}
    e["awareness"]["signage_daily"] = 1.0           # everyone knows it from day one
    e["delivery_share_for_app_users"] = 0.0
    w = world(weeks=4)
    expected = w.fair_share_baseline()["fair_share_visits"].sum()
    assert mean_over_seeds(w, e, visits) == pytest.approx(expected, rel=0.07)


def test_same_seed_same_result():
    w = world(weeks=2)
    a, b = simulate(w, ECFG, seed=5), simulate(w, ECFG, seed=5)
    pd.testing.assert_frame_equal(a.daily, b.daily)
    pd.testing.assert_frame_equal(a.decisions, b.decisions)


def test_higher_price_fewer_visits():
    assert mean_over_seeds(world(average_spend_per_person=26), ECFG, visits) \
        < mean_over_seeds(world(), ECFG, visits)


def test_longer_hours_more_visits():
    assert mean_over_seeds(world(opening_hours="11:00-22:00"), ECFG, visits) \
        > mean_over_seeds(world(), ECFG, visits)


def test_halal_draws_halal_customers():
    def halal_visits(w):
        halal_ids = set(w.agents.loc[w.agents["diet_halal"].astype(str) == "True", "agent_id"])
        return lambda r: r.agents.loc[r.agents["agent_id"].isin(halal_ids), "visits"].sum()
    with_halal = world()
    without = world(features=["family_deals", "vegetarian_options"])
    assert mean_over_seeds(without, ECFG, halal_visits(without)) < 0.7 * mean_over_seeds(with_halal, ECFG,
                                                                                         halal_visits(with_halal))


def test_marketing_raises_early_awareness():
    week2 = lambda r: r.daily.loc[r.daily["week"] == 2, "aware_share"].iloc[-1]
    quiet = world(marketing={"flyers": 0, "social_media_weekly": 0, "signage": False}, channels=["walk_in"])
    assert mean_over_seeds(quiet, ECFG, week2) < mean_over_seeds(world(), ECFG, week2)


def test_better_quality_more_repeat_customers():
    repeat = lambda r: (r.agents.loc[r.agents["visits"] > 0, "visits"] > 1).mean()
    assert mean_over_seeds(world(quality="excellent"), ECFG, repeat) \
        > mean_over_seeds(world(quality="basic"), ECFG, repeat)


def test_no_talking_no_word_of_mouth():
    e = copy.deepcopy(ECFG)
    e["word_of_mouth"]["talk_share"] = 0.0
    r = simulate(world(weeks=3), e, seed=0)
    assert "word_of_mouth" not in set(r.agents["aware_source"])


def test_reasons_and_results_tables():
    w = world(weeks=3)
    res = Results.run(w, ECFG, n_runs=2)
    reasons = res.reasons()
    assert reasons["share"].sum() == pytest.approx(1.0, abs=0.02)
    assert "not_aware" in set(reasons["reason"])           # early on, many have not heard of it
    seg = res.segments()
    assert {"age", "income", "looks for halal"} <= set(seg["segment"])
    weekly = res.weekly()
    assert len(weekly) == 3 and (weekly["sales_low"] <= weekly["sales_high"]).all()
    s = res.summary()
    assert s["weekly sales, last 4 weeks"]["low"] <= s["weekly sales, last 4 weeks"]["median"]


def test_cuisine_liking_is_per_cuisine_not_per_place():
    from src.engine.simulate import Simulation
    sim = Simulation(world(weeks=1), ECFG, seed=3)
    cuisines = [c.cuisine for c in sim.world.competitors] + [sim.world.business.cuisine]
    for cu in set(cuisines):
        cols = [k for k, c in enumerate(cuisines) if c == cu]
        if len(cols) > 1:
            assert (sim.likes[:, cols] == sim.likes[:, cols[:1]]).all()
    share = sim.likes[:, -1].mean()                 # pizza: about 62% plus Italian-background agents
    assert 0.55 < share < 0.72
