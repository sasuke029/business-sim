"""First impressions: a language model, speaking as each sampled agent, chooses
between the new business and real nearby alternatives (plan section 7.2-7.3).

Language models tend to be agreeable, so the question is never "would you like
this?". It is a forced choice: a moment ("It is Friday evening and you feel like
takeaway"), four places open at that time (the new business, the agent's regular
place and two other competitors, in random order) and "none, I'll eat at home".

Calibration. Each agent answers twice, with the same places in the same order:
once with the real business, and once with a plain stand-in ("a new pizza
takeaway") that has the same price, menu, hours and features, and a plain
description of similar length instead of the real name and description.
(A first version gave the stand-in no description or menu; the model then
favoured the real business for being described in more detail, and agents
invented word of mouth for a shop that had just opened.) Any general liking for new places, or for whatever option the model
favours, shows up in both answers. The difference between how often the real
business and the stand-in are chosen is what the concept itself adds:

    concept appeal = log-odds(real chosen) - log-odds(stand-in chosen)

This number is added to the business's utility in the rules engine, so the
first impressions change every simulated day without calling the model again.
Answers are cached per business (a changed business file starts a new cache).

Usage (from the project root, with Ollama running):
    python -m src.engine.impressions --business config/businesses/takeaway_pizza.yaml --sample 20
Writes outputs/impressions/<business>-<hash>/answers.jsonl and summary.json
"""
import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from src.personas.prompt import card_text, parse_json
from src.world.hours import DAYS, hourly_demand, open_fraction
from src.world.world import World

# Bump when the questions change, so answers to older questions are not mixed in.
# v2: the stand-in keeps the real menu and gets a plain description of similar length
#     (v1 had none, and the model favoured whichever option was described in more detail).
PROMPT_VERSION = 2
LETTERS = "ABCD"
NONE_LETTER = "E"
DAY_NAMES = dict(zip(DAYS, ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]))
WANT = {"cafe": "a coffee and something to eat from a cafe", "takeaway": "takeaway food",
        "restaurant": "a meal out at a restaurant"}
SYSTEM = ("You play one real person living in New South Wales, described below. Decide what this person would "
          "actually do, the way they really behave: their budget, habits, tastes and diet. They do not have to "
          "pick a new place, and staying home is fine. Reply with a single JSON object and nothing else.")


# ---------------------------------------------------------------------------- words for options
def part_of_day(hour: int) -> str:
    return ("early morning" if hour < 9 else "morning" if hour < 11 else "lunchtime" if hour < 14
            else "afternoon" if hour < 17 else "evening" if hour < 21 else "late evening")


def price_words(index: float, reference: float) -> str:
    word = ("cheap" if index < 0.85 else "average prices" if index < 1.1 else "a bit pricey" if index < 1.3
            else "expensive")
    return f"{word}, about ${index * reference:,.0f} a head"


def quality_words(q: float) -> str:
    return ("the food is just OK" if q < 0.5 else "decent food" if q < 0.65 else "good food" if q < 0.78
            else "excellent food, very well reviewed")


def _features(features, delivery) -> str:
    words = {"halal": "halal", "vegetarian_options": "vegetarian options", "vegan_options": "vegan options",
             "family_deals": "family deals", "gluten_free_options": "gluten-free options", "kids_menu": "kids menu",
             "loyalty_program": "loyalty card", "dine_in_seating": "seating", "healthy": "healthy options",
             "premium_ingredients": "premium ingredients", "outdoor_seating": "outdoor seating"}
    out = [words.get(f, f.replace("_", " ")) for f in features] + (["on delivery apps"] if delivery else [])
    return ", ".join(out)


def competitor_text(c, reference: float, regular: bool) -> str:
    kind = {"chain": "a chain", "independent": "a local independent", "premium": "a premium",
            "specialty": "a specialty", "casual": "a casual", "mid": "a mid-range", "upmarket": "an upmarket"}
    extra = _features(c.features, c.has_delivery())
    return (f"{kind.get(c.archetype, 'a')} {c.cuisine.replace('_', ' ')} {c.category}; "
            f"{price_words(c.price_index, reference)}; {quality_words(c.quality)}"
            + (f"; {extra}" if extra else "") + ("; your usual place" if regular else ""))


