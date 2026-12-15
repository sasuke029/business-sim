import copy
import json
import re
from datetime import date

import numpy as np
import pandas as pd
import pytest

from src.engine.impressions import (business_text, collect, make_question, read_choice,
                                    summarise, load_cards)
from src.engine.simulate import Simulation, load_engine_config, simulate
from src.world.business import Business
from src.world.world import World, load_config

CFG = load_config("config/world.yaml")
ECFG = load_engine_config("config/engine.yaml")
AGENTS = pd.read_csv("data/processed/agents.csv", keep_default_na=False)
CARDS = load_cards("data/processed/personas.jsonl")
PIZZA = {"name": "Slice of Heaven", "category": "takeaway", "cuisine": "pizza", "location": "greater_sydney",
         "average_spend_per_person": 18, "opening_hours": "16:00-22:00", "features": ["halal", "family_deals"],
         "channels": ["walk_in", "delivery_apps"], "description": "Wood-fired pizza, halal meats.",
         "menu": {"large pizza": 22}}


def world():
    return World.build(Business.from_dict(PIZZA, CFG), AGENTS, CFG, start=date(2027, 3, 1), weeks=2)


class ScriptedModel:
    """Stands in for Ollama. `rule(prompt)` returns the letter to choose."""
    name = "scripted"

    def __init__(self, rule):
        self.rule, self.calls = rule, 0

    def chat(self, system, user, seed=0):
        self.calls += 1
        return json.dumps({"choice": self.rule(user), "reason": "It suits me."})


def letter_of(prompt, pattern):
    for line in prompt.splitlines():
        m = re.match(r"^([A-E])\. (.*)$", line)
        if m and re.search(pattern, m.group(2)):
            return m.group(1)
    return "E"


def test_stand_in_hides_only_the_concept():
    w = world()
    real, plain = business_text(w.business, CFG, False), business_text(w.business, CFG, True)
    assert "Slice of Heaven" in real and "Wood-fired" in real and "large pizza $22" in real
    assert "Slice of Heaven" not in plain and "Wood-fired" not in plain
    assert "usual range" in plain and abs(len(plain) - len(real)) < 0.35 * len(real)    # similar detail
    for same in ["about $18 a head", "large pizza $22", "halal", "family deals", "on delivery apps"]:
        assert same in real and same in plain


def test_questions_show_open_places_in_random_order():
    w = world()
    sim = Simulation(w, ECFG, seed=0)
    positions = []
    for k, agent in enumerate(w.agents.head(40).itertuples(index=False)):
        q = make_question(w, agent, CARDS[agent.agent_id], np.random.default_rng(k), int(sim.regular[k]))
        assert "new" in q["slots"] and 2 <= len(q["slots"]) <= 4
        assert 16 <= q["hour"] < 22                                     # the business is open
        for s in q["slots"]:
            if s != "new":
                assert w.competitors[s].opening_hours[q["day"]] is not None
        positions.append(q["slots"].index("new"))
    assert len(set(positions)) >= 3                                      # not always in the same place


def test_read_choice():
    assert read_choice('{"choice": "b", "reason": "Cheap."}', 4) == ("B", "Cheap.")
    assert read_choice('{"choice": "E", "reason": "Tired."}', 4)[0] == "E"
    with pytest.raises(ValueError):
        read_choice('{"choice": "D"}', 3)                               # only A-C and E exist


def test_letter_bias_cancels_out(tmp_path):
    """A model that always says 'A' picks the business exactly when it is in slot A,
    in both questions, so the concept appeal is about zero."""
    answers = collect(world(), CARDS, ScriptedModel(lambda p: "A"), tmp_path, sample=30, log=lambda *_: None)
    s = summarise(answers)
    assert abs(s["concept_appeal"]) < 0.05 and s["changed_answer_pct"] == 0


def test_appealing_concept_scores_positive(tmp_path):
    def rule(prompt):           # picks the named business; never the plain stand-in
        return letter_of(prompt, r'"Slice of Heaven"') if '"Slice of Heaven"' in prompt else letter_of(prompt, r"usual place|chain")
    s = summarise(collect(world(), CARDS, ScriptedModel(rule), tmp_path, sample=20, log=lambda *_: None))
    assert s["concept_appeal"] > 1.5 and s["concept_appeal_low"] > 0


