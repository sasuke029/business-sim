"""Turn an agent's row into a prompt, and read the model's reply.

The row stays the source of truth for every number in the simulation. The
persona card only gives the agent a voice for judgment calls and explanations.
"""
import json
import re

from src.population.background import COUNTRY_DISPLAY, REGIONS, background_label

FIELDS = {
    "first_name": "exactly the first name given in the facts",
    "occupation": "their job, consistent with their work status and income; if they are not in paid work, "
                  "a short description that matches the reason given in the facts (if retired, include what "
                  "they used to do)",
    "backstory": "2 to 3 sentences about their life right now",
    "daily_routine": "1 to 2 sentences about a typical weekday",
    "food_and_money": "1 to 2 sentences on how they decide where to eat and what they will pay",
    "voice": "1 sentence on how they talk (tone, phrases), no catchphrase clichés",
}

LOCATION = {"greater_sydney": "Greater Sydney", "rest_of_nsw": "regional New South Wales (outside Sydney)"}
INCOME = {"nil_or_negative": "no personal income", "$1-499": "under $500 a week", "$500-999": "$500 to $999 a week",
          "$1000-1499": "$1,000 to $1,499 a week", "$1500-1999": "$1,500 to $1,999 a week",
          "$2000+": "$2,000 or more a week"}
WORK = {"full_time": "works full-time in a paid job", "part_time": "works part-time in a paid job",
        "unemployed": "has no job and is looking for work",
        "not_in_labour_force": "not in paid work at all, not even part-time or casual"}
NOT_WORKING_REASON = {
    "retired": "retired",
    "studying": "a full-time student (school, TAFE or university, whichever fits their age)",
    "caring_for_children": "stays home to look after their children",
    "home_duties": "looks after the home",
    "caring_for_someone": "cares for a family member who is elderly, ill or disabled",
    "health_condition": "unable to work because of their own long-term health condition",
}
PRONOUNS = {"female": "she/her", "male": "he/him"}
LIVING = {"partnered": "lives with their partner",
          "lone_parent": "single parent living with their children; no partner at home",
          "child_at_home": "lives in their parents' home as an adult son or daughter; no partner or children "
                           "of their own at home",
          "other_in_family_home": "lives with relatives (for example a sibling, grandparent, aunt or uncle); "
                                  "no partner or children of their own at home",
          "group_household": "shares a house with unrelated housemates; no partner at home",
          "lone_person": "lives alone"}
HOUSEHOLD = {"couple_no_children": "couple, no children at home", "couple_with_children": "couple with children",
             "one_parent": "one-parent family", "other_family": "related adults",
             "group": "group of unrelated housemates", "lone_person": "one person"}
INCOME_ORDER = list(INCOME)
REGION_ORDER = list(REGIONS) + ["other"]
AGE_ORDER = ["15-19", "20-24", "25-34", "35-44", "45-54", "55-64", "65-74", "75-84", "85+"]


def level(x: float) -> str:
    return ("low" if x < 0.3 else "fairly low" if x < 0.45 else "moderate" if x < 0.6
            else "fairly high" if x < 0.75 else "high")