PLAIN = {"cafe": "Cafe with the usual coffee, breakfasts and snacks, made to order",
         "takeaway": "{cuisine} takeaway with the usual range of mains, sides and drinks, made to order",
         "restaurant": "{cuisine} restaurant with the usual range of starters, mains and desserts"}


def plain_description(b) -> str:
    """A description with no selling points, about as long as a typical one."""
    return PLAIN[b.category].format(cuisine=b.cuisine.replace("_", " ").capitalize())


def business_text(b, cfg, placebo: bool) -> str:
    """The new business as an option. The stand-in (placebo) has the same price, menu, hours and
    features, and a plain description instead of the real name and description."""
    reference = cfg["categories"][b.category]["reference_spend_per_person"]
    kind = f"a new {b.cuisine.replace('_', ' ')} {b.category}, opened recently"
    head = kind if placebo else f"\"{b.name}\", {kind}"
    parts = [head, price_words(b.price_index(cfg), reference)]
    description = plain_description(b) if placebo else (b.description or plain_description(b))
    parts.append(description.strip().rstrip("."))
    if b.menu:
        parts.append("menu: " + ", ".join(f"{k} ${v:g}" for k, v in list(b.menu.items())[:4]))
    extra = _features(b.features, b.has_delivery())
    if extra:
        parts.append(extra)
    return "; ".join(parts)


# ---------------------------------------------------------------------------- one question
def make_question(world: World, agent, card: dict, rng, regular_index: int) -> dict:
    """A moment when the business is open, and the options shown, in a fixed random order."""
    b, cfg = world.business, world.cfg
    hourly = hourly_demand(b.category, cfg)
    day_weight = np.array([world.calendar.loc[world.calendar["day"] == d, f"demand_{b.category}"].mean()
                           * (open_fraction(b.opening_hours[d]) * hourly).sum() for d in DAYS])
    day = DAYS[rng.choice(7, p=day_weight / day_weight.sum())]
    hour_p = open_fraction(b.opening_hours[day]) * hourly
    hour = int(rng.choice(24, p=hour_p / hour_p.sum()))
    open_now = [j for j, c in enumerate(world.competitors) if open_fraction(c.opening_hours[day])[hour] > 0]
    others = [j for j in open_now if j != regular_index]
    picks = ([regular_index] if regular_index in open_now else []) + list(rng.permutation(others))
    shown = [int(x) for x in picks[:3]]
    order = list(rng.permutation(len(shown) + 1))          # position of each option; the business is last in `shown`+1
    slots = [None] * (len(shown) + 1)
    for k, pos in enumerate(order):
        slots[pos] = "new" if k == len(shown) else shown[k]
    return {"agent_id": int(agent.agent_id), "day": day, "hour": hour, "slots": slots, "regular": int(regular_index)}


def question_prompt(world: World, agent, card: dict, q: dict, placebo: bool) -> str:
    b, cfg = world.business, world.cfg
    reference = cfg["categories"][b.category]["reference_spend_per_person"]
    lines = []
    for letter, slot in zip(LETTERS, q["slots"]):
        text = (business_text(b, cfg, placebo) if slot == "new"
                else competitor_text(world.competitors[slot], reference, slot == q["regular"]))
        lines.append(f"{letter}. {text}")
    lines.append(f"{NONE_LETTER}. none of these: eat at home or skip it")
    diet = [d for d, flag in (("looks for halal food", agent.diet_halal), ("vegetarian", agent.diet_vegetarian))
            if str(flag) == "True"]
    facts = "; ".join(diet + (["uses food delivery apps"] if str(agent.uses_delivery_apps) == "True" else []))
    return (f"The person:\n{card_text(card)}" + (f"\nAlso: {facts}." if facts else "") + "\n\n"
            f"It is {DAY_NAMES[q['day']]} {part_of_day(q['hour'])} and {card['first_name']} feels like "
            f"{WANT[b.category]}. These places nearby are open:\n" + "\n".join(lines) + "\n\n"
            f"Which one does {card['first_name']} choose? Reply with JSON: "
            '{"choice": "<letter>", "reason": "<one sentence in their own words, first person>"}')


