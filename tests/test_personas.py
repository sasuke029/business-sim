import json

import pandas as pd
import pytest

from src.personas.evaluate import consistency, diversity, summarise
from src.personas.generate import load_done, run
from src.personas.prompt import describe, parse_json, persona_prompt, validate_persona

_ALL = pd.read_csv("data/processed/agents.csv")
# working, partnered women: the sample card below fits all of them
AGENTS = _ALL[(_ALL.living == "partnered") & _ALL.work.isin(["full_time", "part_time"])
              & (_ALL.sex == "female")].head(5).assign(first_name="Mel")

GOOD = {"first_name": "Mel", "occupation": "dental nurse",
        "backstory": "Mel moved to Wollongong for work three years ago and shares a place near the beach.",
        "daily_routine": "Starts early at the clinic and walks home.",
        "food_and_money": "Watches what she spends but treats herself to Thai on Fridays.",
        "voice": "Warm and quick, laughs a lot."}


class FakeClient:
    """Stands in for Ollama: replies from a list, then repeats the last reply."""
    name = "fake"

    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    def chat(self, system, user, seed=0):
        self.calls += 1
        return self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]


def test_description_reflects_the_row():
    a = next(AGENTS.itertuples(index=False))
    text = describe(a)
    assert a.age in text and "Price sensitivity" in text
    assert "0." not in persona_prompt(a)        # raw scores never reach the model


def test_parse_json_handles_fences_and_chatter():
    assert parse_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}
    with pytest.raises(ValueError):
        parse_json("no json here")


def test_validation_rejects_bad_cards():
    assert validate_persona(GOOD)["first_name"] == "Mel"
    with pytest.raises(ValueError):
        validate_persona({**GOOD, "voice": ""})
    with pytest.raises(ValueError):
        validate_persona({**GOOD, "backstory": "Her price sensitivity score is 0.7 and she likes food a lot."})
    with pytest.raises(ValueError):
        validate_persona({**GOOD, "backstory": "I moved to Wollongong for work three years ago and love the beach."})


class Row:
    def __init__(self, living="partnered", work="full_time"):
        self.living, self.work = living, work


def test_fact_checks_catch_real_mistakes():
    from src.personas.prompt import check_facts
    kids = {**GOOD, "backstory": "Kayla juggles her job with caring for her two kids and helping her partner study."}
    assert "partner but facts say no partner" in check_facts(kids, Row("child_at_home", "part_time"))
    assert "own children but facts say none at home" in check_facts(kids, Row("child_at_home", "part_time"))
    assert check_facts(kids, Row("partnered", "part_time")) == []
    garden = {**GOOD, "occupation": "Retiree with a part-time garden maintenance job",
              "daily_routine": "Heads out to her part-time gardening job in the morning."}
    assert "describes a job but facts say not working" in check_facts(garden, Row("lone_person", "not_in_labour_force"))
    assert check_facts({**GOOD, "occupation": "Library Assistant"}, Row("partnered", "not_in_labour_force")) == \
        ["occupation is a current job but facts say not working"]
    retired = {**GOOD, "occupation": "retired librarian"}
    assert check_facts(retired, Row("partnered", "not_in_labour_force")) == []
    assert check_facts(retired, Row("partnered", "full_time")) == ["retired or unemployed but facts say working"]
    alone_ok = {**GOOD, "occupation": "retired bookkeeper", "backstory": "Gloria lives alone; her two grown children live interstate and ring on Sundays."}
    assert check_facts(alone_ok, Row("lone_person", "not_in_labour_force")) == []


def test_guess_snapping():
    from src.personas.prompt import snap_age, snap_income
    assert snap_age("50-54") == "45-54" and snap_age("60-64") == "55-64" and snap_age("85+") == "85+"
    assert snap_income("$1,200 a week") == "$1000-1499" and snap_income("Nil") == "nil_or_negative"
    assert snap_income("$2000+") == "$2000+" and snap_age("unknown") is None


def test_run_retries_writes_and_resumes(tmp_path):
    out = tmp_path / "personas.jsonl"
    client = FakeClient(["not json", json.dumps(GOOD)])
    stats = run(client, AGENTS, out, limit=3, log=lambda *_: None)
    assert stats["written"] == 3 and client.calls == 4        # one retry, then three good replies
    assert load_done(out) == set(AGENTS.agent_id.head(3))
    stats = run(FakeClient([json.dumps(GOOD)]), AGENTS, out, log=lambda *_: None)
    assert stats["written"] == 2                               # only the two still missing


def test_run_skips_agents_that_never_give_valid_json(tmp_path):
    stats = run(FakeClient(["nope"]), AGENTS, tmp_path / "p.jsonl", limit=2, max_retries=2, log=lambda *_: None)
    assert stats["written"] == 0 and len(stats["failed"]) == 2


def test_consistency_scoring():
    cards = {int(a): GOOD for a in AGENTS.agent_id}
    first = AGENTS.iloc[0]
    client = FakeClient([json.dumps({"age": first.age, "income": first.income})])
    table = consistency(client, AGENTS, cards)
    assert table.loc[table.agent_id == first.agent_id, "age_off_by"].item() == 0
    s = summarise(table)
    assert s["checked"] == 5 and s["age_within_one_band_pct"] is not None


def test_diversity_flags_identical_cards():
    same = diversity({i: GOOD for i in range(10)})
    assert same["unique_first_names_pct"] == 10.0
    assert same["mean_backstory_word_overlap"] == 1.0


def _card(backstory, occupation="nurse", name="Sam"):
    return {"first_name": name, "occupation": occupation, "backstory": backstory,
            "daily_routine": "Up early most days.", "food_and_money": "Cooks at home.", "voice": "Dry."}


def test_newer_checks():
    from src.personas.prompt import check_facts
    woman = next(_ALL[(_ALL.sex == "female") & (_ALL.work == "full_time")
                      & (_ALL.household_type == "couple_no_children")].head(1).itertuples(index=False))
    man = next(_ALL[(_ALL.sex == "male")].head(1).itertuples(index=False))
    assert any("wrong sex" in p for p in check_facts(_card("Sam loves his job and his garden."), woman))
    assert any("wrong sex" in p for p in check_facts(_card("Sam loves her job and her garden."), man))
    assert "part-time but facts say full-time" in check_facts(_card("She works part-time at the library."), woman)
    assert "part-time but facts say full-time" not in check_facts(
        _card("Her partner works part-time, so she does long shifts."), woman)
    assert "young children but facts say no children at home" in check_facts(
        _card("She spends weekends with her two young children."), woman)
    assert "young children but facts say no children at home" not in check_facts(
        _card("When she was young she lived in Dubbo."), woman)
    assert "first name is a place" in check_facts(_card("Brisbane loves his ute.", name="Brisbane"), None)


def test_resume_after_cut_off_write(tmp_path):
    out = tmp_path / "personas.jsonl"
    run(FakeClient([json.dumps(GOOD)]), AGENTS, out, limit=2, log=lambda *_: None)
    with open(out, "a", encoding="utf-8") as f:
        f.write('{"agent_id": 999, "persona": {"first_na')          # shutdown mid-write
    stats = run(FakeClient([json.dumps(GOOD)]), AGENTS, out, log=lambda *_: None)
    assert stats["written"] == 3
    assert load_done(out) == set(AGENTS.agent_id)
