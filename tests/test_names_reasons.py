from collections import Counter

import numpy as np
import pandas as pd

from src.personas.prompt import check_facts, validate_persona
from src.population.layer_c import add_not_working_reason, load_config
from src.population.names import AUSTRALIAN, HERITAGE, HERITAGE_EXTRA, add_names
from src.population.schema import categories

CFG = load_config("config/layer_c.yaml")


def _people(n=6000, seed=0, **fixed):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({"agent_id": range(1, n + 1), "age": rng.choice(categories("age"), n),
                       "sex": rng.choice(["female", "male"], n),
                       "cultural_background": rng.choice(["english", "chinese", "lebanese", "irish",
                                                          "other_overseas"], n),
                       "generation": rng.choice(["first", "second", "third_plus"], n),
                       "work": "not_in_labour_force", "living": rng.choice(["partnered", "lone_person"], n),
                       "household_type": rng.choice(["couple_with_children", "couple_no_children"], n)})
    for k, v in fixed.items():
        df[k] = v
    return df


def test_names_fit_sex_and_are_spread_evenly():
    out = add_names(_people())
    female_names = {n for (era, sex), pool in AUSTRALIAN.items() if sex == "female" for n in pool.split()}
    male_names = {n for (era, sex), pool in AUSTRALIAN.items() if sex == "male" for n in pool.split()}
    for (f, m) in list(HERITAGE.values()) + list(HERITAGE_EXTRA.values()):
        female_names |= set(f.split())
        male_names |= set(m.split())
    men = out[out.sex == "male"]
    assert men.first_name.isin(male_names).all()
    counts = Counter(out.first_name)
    assert max(counts.values()) < 0.01 * len(out) * 3          # no runaway favourite
    assert add_names(_people()).first_name.equals(out.first_name)   # repeatable


def test_first_generation_mostly_heritage_names():
    out = add_names(_people(cultural_background="lebanese", generation="first"))
    f, m = HERITAGE["lebanese"]
    assert out.first_name.isin(set(f.split()) | set(m.split())).mean() > 0.9


def test_not_working_reasons():
    out = add_not_working_reason(_people(), CFG, np.random.default_rng(0))
    old = out[out.age.isin(["75-84", "85+"])]
    assert (old.not_working_reason == "retired").mean() > 0.9
    young = out[out.age == "15-19"]
    assert (young.not_working_reason == "studying").mean() > 0.8
    kids = out.not_working_reason == "caring_for_children"
    assert (out.loc[kids, "household_type"] == "couple_with_children").all()
    working = add_not_working_reason(_people(n=50, work="full_time"), CFG, np.random.default_rng(0))
    assert (working.not_working_reason == "").all()


def _agent(**kw):
    base = dict(agent_id=1, age="65-74", sex="male", location="greater_sydney", work="not_in_labour_force",
                income="$500-999", living="partnered", household_size=2, household_type="couple_no_children",
                first_name="Robert", not_working_reason="retired")
    base.update(kw)
    return next(pd.DataFrame([base]).itertuples(index=False))


def _card(occupation, backstory="Robert retired from the railways and he walks every morning.", name="Robert"):
    return {"first_name": name, "occupation": occupation, "backstory": backstory,
            "daily_routine": "He reads the paper.", "food_and_money": "He cooks at home.", "voice": "Gruff."}


def test_checks_for_name_reason_and_pronouns():
    agent = _agent()
    assert check_facts(_card("retired train driver"), agent) == []
    assert any("reason" in p for p in check_facts(_card("full-time university student"), agent))
    assert "stay-at-home parent but no children at home" in check_facts(_card("stay-at-home parent"), agent)
    assert any("given name" in p for p in check_facts(
        _card("retired train driver", backstory="Kymir retired from the railways and he walks daily.",
              name="Kymir"), agent))
    they = {**_card("retired train driver"), "backstory": "Robert retired from the railways years ago.",
            "daily_routine": "They read the paper.", "food_and_money": "They cook at home."}
    assert "no he/she for the person" in check_facts(they, agent)


def test_given_name_spelling_kept():
    card = validate_persona(_card("retired train driver", name="ROBERT"), _agent())
    assert card["first_name"] == "Robert"


def test_home_text_spells_out_who_lives_there():
    from src.personas.prompt import home_text
    assert home_text(_agent(living="child_at_home", household_type="couple_with_children", household_size=3)) \
        .startswith("Lives in their parents' home with both parents; no partner")
    assert "2 children" in home_text(_agent(living="lone_parent", household_type="one_parent", household_size=3))
    assert "1 relative" in home_text(_agent(living="other_in_family_home", household_type="other_family",
                                            household_size=2))
    assert home_text(_agent(living="lone_person", household_type="lone_person", household_size=1)) == "Lives alone"


def test_working_person_written_as_retired():
    worker = _agent(work="part_time", not_working_reason="", age="45-54")
    card = _card("tradesperson", backstory="At 45, Robert is enjoying his retirement and he does odd jobs.")
    assert "described as retired but facts say working" in check_facts(card, worker)
    card = _card("tradesperson", backstory="Robert's father is retired and he visits him on Sundays.")
    assert "described as retired but facts say working" not in check_facts(card, worker)


def test_spending_levels_are_fifths():
    from src.personas.prompt import add_spending_levels
    a = add_spending_levels(pd.read_csv("data/processed/agents.csv"))
    assert a["eating_out_level"].value_counts().nunique() == 1          # 400 in each of 5 levels