def read_choice(reply: str, n_slots: int):
    data = parse_json(reply)
    letter = str(data.get("choice", "")).strip().upper()[:1]
    valid = LETTERS[:n_slots] + NONE_LETTER
    if letter not in valid:
        raise ValueError(f"choice '{letter}' is not one of {valid}")
    return letter, " ".join(str(data.get("reason", "")).split())


# ---------------------------------------------------------------------------- running and summarising
def business_key(path) -> str:
    text = Path(path).read_text(encoding="utf-8")
    return f"{Path(path).stem}-{hashlib.sha1(text.encode()).hexdigest()[:8]}-q{PROMPT_VERSION}"


def load_cards(path="data/processed/personas.jsonl") -> dict:
    with open(path, encoding="utf-8") as f:
        return {r["agent_id"]: r["persona"] for r in map(json.loads, filter(str.strip, f))}


def collect(world: World, cards: dict, client, out_dir, sample=20, seed=0, retries=3, log=print) -> pd.DataFrame:
    """Ask `sample` local agents both questions; resumes from answers already saved."""
    from .simulate import Simulation
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    answers_path = out_dir / "answers.jsonl"
    done = set()
    if answers_path.exists():
        for line in answers_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["agent_id"], r["variant"]))
    sim = Simulation(world, {**_engine_cfg(), "runs": 1}, seed=seed)      # each agent's regular place
    rng = np.random.default_rng(seed)
    local = world.agents[world.agents["agent_id"].isin(cards)].reset_index(drop=True)
    pick = rng.choice(len(local), size=min(sample, len(local)), replace=False)
    with open(answers_path, "a", encoding="utf-8") as f:
        for n, i in enumerate(pick, 1):
            agent = next(local.iloc[[i]].itertuples(index=False))
            q_rng = np.random.default_rng(seed * 100_003 + int(agent.agent_id))
            regular = int(sim.regular[int(np.flatnonzero(sim.ids == agent.agent_id)[0])])
            q = make_question(world, agent, cards[agent.agent_id], q_rng, regular)
            for variant in ("real", "placebo"):
                if (int(agent.agent_id), variant) in done:
                    continue
                prompt = question_prompt(world, agent, cards[agent.agent_id], q, variant == "placebo")
                for attempt in range(retries):
                    try:
                        letter, reason = read_choice(client.chat(SYSTEM, prompt, seed=int(agent.agent_id) * 10 + attempt),
                                                     len(q["slots"]))
                        break
                    except (ValueError, KeyError):
                        letter, reason = None, ""
                if letter is None:
                    log(f"  agent {agent.agent_id} ({variant}): no valid answer, skipped")
                    continue
                slot = q["slots"][LETTERS.index(letter)] if letter in LETTERS else "none"
                f.write(json.dumps({"agent_id": int(agent.agent_id), "variant": variant, "model": client.name,
                                    "day": q["day"], "hour": q["hour"], "slots": q["slots"], "choice": letter,
                                    "picked": "new" if slot == "new" else ("none" if slot == "none" else "competitor"),
                                    "position_of_new": LETTERS[q["slots"].index("new")], "reason": reason,
                                    "created": datetime.now(timezone.utc).isoformat(timespec="seconds")}) + "\n")
                f.flush()
            log(f"  [{n}/{len(pick)}] agent {agent.agent_id} done")
    return read_answers(answers_path)


