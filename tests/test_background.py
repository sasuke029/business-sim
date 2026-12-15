import numpy as np
import pandas as pd
import pytest

from src.personas.prompt import check_facts, origin, persona_prompt, snap_region
from src.population.background import (COUNTRIES, COUNTRY_BACKGROUND, add_background,
                                       australian_born_backgrounds, region_of)
from src.population.schema import categories

# one location, all census age bands, invented shares
COB = pd.DataFrame([(loc, band, sex, c, n)
                    for loc in ["greater_sydney"]
                    for band in ["15-24", "25-44", "45-54", "55-64", "65-74", "75-84", "85+"]
                    for sex in ["female", "male"]
                    for c, n in [("australia", 60), ("china", 25), ("lebanon", 15)]],
                   columns=["location", "age_band", "sex", "country_of_birth", "count"])
HERITAGE = pd.DataFrame([("greater_sydney", "second", "greek", 0.5), ("greater_sydney", "second", "chinese", 0.5),
                         ("greater_sydney", "third_plus", "australian", 1.0)],
                        columns=["location", "generation", "cultural_background", "share"])
PARAMS = {"second_generation_share_of_australian_born": {"greater_sydney": 0.4}}


def _agents(n=20000, seed=0):
    rng = np.random.default_rng(seed)
    return pd.DataFrame({"agent_id": range(1, n + 1), "location": "greater_sydney",
                         "age": rng.choice(categories("age"), n), "sex": rng.choice(["female", "male"], n),
                         "weight": 1.0, "income": "$500-999"})


def test_country_shares_and_generations():
    out = add_background(_agents(), COB, HERITAGE, PARAMS)
    share = out["country_of_birth"].value_counts(normalize=True)
    assert share["australia"] == pytest.approx(0.60, abs=0.015)
    assert share["china"] == pytest.approx(0.25, abs=0.015)
    born_here = out[out["country_of_birth"] == "australia"]
    assert (born_here["generation"] == "second").mean() == pytest.approx(0.4, abs=0.02)
    assert set(born_here.loc[born_here["generation"] == "third_plus", "cultural_background"]) == {"australian"}
    migrants = out[out["country_of_birth"] != "australia"]
    assert (migrants["generation"] == "first").all()
    assert (migrants["cultural_background"] == migrants["country_of_birth"].map(COUNTRY_BACKGROUND)).all()


def test_keeps_other_columns_and_is_repeatable():
    agents = _agents(500)
    once = add_background(agents, COB, HERITAGE, PARAMS)
    twice = add_background(once, COB, HERITAGE, PARAMS)
    pd.testing.assert_frame_equal(once, twice)
    pd.testing.assert_frame_equal(once[agents.columns], agents)


def test_second_generation_estimate_removes_migrants():
    rows = []
    for anc, both_os, both_aus in [("Lebanese", 100, 5), ("English", 50, 300), ("Other", 40, 10),
                                   ("Total_Persons", 150, 300)]:
        rows += [("greater_sydney", anc, "Both_parents_born_overseas", both_os),
                 ("greater_sydney", anc, "Father_only_born_overseas", 0),
                 ("greater_sydney", anc, "Mother_only_born_overseas", 0),
                 ("greater_sydney", anc, "Both_parents_born_in_Australia", both_aus)]
    ancestry = pd.DataFrame(rows, columns=["location", "ancestry", "parents", "count"])
    # 60 Lebanon-born and 30 Nepal-born migrants
    migrants = pd.DataFrame([("greater_sydney", "Lebanon", 60), ("greater_sydney", "Nepal", 30)],
                            columns=["location", "category", "count"])
    share, table = australian_born_backgrounds(ancestry, migrants)
    assert share["greater_sydney"] == pytest.approx(60 / 360)       # (150 - 90) / (60 + 300)
    second = table[table["generation"] == "second"].set_index("cultural_background")["share"]
    # Lebanese 100-60=40, English 50, Other 40-30=10 -> all of it to Nepalese
    assert second["lebanese"] == pytest.approx(0.4)
    assert second["english"] == pytest.approx(0.5)
    assert second["nepalese"] == pytest.approx(0.1)
    third = table[table["generation"] == "third_plus"].set_index("cultural_background")["share"]
    assert "other" not in third and third.sum() == pytest.approx(1.0)


def test_every_country_background_has_a_region():
    missing = {bg for bg in COUNTRY_BACKGROUND.values() if region_of(bg) == "other"}
    assert missing <= {"other_overseas", "mauritian"}
    assert len(COUNTRIES) == len({v[0] for v in COUNTRIES.values()})


def _row(**kw):
    base = dict(agent_id=1, age="25-34", sex="female", location="greater_sydney", work="full_time",
                income="$1000-1499", living="lone_person", household_size=1, household_type="lone_person",
                household_income_weekly=1200.0, spend_restaurants_weekly=30.0, spend_takeaway_weekly=20.0,
                spend_takeaway_coffee_weekly=10.0, spend_groceries_weekly=80.0, price_sensitivity=0.5,
                novelty_seeking=0.5, habit_loyalty=0.5, word_of_mouth_reach=2, uses_delivery_apps=True,
                diet_vegetarian=False, diet_halal=False)
    base.update(kw)
    return next(pd.DataFrame([base]).itertuples(index=False))


def test_origin_wording():
    assert "Born in Lebanon" in origin(_row(country_of_birth="lebanon", generation="first",
                                            cultural_background="lebanese"))
    assert "parents migrated" in origin(_row(country_of_birth="australia", generation="second",
                                             cultural_background="chinese"))
    assert "Origin:" in persona_prompt(_row(country_of_birth="australia", generation="third_plus",
                                            cultural_background="australian"))
    assert origin(_row()) == ""                                  # older agents without the columns


def test_born_here_flagged_for_migrants():
    card = {"first_name": "Rania", "occupation": "pharmacist", "voice": "Calm.",
            "backstory": "Rania was born and raised in Sydney and works in a pharmacy in Bankstown.",
            "daily_routine": "She opens the shop at eight.", "food_and_money": "Cooks most nights."}
    migrant = _row(country_of_birth="lebanon", generation="first", cultural_background="lebanese")
    local = _row(country_of_birth="australia", generation="second", cultural_background="lebanese")
    assert "born in Australia but facts say born overseas" in check_facts(card, migrant)
    assert not check_facts(card, local)


def test_prompt_states_name_pronouns_and_reason():
    row = _row(first_name="Rania", work="not_in_labour_force", not_working_reason="studying", age="15-19")
    text = persona_prompt(row)
    assert "First name: Rania" in text and "she/her" in text and "full-time student" in text


@pytest.mark.parametrize("guess,expected", [("east_asian", "east_asian"), ("South Asian", "south_asian"),
                                            ("Anglo-Australian", "anglo_celtic"), ("Middle Eastern", "middle_eastern"),
                                            ("South-East Asian", "southeast_asian"), ("martian", None)])
def test_snap_region(guess, expected):
    assert snap_region(guess) == expected