def test_answers_are_cached(tmp_path):
    model = ScriptedModel(lambda p: "E")
    collect(world(), CARDS, model, tmp_path, sample=5, log=lambda *_: None)
    first = model.calls
    collect(world(), CARDS, model, tmp_path, sample=5, log=lambda *_: None)
    assert first == 10 and model.calls == first                         # nothing asked twice


def test_engine_uses_concept_appeal():
    w = World.build(Business.from_dict(PIZZA, CFG), AGENTS, CFG, start=date(2027, 3, 1), weeks=6)
    def visits(appeal):
        e = copy.deepcopy(ECFG)
        e["concept_appeal"] = appeal
        return np.mean([simulate(w, e, seed=s).daily["visits"].sum() for s in range(3)])
    assert visits(-1.0) < visits(0.0) < visits(1.0)


def test_quote_cases_and_prompt():
    from src.engine.quotes import pick_cases, quote_prompt
    w = world()
    run = simulate(w, ECFG, seed=0)
    cases = pick_cases(run.decisions, CARDS, per_reason=2)
    assert cases and all(c.reason != "not_aware" and c.outcome == "went_elsewhere" for c in cases)
    text = quote_prompt(w, CARDS[cases[0].agent_id], cases[0])
    assert "Slice of Heaven" in text and "only reason to give" in text and '"quote"' in text


def test_quotes_stay_on_the_reason():
    from src.engine.quotes import get_quote, pick_cases, quote_prompt
    w = world()
    run = simulate(w, ECFG, seed=0)
    case = next(c for c in pick_cases(run.decisions, CARDS, per_reason=3) if c.reason == "closed_then")
    text = quote_prompt(w, CARDS[case.agent_id], case)
    assert "16:00-22:00" in text and "$22" not in text and "only reason" in text
    off_topic = ScriptedModel(lambda p: "E")
    off_topic.chat = lambda s, u, seed=0: '{"quote": "It was too pricey for me."}'
    assert get_quote(off_topic, w, CARDS[case.agent_id], case) is None
    on_topic = ScriptedModel(lambda p: "E")
    on_topic.chat = lambda s, u, seed=0: '{"quote": "By the time I was hungry it was still closed."}'
    assert get_quote(on_topic, w, CARDS[case.agent_id], case).startswith("By the time")



def test_quote_that_says_they_went_there_is_rejected():
    from src.engine.quotes import get_quote, pick_cases
    w = world()
    case = next(c for c in pick_cases(simulate(w, ECFG, seed=0).decisions, CARDS, per_reason=3) if c.reason == "price")
    model = ScriptedModel(lambda p: "E")
    model.chat = lambda s, u, seed=0: '{"quote": "I opted for Slice of Heaven because it was better value."}'
    assert get_quote(model, w, CARDS[case.agent_id], case) is None


def test_run_reports_both_versions(tmp_path, monkeypatch, capsys):
    import src.engine.run as run
    monkeypatch.setattr(run, "find_summary", lambda path: {"agents": 10, "concept_appeal": 0.8,
                                                           "concept_appeal_low": 0.4, "concept_appeal_high": 1.2})
    monkeypatch.setattr(run, "load_quotes", lambda path: {})
    run.main(["--business", "config/businesses/takeaway_pizza.yaml", "--runs", "2", "--start", "2027-03-01",
              "--out", str(tmp_path), "--no-price-response"])
    r = json.loads((tmp_path / "takeaway_pizza" / "report.json").read_text())
    s = {k: v["summary"] for k, v in r["scenarios"].items()}
    assert set(s) == {"rules only", "with first impressions"}
    assert (s["with first impressions"]["weekly sales, last 4 weeks"]["median"]
            > s["rules only"]["weekly sales, last 4 weeks"]["median"])
    out = capsys.readouterr().out
    assert "SUMMARY" in out and "ASSUMPTIONS" in out