def _count(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def home_text(agent) -> str:
    """Who lives in the home, spelled out from living arrangement, household type and size,
    so the model does not invent extra relatives or leave people out."""
    n, kind, living = int(agent.household_size), agent.household_type, agent.living
    if living == "lone_person" or n == 1:
        return "Lives alone"
    if living == "partnered" and kind == "couple_with_children":
        kids = max(n - 2, 1)
        who = (f"Lives with their partner and {_count(kids, 'child', 'children')} "
               f"({'a son or daughter' if kids == 1 else 'sons or daughters'})")
    elif living == "partnered":
        extra = n - 2
        who = "Lives with their partner" + (f" and {_count(extra, 'other adult relative', 'other adult relatives')}"
                                            if extra > 0 else "") + "; no children at home"
    elif living == "lone_parent":
        who = f"Single parent living with their {_count(max(n - 1, 1), 'child', 'children')}; no partner"
    elif living == "child_at_home":
        parents = "both parents" if kind == "couple_with_children" else "one parent"
        sibs = n - (3 if kind == "couple_with_children" else 2)
        who = (f"Lives in their parents' home with {parents}"
               + (f" and {_count(sibs, 'brother or sister', 'brothers or sisters')}" if sibs > 0 else "")
               + "; no partner or children of their own")
    elif living == "other_in_family_home":
        who = (f"Lives with {_count(n - 1, 'relative', 'relatives')} (for example a sibling, grandparent, "
               f"aunt or uncle); no partner or children of their own")
    elif living == "group_household":
        who = f"Shares a house with {_count(n - 1, 'unrelated housemate', 'unrelated housemates')}; no partner"
    else:
        who = LIVING[living]
    return f"{who}. {n} people live in the home in total, nobody else"


INCOME_CONTEXT = {   # how a personal income band reads for each work status
    "full_time": {"nil_or_negative": "unusual for a full-time job", "$1-499": "very low pay for a full-time job",
                  "$500-999": "low pay for a full-time job", "$1000-1499": "below-average pay for a full-time job",
                  "$1500-1999": "about average pay for a full-time job", "$2000+": "high pay"},
    "part_time": {"nil_or_negative": "", "$1-499": "few hours or low pay", "$500-999": "a typical part-time income",
                  "$1000-1499": "good pay for part-time work", "$1500-1999": "high pay for part-time work",
                  "$2000+": "very high pay for part-time work"},
}
QUINTILE_TEXT = {"lowest": "low (bottom fifth of NSW households, allowing for household size)",
                 "second": "below average", "third": "about average", "fourth": "above average",
                 "highest": "high (top fifth of NSW households)"}
LEVELS = ["much less than most people", "less than most people", "about as much as most people",
          "more than most people", "much more than most people"]


def add_spending_levels(agents):
    """Columns describing spending relative to the whole population, so the prompt can say
    'eats out less than most people' instead of giving dollar figures to copy."""
    import pandas as pd
    out = agents.copy()
    eat = out["spend_restaurants_weekly"] + out["spend_takeaway_weekly"] + out["spend_takeaway_coffee_weekly"]
    for col, values in (("eating_out_level", eat), ("groceries_level", out["spend_groceries_weekly"])):
        out[col] = pd.qcut(values.rank(method="first"), 5, labels=LEVELS).astype(str)
    return out


def income_text(agent) -> str:
    context = INCOME_CONTEXT.get(agent.work, {}).get(agent.income, "")
    return INCOME[agent.income] + (f" ({context})" if context else "")


def _people(n: int) -> str:
    if n == 1:
        return "They live alone"
    if n == 2:
        return "Exactly 2 people live in the home: them and one other person, nobody else"
    return f"Exactly {n} people live in the home in total, including them"


def origin(agent) -> str:
    """Where the person was born and their family background, in plain words.
    Agents built before the background step have no such columns: return ''."""
    country = getattr(agent, "country_of_birth", None)
    if not isinstance(country, str):
        return ""
    bg = background_label(agent.cultural_background)
    if agent.generation == "first":
        if country == "other_overseas":
            return "Born overseas and moved to Australia"
        return f"Born in {COUNTRY_DISPLAY[country]} and moved to Australia; {bg} background"
    if agent.generation == "second":
        return f"Born in Australia; one or both parents migrated here. Family background: {bg}"
    if agent.cultural_background == "australian":
        return "Born in Australia; family has been in Australia for generations"
    return f"Born in Australia; family has been in Australia for generations ({bg} descent)"


def _given(agent, column):
    value = getattr(agent, column, None)
    return value if isinstance(value, str) and value else None


def work_text(agent) -> str:
    text = WORK[agent.work]
    reason = _given(agent, "not_working_reason")
    return f"{text}; {NOT_WORKING_REASON[reason]}" if reason else text


def describe(agent) -> str:
    """Plain-language facts about one agent."""
    eat_out = agent.spend_restaurants_weekly + agent.spend_takeaway_weekly + agent.spend_takeaway_coffee_weekly
    eat_level, grocery_level = _given(agent, "eating_out_level"), _given(agent, "groceries_level")
    quintile = _given(agent, "income_quintile")
    diet = [d for d, flag in (("vegetarian", agent.diet_vegetarian), ("looks for halal food", agent.diet_halal)) if flag]
    name = _given(agent, "first_name")
    lines = [
        *([f"First name: {name}"] if name else []),
        f"Age: {agent.age}",
        f"Sex: {agent.sex} (pronouns {PRONOUNS[agent.sex]})",
        f"Lives in: {LOCATION[agent.location]}",
        *([f"Origin: {origin(agent)}"] if origin(agent) else []),
        f"Work: {work_text(agent)}",
        f"Own income: {income_text(agent)}",
        f"Home: {home_text(agent)}",
        (f"Household income: {QUINTILE_TEXT[quintile]}" if quintile
         else f"Household income: about ${agent.household_income_weekly:,.0f} a week"),
        (f"Spending: eats out and buys takeaway {eat_level}; spends on groceries {grocery_level}"
         if eat_level and grocery_level else
         f"Spends about ${eat_out:,.0f} a week eating out and on takeaway, ${agent.spend_groceries_weekly:,.0f} on groceries"),
        f"Price sensitivity: {level(agent.price_sensitivity)}",
        f"Keen to try new places: {level(agent.novelty_seeking)}",
        f"Sticks with familiar places: {level(agent.habit_loyalty)}",
        f"Tells others about places they like: {'a lot' if agent.word_of_mouth_reach >= 10 else 'sometimes' if agent.word_of_mouth_reach >= 3 else 'rarely'}",
        f"Uses food delivery apps: {'yes' if agent.uses_delivery_apps else 'no'}",
        f"Diet: {', '.join(diet) if diet else 'no particular restrictions'}",
    ]
    return "\n".join(lines)


SYSTEM = (
    "You write short, realistic character sketches of ordinary people living in New South Wales, Australia, "
    "for a market research simulation.\n"
    "Rules:\n"
    "1. Every fact given is true. Never contradict one. In particular, only give the person a partner or "
    "children if the facts say so, and only give them a paid job if the facts say they work.\n"
    "2. Write in the third person.\n"
    "3. Do not repeat the wording of the facts, do not quote their dollar amounts, and never mention "
    "scores, ratings or traits by name. Show them through concrete everyday details instead.\n"
    "4. Make their money situation clear from those details (what they can and cannot afford).\n"
    "5. People in NSW do every kind of work: trades, retail, hospitality, health, aged care, teaching, "
    "office, transport, warehousing, cleaning, construction, farming and more. Pick a job that fits the "
    "facts, not the first one that comes to mind.\n"
    "6. Be specific and believable, not a stereotype, and avoid dramatic events unless the facts suggest them.\n"
    "7. Use the first name given. Their origin can show in small details (family, languages, food at home, "
    "how long they have been in Australia), but they are an ordinary NSW local, and their background is not "
    "the whole story.\n"
    "8. Refer to the person as he or she, as the facts say, never as they.\n"
    "Use Australian English. Reply with a single JSON object and nothing else."
)


def persona_prompt(agent) -> str:
    keys = "\n".join(f'  "{k}": {v}' for k, v in FIELDS.items())
    return f"Facts about the person:\n{describe(agent)}\n\nReturn JSON with exactly these keys:\n{keys}"


def parse_json(text: str) -> dict:
    """Read a JSON object from a model reply, tolerating code fences and chatter."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in reply")
    return json.loads(text[start:end + 1])


PARTNER = r"\b(his|her|their) (wife|husband|partner|boyfriend|girlfriend|fianc[eé]e?)\b|\bhis wife\b|\bher husband\b"
OWN_KIDS = r"\b(his|her) (\w+ )?(kids|children|son|sons|daughter|daughters)\b"
HAS_JOB = (r"\b(part|full)[- ]time (\w+ ){0,2}(job|work|role|position)\b|\bworks? (as|at|in) (a|an|the)\b"
           r"|\b(heads?|goes|going|commutes?) (off )?to work\b|\bat work\b|\bher job\b|\bhis job\b")
NOT_WORKING_OK = r"\b(retired|retiree|former|formerly|ex-|unemployed|looking for|job[- ]?seeker|student|carer|"\
                 r"stay[- ]at[- ]home|homemaker|volunteer|none|not working|between jobs|parent|mum|mother|dad|"\
                 r"father|home|caring|health|unable|illness|injury|disabilit)"
REASON_WORDS = {"retired": r"retire", "studying": r"student|study|studying|school|uni|tafe",
                "caring_for_children": r"parent|mum|mother|dad|father|stay[- ]at[- ]home|children|kids",
                "home_duties": r"home|house|homemaker", "caring_for_someone": r"carer|caring|care"}
PARENT_WORDS = r"\b(stay[- ]at[- ]home (parent|mum|dad|mother|father)|full[- ]time (parent|mum|dad|mother|father))\b"
SHE = r"\b(she|her|hers|herself)\b"
HE = r"\b(he|him|his|himself)\b"
YOUNG_KIDS = r"\b((young|little|small|school[- ]age|primary[- ]school) (kids|children|son|sons|daughter|daughters|ones)" \
             r"|toddlers?|bab(y|ies)|newborns?)\b"
PLACE_NAMES = {"brisbane", "melbourne", "perth", "darwin", "hobart", "canberra", "newcastle", "wollongong",
               "tamworth", "dubbo", "parramatta", "bondi"}
BORN_HERE = (r"\b(born|grew up|raised)( and (raised|bred))? (here|in (sydney|australia|nsw|new south wales|"
             r"the (western|northern|eastern|inner) suburbs))\b|\b(sydney|aussie|australian)[- ]born\b")
TRAIT_WORDS = r"price[- ]sensitiv|novelty|habit loyalty|word[- ]of[- ]mouth|\bscore\b|\brating\b|\b0?\.\d+\b"


HOURS = r"\bworks? {0}[- ]time\b|\b{0}[- ]time (\w+ ){{0,2}}(job|work|role|position|hours)\b"
OTHER_PERSON = r"\b(partner|husband|wife|boyfriend|girlfriend|son|daughter|mother|father|mum|mom|dad|brother|" \
               r"sister|cousin|aunt|uncle|grandmother|grandfather|housemate|flatmate|friend|parents?|kids|children)\b"


def _says_about_them(pattern: str, text: str) -> bool:
    """True if `pattern` appears without another person named just before it.
    Stops 'her partner works part-time' counting as the agent's own hours."""
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        m = re.search(pattern, sentence, re.I)
        if not m:
            continue
        before = " ".join(sentence[:m.start()].split()[-3:])     # the few words just before
        if not re.search(OTHER_PERSON, before, re.I):
            return True
    return False


def check_facts(card: dict, agent) -> list:
    """Rule checks for the contradictions small models make most often.
    Returns a list of problems (empty = no problem found)."""
    text = " ".join(card[k] for k in ("backstory", "daily_routine", "food_and_money"))
    problems = []
    if re.search(r"\b(I|I'm|I've|I'd|my|me)\b", card["backstory"]):
        problems.append("first person")
    if re.search(TRAIT_WORDS, text + " " + card["voice"], re.I):
        problems.append("names a trait or score")
    if card["first_name"].strip().lower() in PLACE_NAMES:
        problems.append("first name is a place")
    if agent is None:
        return problems
    everything = " ".join(card[k] for k in ("occupation", "backstory", "daily_routine", "food_and_money"))
    she, he = len(re.findall(SHE, everything, re.I)), len(re.findall(HE, everything, re.I))
    sex = getattr(agent, "sex", None)
    if (sex == "male" and she > he) or (sex == "female" and he > she):
        problems.append(f"written as the wrong sex (facts say {sex})")
    elif sex in ("male", "female") and she + he == 0:
        problems.append("no he/she for the person")
    name = _given(agent, "first_name")
    if name and name.lower() not in everything.lower():
        problems.append(f"does not use the given name {name}")
    reason = _given(agent, "not_working_reason")
    if reason in REASON_WORDS and not re.search(REASON_WORDS[reason], card["occupation"], re.I):
        problems.append(f"occupation does not match the reason not working ({reason})")
    if (re.search(PARENT_WORDS, card["occupation"], re.I)
            and getattr(agent, "household_type", None) not in ("couple_with_children", "one_parent")):
        problems.append("stay-at-home parent but no children at home")
    if agent.work == "full_time" and (re.match(r"\s*part[- ]time", card["occupation"], re.I)
                                      or _says_about_them(HOURS.format("part"), text)):
        problems.append("part-time but facts say full-time")
    if agent.work == "part_time" and (re.match(r"\s*full[- ]time", card["occupation"], re.I)
                                      or _says_about_them(HOURS.format("full"), text)):
        problems.append("full-time but facts say part-time")
    no_kids_home = getattr(agent, "household_type", None) in ("couple_no_children", "lone_person", "group")
    if no_kids_home and re.search(YOUNG_KIDS, text, re.I) and not re.search(r"\bgrandchild|\bgrandkid|\bnie(ce|phew)", text, re.I):
        problems.append("young children but facts say no children at home")
    if agent.living != "partnered" and re.search(PARTNER, text, re.I):
        problems.append("partner but facts say no partner")
    if agent.living in ("child_at_home", "other_in_family_home", "group_household") and re.search(OWN_KIDS, text, re.I):
        problems.append("own children but facts say none at home")
    if agent.living == "lone_person" and re.search(r"\blives? with\b", text, re.I):
        problems.append("lives with someone but facts say alone")
    if agent.work in ("not_in_labour_force", "unemployed"):
        if not re.search(NOT_WORKING_OK, card["occupation"], re.I):
            problems.append("occupation is a current job but facts say not working")
        elif re.search(HAS_JOB, text, re.I):
            problems.append("describes a job but facts say not working")
    if getattr(agent, "generation", None) == "first" and re.search(BORN_HERE, text, re.I):
        problems.append("born in Australia but facts say born overseas")
    if agent.work in ("full_time", "part_time") and _says_about_them(
            r"\b(enjoying|in|into|since) (his|her) retirement\b|\b(is|now|recently|semi[- ])retired\b", text):
        problems.append("described as retired but facts say working")
    if agent.work in ("full_time", "part_time") and re.match(r"\s*(retired|retiree|unemployed)", card["occupation"], re.I):
        problems.append("retired or unemployed but facts say working")
    return problems


def validate_persona(data: dict, agent=None) -> dict:
    missing = [k for k in FIELDS if not str(data.get(k, "")).strip()]
    if missing:
        raise ValueError(f"missing fields: {missing}")
    card = {k: " ".join(str(data[k]).split()) for k in FIELDS}
    name = _given(agent, "first_name") if agent is not None else None
    if name and name.lower() in " ".join(card.values()).lower():
        card["first_name"] = name          # the code chose the name; keep its spelling
    if len(card["backstory"]) < 40:
        raise ValueError("backstory too short")
    problems = check_facts(card, agent)
    if problems:
        raise ValueError("; ".join(problems))
    return card


def card_text(card: dict) -> str:
    return (f"{card['first_name']}, {card['occupation']}. {card['backstory']} {card['daily_routine']} "
            f"{card['food_and_money']} {card['voice']}")


def guess_prompt(card: dict) -> str:
    return (
        f"Here is a description of a person in New South Wales:\n\n{card_text(card)}\n\n"
        f"Guess their age band, one of: {AGE_ORDER}\n"
        f"their own weekly income band, one of: {INCOME_ORDER}\n"
        f"and their family background, one of: {REGION_ORDER}\n"
        'Reply with JSON only: {"age": "...", "income": "...", "background": "..."}'
    )


def snap_age(guess: str):
    """Map a free-form age answer such as '50-54' or '52' to one of our bands."""
    if guess in AGE_ORDER:
        return guess
    m = re.search(r"\d+", str(guess))
    if not m:
        return None
    n = int(m.group())
    lows = [15, 20, 25, 35, 45, 55, 65, 75, 85]
    return AGE_ORDER[max(i for i, low in enumerate(lows) if n >= low)] if n >= 15 else AGE_ORDER[0]


def snap_region(guess: str):
    g = re.sub(r"[\s-]+", "_", str(guess).strip().lower())
    if g in REGION_ORDER:
        return g
    for key, region in (("anglo", "anglo_celtic"), ("aborig", "aboriginal"), ("indigenous", "aboriginal"),
                        ("south_east", "southeast_asian"), ("southeast", "southeast_asian"),
                        ("south_asia", "south_asian"), ("east_asia", "east_asian"), ("middle", "middle_eastern"),
                        ("europ", "european"), ("pacific", "pacific"), ("latin", "latin_american")):
        if key in g:
            return region
    return None


def snap_income(guess: str):
    if guess in INCOME_ORDER:
        return guess
    g = str(guess).lower()
    if re.search(r"nil|none|no income|negative|^\$?0\b", g):
        return "nil_or_negative"
    m = re.search(r"\d[\d,]*", g)
    if not m:
        return None
    n = int(m.group().replace(",", ""))
    return ("$1-499" if n < 500 else "$500-999" if n < 1000 else "$1000-1499" if n < 1500
            else "$1500-1999" if n < 2000 else "$2000+")


GUESS_SYSTEM = "You estimate facts about people from short descriptions. Reply with a single JSON object and nothing else."