def _engine_cfg():
    with open("config/engine.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_answers(path) -> pd.DataFrame:
    path = Path(path)
    if not path.exists():
        return pd.DataFrame()
    return pd.DataFrame([json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()])


def _logit(k, n):
    p = (k + 0.5) / (n + 1)                 # small-sample correction, never 0 or 1
    return math.log(p / (1 - p))


def summarise(answers: pd.DataFrame, seed=0, draws=2000) -> dict:
    """Concept appeal with a bootstrap range across agents."""
    both = answers.pivot_table(index="agent_id", columns="variant", values="picked", aggfunc="first").dropna()
    if both.empty:
        raise ValueError("no agent has answered both questions yet")
    real, placebo = (both["real"] == "new").to_numpy(), (both["placebo"] == "new").to_numpy()
    n = len(both)
    appeal = _logit(real.sum(), n) - _logit(placebo.sum(), n)
    rng = np.random.default_rng(seed)
    boot = []
    for _ in range(draws):
        idx = rng.integers(0, n, n)
        boot.append(_logit(real[idx].sum(), n) - _logit(placebo[idx].sum(), n))
    pos = answers[answers["variant"] == "placebo"]
    return {
        "agents": int(n),
        "chose_real_business_pct": round(100 * real.mean(), 1),
        "chose_stand_in_pct": round(100 * placebo.mean(), 1),
        "chose_none_pct": round(100 * (answers["picked"] == "none").mean(), 1),
        "concept_appeal": round(appeal, 3),
        "concept_appeal_low": round(float(np.percentile(boot, 10)), 3),
        "concept_appeal_high": round(float(np.percentile(boot, 90)), 3),
        "changed_answer_pct": round(100 * (real != placebo).mean(), 1),
        "stand_in_chosen_by_position_pct": {p: round(100 * (g["picked"] == "new").mean(), 1)
                                           for p, g in pos.groupby("position_of_new")},
        "prompt_version": PROMPT_VERSION,
        "note": "concept_appeal is added to the business's utility in the rules engine. 0 means the name and "
                "description add nothing beyond price, menu, hours and features; +0.5 is a clear pull, -0.5 a "
                "clear push.",
    }


def find_summary(business_path, root="outputs/impressions"):
    p = Path(root) / business_key(business_path) / "summary.json"
    return json.loads(p.read_text()) if p.exists() else None


def main():
    from src.personas.llm import make_client
    p = argparse.ArgumentParser(description="First impressions of a business, from persona cards")
    p.add_argument("--business", required=True)
    p.add_argument("--sample", type=int, default=20, help="agents to ask (each answers two questions)")
    p.add_argument("--config", default="config/personas.yaml")
    p.add_argument("--cards", default="data/processed/personas.jsonl")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--out", default="outputs/impressions")
    a = p.parse_args()
    world = World.load(a.business)
    client = make_client(yaml.safe_load(open(a.config)))
    out_dir = Path(a.out) / business_key(a.business)
    print(f"First impressions of {world.business.name} from {a.sample} agents with {client.name}")
    answers = collect(world, load_cards(a.cards), client, out_dir, a.sample, a.seed)
    s = summarise(answers)
    (out_dir / "summary.json").write_text(json.dumps(s, indent=2))
    print(f"\nChose {world.business.name}: {s['chose_real_business_pct']}%   chose the plain stand-in: "
          f"{s['chose_stand_in_pct']}%   (none of them: {s['chose_none_pct']}%)")
    print(f"Concept appeal: {s['concept_appeal']:+.2f} (range {s['concept_appeal_low']:+.2f} to "
          f"{s['concept_appeal_high']:+.2f}) from {s['agents']} agents")
    print(f"Stand-in chosen by position (checks the model's letter bias): {s['stand_in_chosen_by_position_pct']}")
    real = answers[(answers["variant"] == "real")]
    print("\nWhat they said (real business):")
    for r in real.head(12).itertuples():
        print(f"  [{'chose it' if r.picked == 'new' else 'went elsewhere' if r.picked == 'competitor' else 'stayed home'}]"
              f" {r.reason}")
    print(f"\nSaved to {out_dir}/. The simulation now uses this: python -m src.engine.run --business {a.business}")


if __name__ == "__main__":
    main()
