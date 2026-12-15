"""Check the persona cards (Phase 2 evaluation from the project plan).

Usage:  python -m src.personas.evaluate [--sample 100]

1. Consistency: give the model a card WITHOUT the facts and ask it to guess the
   person's age band and income band. If the guesses rarely match the real
   row, the cards are losing information and the prompt needs work.
2. Diversity: do the cards read like different people, or one voice repeated?

Writes outputs/validation/persona_eval.csv (one row per guessed card)
       outputs/validation/persona_eval_summary.json
"""
import argparse
import json
import random
import re
from collections import Counter
from itertools import combinations
from pathlib import Path

import pandas as pd
import yaml

from .llm import make_client
from src.population.background import region_of

from .prompt import (AGE_ORDER, GUESS_SYSTEM, INCOME_ORDER, check_facts, guess_prompt, parse_json,
                     snap_age, snap_income, snap_region)


def load_cards(path) -> dict:
    with open(path, encoding="utf-8") as f:
        return {r["agent_id"]: r["persona"] for r in map(json.loads, filter(str.strip, f))}


def _distance(order, a, b):
    return abs(order.index(a) - order.index(b)) if a in order and b in order else None


def consistency(client, agents: pd.DataFrame, cards: dict, sample=None, seed=0) -> pd.DataFrame:
    ids = sorted(cards)
    if sample and sample < len(ids):
        ids = sorted(random.Random(seed).sample(ids, sample))
    rows = agents.set_index("agent_id")
    out = []
    for agent_id in ids:
        try:
            guess = parse_json(client.chat(GUESS_SYSTEM, guess_prompt(cards[agent_id]), seed=agent_id))
        except ValueError:
            guess = {}
        true = rows.loc[agent_id]
        g_age, g_inc = snap_age(str(guess.get("age", ""))), snap_income(str(guess.get("income", "")))
        region = region_of(true["cultural_background"]) if isinstance(true.get("cultural_background"), str) else None
        out.append({"agent_id": agent_id, "age": true["age"], "age_guess": g_age,
                    "age_off_by": _distance(AGE_ORDER, true["age"], g_age),
                    "income": true["income"], "income_guess": g_inc,
                    "income_off_by": _distance(INCOME_ORDER, true["income"], g_inc),
                    "background": region, "background_guess": snap_region(guess.get("background", ""))})
    return pd.DataFrame(out)


def _words(text):
    return set(re.findall(r"[a-z']+", text.lower()))


def diversity(cards: dict, max_pairs=5000, seed=0) -> dict:
    values = list(cards.values())
    names = Counter(c["first_name"].strip().lower() for c in values)
    jobs = Counter(re.sub(r"^(retired|former|part[- ]time|full[- ]time)\s+", "", c["occupation"].lower()).split(" at ")[0]
                   for c in values)
    openings = Counter(" ".join(c["backstory"].lower().split()[:3]) for c in values)
    pairs = list(combinations(range(len(values)), 2))
    if len(pairs) > max_pairs:
        pairs = random.Random(seed).sample(pairs, max_pairs)
    sims = []
    for i, j in pairs:
        a, b = _words(values[i]["backstory"]), _words(values[j]["backstory"])
        sims.append(len(a & b) / len(a | b) if a | b else 0)
    return {
        "cards": len(values),
        "unique_first_names_pct": round(100 * len(names) / max(len(values), 1), 1),
        "most_common_names": names.most_common(5),
        "most_common_name_share_pct": round(100 * names.most_common(1)[0][1] / len(values), 1) if values else 0,
        "most_common_occupations": jobs.most_common(5),
        "most_common_opening_pct": round(100 * openings.most_common(1)[0][1] / len(values), 1) if values else 0,
        "most_common_opening": openings.most_common(1)[0][0] if values else "",
        "mean_backstory_word_overlap": round(sum(sims) / len(sims), 3) if sims else None,
    }


def contradictions(agents: pd.DataFrame, cards: dict) -> dict:
    """Run the rule checks over every card (useful for cards made by an older prompt)."""
    rows = agents.set_index("agent_id")
    found = Counter()
    flagged = 0
    for agent_id, card in cards.items():
        problems = check_facts(card, next(rows.loc[[agent_id]].reset_index().itertuples(index=False)))
        flagged += bool(problems)
        found.update(problems)
    return {"cards": len(cards), "with_problems_pct": round(100 * flagged / max(len(cards), 1), 1),
            "problems": dict(found.most_common()),
            "note": "Rule checks catch common contradictions only; read a sample of cards too."}


def summarise(table: pd.DataFrame) -> dict:
    def share(col, cond):
        valid = table[col].dropna()
        return round(100 * cond(valid).mean(), 1) if len(valid) else None
    bg = table.dropna(subset=["background"]) if "background" in table else table.iloc[0:0]
    bg_known = bg.dropna(subset=["background_guess"])
    non_anglo = bg_known[bg_known["background"] != "anglo_celtic"]
    anglo = bg_known[bg_known["background"] == "anglo_celtic"]
    background = {
        "checked": len(bg),
        "unreadable_guesses": len(bg) - len(bg_known),
        "exact_pct": round(100 * (bg_known["background"] == bg_known["background_guess"]).mean(), 1)
                     if len(bg_known) else None,
        "non_anglo_read_as_non_anglo_pct": round(100 * (non_anglo["background_guess"] != "anglo_celtic").mean(), 1)
                                           if len(non_anglo) else None,
        "anglo_read_as_anglo_pct": round(100 * (anglo["background_guess"] == "anglo_celtic").mean(), 1)
                                   if len(anglo) else None,
        "note": "Broad groups from src/population/background.py. A card can fairly read as Anglo-Celtic for "
                "a third-generation European-Australian, so 100% is not the goal; a low "
                "non_anglo_read_as_non_anglo_pct means names and details ignore the background.",
    }
    return {
        "background": background,
        "checked": len(table),
        "unreadable_guesses": int(table["age_off_by"].isna().sum()),
        "age_exact_pct": share("age_off_by", lambda s: s == 0),
        "age_within_one_band_pct": share("age_off_by", lambda s: s <= 1),
        "income_exact_pct": share("income_off_by", lambda s: s == 0),
        "income_within_one_band_pct": share("income_off_by", lambda s: s <= 1),
        "chance_level_note": "Random guessing gives about 11% exact on age (9 bands) and 17% on income (6 bands).",
    }


def main():
    p = argparse.ArgumentParser(description="Evaluate persona cards")
    p.add_argument("--config", default="config/personas.yaml")
    p.add_argument("--agents", default="data/processed/agents.csv")
    p.add_argument("--cards", default="data/processed/personas.jsonl")
    p.add_argument("--sample", type=int, default=100, help="cards to run the consistency check on")
    p.add_argument("--report", default="outputs/validation")
    a = p.parse_args()
    cfg = yaml.safe_load(open(a.config))
    cards = load_cards(a.cards)
    client = make_client(cfg, cfg.get("eval_model"))
    table = consistency(client, pd.read_csv(a.agents), cards, a.sample)
    report = Path(a.report)
    report.mkdir(parents=True, exist_ok=True)
    table.to_csv(report / "persona_eval.csv", index=False)
    agents = pd.read_csv(a.agents)
    summary = {"model": client.name, "cards_file": a.cards, "consistency": summarise(table),
               "contradictions": contradictions(agents, cards), "diversity": diversity(cards)}
    (report / "persona_eval_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
