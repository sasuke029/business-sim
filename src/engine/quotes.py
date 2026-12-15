"""'Why I did not buy' quotes (plan section 7.2): for a sample of agents who
went elsewhere in a simulation run, the language model writes one or two
sentences in the agent's voice. The engine's own reason is given to the model,
so the quote explains a decision the rules made; it does not invent a new one.

Usage (from the project root, with Ollama running):
    python -m src.engine.quotes --business config/businesses/takeaway_pizza.yaml --per-reason 2
Writes outputs/impressions/<business>-<hash>/quotes.json
"""
import argparse
import json
import re
from pathlib import Path

import numpy as np
import yaml

from src.personas.prompt import card_text, parse_json
from src.world.world import World
from src.world.hours import format_range
from .impressions import DAY_NAMES, WANT, business_key, competitor_text, find_summary, load_cards
from .simulate import REASON_TEXT, load_engine_config, simulate

EXTRA = {"closed_then": "it was closed at the time they wanted to eat",
         "no_delivery": "they wanted delivery and it is not on the delivery apps"}
SYSTEM = ("You speak as one real person living in New South Wales, described below. Stay in character and use "
          "their way of talking. Reply with a single JSON object and nothing else.")


def pick_cases(decisions, cards, per_reason=2, top=6, seed=0):
    """The most common reasons (other than not having heard of it), and a few agents for each."""
    d = decisions[(decisions["outcome"] == "went_elsewhere") & (decisions["reason"] != "not_aware")
                  & decisions["agent_id"].isin(cards)]
    rng = np.random.default_rng(seed)
    cases = []
    for reason in d["reason"].value_counts().index[:top]:
        rows = d[d["reason"] == reason].drop_duplicates("agent_id")
        take = rows.iloc[rng.permutation(len(rows))[:per_reason]]
        cases += [r for r in take.itertuples(index=False)]
    return cases


# what the quote must be about, per engine reason: (the reason spelled out, words the quote should contain)
def spelled_out(world, case) -> tuple:
    b = world.business
    day_key = world.calendar.iloc[case.day]["day"]
    hours = format_range(b.opening_hours[day_key])
    other = world.competitors[case.chosen] if 0 <= case.chosen < len(world.competitors) else None
    cuisine = b.cuisine.replace("_", " ")
    table = {
        "closed_then": (f"{b.name} was closed when they wanted to eat (its hours that day: {hours})",
                        r"closed|shut|open|hours|not open|wasn't open|too early|too late"),
        "no_delivery": (f"they wanted delivery and {b.name} is not on the delivery apps", r"deliver"),
        "liking": (f"they do not like {cuisine} food", rf"{cuisine}|pizza|not (really )?(into|a fan)|don't (really )?like"),
        "price": ("the other place was better value for their budget", r"price|cheap|cost|afford|value|money|budget|\$"),
        "quality": ("they expected the food at the other place to be better", r"food|better|good|quality|taste|delicious"),
        "habit": ("they stuck with their usual place", r"usual|regular|always|stick|same|know"),
        "novelty": ("they prefer places they already know over new ones", r"new|know|familiar|usual|try"),
        "halal": ("they eat halal and the other place suited them better", r"halal"),
        "vegetarian": ("they are vegetarian and the other place suited them better", r"vegetarian|veg|meat"),
        "family_deals": ("the other place had family deals they wanted", r"family|deal|kids"),
        "cuisine": ("they preferred food from their own background", r"home|family|culture|background|food"),
        "concept": (f"the idea of {b.name} did not appeal to them", r"."),
        "chance": ("they just felt like something else", r"."),
    }
    why, words = table.get(case.reason, (REASON_TEXT.get(case.reason, case.reason), r"."))
    return why, words, other


def quote_prompt(world, card, case) -> str:
    b, cfg = world.business, world.cfg
    reference = cfg["categories"][b.category]["reference_spend_per_person"]
    day = DAY_NAMES[world.calendar.iloc[case.day]["day"]]
    why, _, other = spelled_out(world, case)
    went = competitor_text(other, reference, False) if other is not None else "somewhere else"
    about = f"{b.name}, a new {b.cuisine.replace('_', ' ')} {b.category}" + (
        f" ({b.description.strip().rstrip('.')})" if b.description else "")
    return (f"The person:\n{card_text(card)}\n\n"
            f"On {day} {card['first_name']} wanted {WANT[b.category]}. They know about {about}. "
            f"They went to {went} instead.\n"
            f"The reason, which is true and is the only reason to give: {why}.\n\n"
            f"In one or two sentences, in {card['first_name']}'s own words and first person, explain that reason. "
            f"Do not add other reasons and do not make up prices or other facts. "
            f"Reply with JSON: {{\"quote\": \"...\"}}")


def get_quote(client, world, card, case, tries=4):
    """Ask until the quote is about the given reason; None if it never is."""
    _, words, _ = spelled_out(world, case)
    for attempt in range(tries):
        try:
            data = parse_json(client.chat(SYSTEM, quote_prompt(world, card, case), seed=int(case.agent_id) * 10 + attempt))
        except ValueError:
            continue
        quote = " ".join(str(data.get("quote", "")).split())
        name = re.escape(world.business.name)
        says_went = re.search(rf"\b(chose|opted for|went (with|to|for)|ordered from|got (it |food )?from|picked)\s+"
                              rf"(the new place|{name}|it\b)", quote, re.I)
        if quote and re.search(words, quote, re.I) and not says_went:
            return quote
    return None


def collect_quotes(world, ecfg, cards, client, per_reason=2, seed=0, log=print) -> dict:
    """Quotes grouped by the reason's meaning: {meaning: [{agent_id, name, quote}]}."""
    run = simulate(world, ecfg, seed=seed)
    out = {}
    for case in pick_cases(run.decisions, cards, per_reason, seed=seed):
        card = cards[case.agent_id]
        quote = get_quote(client, world, card, case)
        if quote is None:
            log(f"  (no quote on topic for agent {case.agent_id}, skipped)")
            continue
        label = REASON_TEXT.get(case.reason, EXTRA.get(case.reason, case.reason))
        out.setdefault(label, []).append({"agent_id": int(case.agent_id), "name": card["first_name"], "quote": quote})
        log(f"  [{label}] {card['first_name']}: {quote}")
    return out


def main():
    from src.personas.llm import make_client
    p = argparse.ArgumentParser(description="Why-I-did-not-buy quotes")
    p.add_argument("--business", required=True)
    p.add_argument("--per-reason", type=int, default=2)
    p.add_argument("--config", default="config/personas.yaml")
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    world = World.load(a.business)
    ecfg = load_engine_config()
    imp = find_summary(a.business)
    if imp:
        ecfg["concept_appeal"] = imp["concept_appeal"]
    cards = load_cards()
    client = make_client(yaml.safe_load(open(a.config)))
    out = collect_quotes(world, ecfg, cards, client, a.per_reason, a.seed)
    path = Path("outputs/impressions") / business_key(a.business)
    path.mkdir(parents=True, exist_ok=True)
    (path / "quotes.json").write_text(json.dumps(out, indent=2, ensure_ascii=False))
    print(f"\nSaved to {path}/quotes.json")


if __name__ == "__main__":
    main()
