"""The assumptions panel (plan section 8): every assumption behind a run, with
the value actually used, whether it is data or an assumption, and its source.

Values are read from the configs at run time, so the panel always matches the
run. `matters` marks the assumptions that moved results most in the Phase 6
sensitivity analysis (docs/validation_report.md, section 7).
"""

# (group, label, where, key path or None, basis, source, matters)
# where: "business", "world", "engine", "fixed" (a fixed statement, no config value)
REGISTRY = [
    ("Your business", "Stated quality (basic, good or excellent)", "business", "quality", "your input",
     "Your own expectation; results depend on it more than on anything else", True),
    ("Your business", "Average spend per person", "business", "average_spend_per_person", "your input", "", True),
    ("Your business", "Fixed costs per week", "business", "fixed_costs_weekly", "your input", "", False),
    ("Your business", "Food and packaging cost, share of sales", "world", "default_cost_of_goods_pct", "assumption",
     "Used for break-even when you do not give one", False),
    ("Market", "Spend per visit that counts as average price", "world",
     "categories.{category}.reference_spend_per_person", "data anchor",
     "2026 prices: NSW small flat white $5.06; Sydney pub meal $22.48; combo meal $13.85-$17.55", True),
    ("Market", "Adults per outlet of this kind (sets the catchment)", "world",
     "categories.{category}.adults_per_outlet", "data + assumption",
     "ABS business counts FY2024 (19,225 cafes and restaurants, 8,120 takeaway services in NSW); "
     "45% of cafes and restaurants assumed to be cafes", True),
    ("Market", "Nearby competitors", "world", "competitors.nearby.{location}.{category}", "assumption",
     "Typical competitors are drawn by kind, cuisine, price and quality; no real addresses", False),
    ("Market", "Which spending counts for this category", "world", "categories.{category}.spend_sources",
     "data + assumption", "Household Expenditure Survey categories; cafes get a quarter of restaurant spending", False),
    ("Market", "Demand by time of day and day of week", "fixed", None, "assumption",
     "Shares per part of the day and per day in config/world.yaml", False),
    ("Market", "Public holidays", "fixed", None, "data", "NSW public holidays (holidays package)", False),
    ("People", "2,000 agents: age, sex, income, work, living arrangement", "fixed", None, "data",
     "2021 Census, NSW, fitted with iterative proportional fitting", False),
    ("People", "Households and weekly spending", "fixed", None, "data",
     "2021 Census households; Household Expenditure Survey 2015-16 scaled to 2026 prices with the CPI", True),
    ("People", "Country of birth and cultural background", "fixed", None, "data",
     "2021 Census G09 and G08", False),
    ("People", "Price sensitivity, novelty seeking, habit loyalty, word-of-mouth reach", "fixed", None, "assumption",
     "Set with sensible directions (for example lower income, more price sensitive) in config/layer_c.yaml", False),
    ("People", "Delivery app use, vegetarian and halal diets", "fixed", None, "data + assumption",
     "Roy Morgan 2022 and 2018; 2021 Census religion", False),
    ("People", "Which cuisines each person likes", "engine", "cuisine_liking", "data",
     "Roy Morgan survey of cuisines Australians like (2017-18); some cuisines assumed", False),
    ("Behaviour", "Weight on quality", "engine", "choice.quality", "assumption", "", False),
    ("Behaviour", "Weight on price", "engine", "choice.price", "assumption", "", False),
    ("Behaviour", "Pull of a person's regular place", "engine", "choice.habit", "assumption", "", False),
    ("Behaviour", "Pull of somewhere new", "engine", "choice.novelty", "assumption", "", False),
    ("Behaviour", "Penalty when halal or vegetarian food is missing", "engine", "choice.halal_missing", "assumption",
     "Vegetarian: choice.vegetarian_missing", False),
    ("Behaviour", "Chance per day of noticing the shopfront", "engine", "awareness.signage_daily", "assumption", "", False),
    ("Behaviour", "Share of flyer readers who remember the business", "engine", "awareness.flyer_recall",
     "assumption", "", False),
    ("Behaviour", "Cost of 1,000 social media impressions", "engine", "awareness.social_cost_per_1000",
     "assumption", "", False),
    ("Behaviour", "Share of happy customers' contacts they tell", "engine", "word_of_mouth.talk_share",
     "assumption", "", False),
    ("Behaviour", "Concept appeal from first impressions", "engine", "concept_appeal", "language model",
     "Forced choice against a plain stand-in; the model is persuaded by descriptions more than people are", True),
]


def _get(d, path):
    for k in path.split("."):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _fmt(value):
    if isinstance(value, dict) and all(str(k).startswith("spend_") for k in value):
        return ", ".join(f"{k.replace('spend_', '').replace('_weekly', '').replace('_', ' ')} spending {v:.0%}"
                         for k, v in value.items())
    if isinstance(value, dict):
        if all(isinstance(v, (int, float)) for v in value.values()) and len(value) <= 4:
            return ", ".join(f"{k} {v:g}" for k, v in value.items())
        return f"{len(value)} values (see config)"
    if isinstance(value, float):
        return f"{value:g}"
    return str(value)


def collect(world, ecfg, impressions=None) -> list:
    """Rows for the assumptions panel."""
    b = world.business
    business = {"quality": b.quality, "average_spend_per_person": f"${b.average_spend_per_person:,.2f}",
                "fixed_costs_weekly": (f"${b.weekly_fixed_costs():,.0f}" if b.fixed_costs_weekly else "not given")}
    rows = []
    for group, label, where, path, basis, source, matters in REGISTRY:
        if path:
            path = path.format(category=b.category, location=b.location)
        if where == "business":
            value = business[path]
        elif where == "world":
            value = _get(world.cfg, path)
        elif where == "engine":
            value = _get(ecfg, path)
            if path == "concept_appeal":
                value = (f"{impressions['concept_appeal']:+.2f} from {impressions['agents']} agents "
                         f"(range {impressions['concept_appeal_low']:+.2f} to {impressions['concept_appeal_high']:+.2f})"
                         if impressions else "not used (no first impressions yet)")
        else:
            value = ""
        if path == "competitors.nearby.{location}.{category}".format(location=b.location, category=b.category):
            value = f"{len(world.competitors)}"
            if b.competitors_nearby is not None:
                basis, source = "your input", "The number you entered for your area"
            elif world.area is not None:
                per = world.category["adults_per_outlet"]
                basis = "estimate"
                source = (f"Estimated from the population: about one {b.category} per {per:,} adults, the NSW "
                          "average. Count the real ones on a map and enter the number to replace it")
            else:
                source = f"Typical for {b.location.replace('_', ' ')}; enter your own number to replace it. {source}"
        if path == f"categories.{b.category}.adults_per_outlet" and (b.catchment_adults or world.area is not None):
            value = "not used"
            source = ("You entered the number of adults within reach instead" if b.catchment_adults
                      else "The population comes from the Census for your suburbs instead")
        rows.append({"group": group, "assumption": label, "value": _fmt(value) if value != "" else "",
                     "basis": basis, "source": source, "matters_most": matters})
        if path == f"categories.{b.category}.adults_per_outlet":
            # the catchment itself, right after what it is usually worked out from
            if b.catchment_adults:
                c_basis, c_source = "your input", "The number you entered for your area"
            elif world.area is not None:
                c_basis = "census"
                c_source = f"2021 Census: people aged 15 and over in {', '.join(world.area.names)}"
            else:
                per = world.category["adults_per_outlet"]
                c_basis = "assumption"
                c_source = (f"Typical area, not a count of a real place: {len(world.competitors) + 1} outlets "
                            f"(yours and {len(world.competitors)} competitors) x {per:,} NSW adults per outlet. "
                            "Enter your own number to replace it")
            rows.append({"group": "Market", "assumption": "Adults within reach (the catchment)",
                         "value": f"{world.catchment_adults():,}", "basis": c_basis, "source": c_source,
                         "matters_most": True})
            if world.area is not None:
                a = world.area
                left_out = f" The household table was left out ({', '.join(a.skipped)})." if a.skipped else ""
                rows.append({"group": "Population", "assumption": "Residents matched to your suburbs",
                             "value": f"{a.quality} ({a.effective_residents:,} effective residents)",
                             "basis": "census",
                             "source": ("The 2,000 residents are reweighted to match the 2021 Census age, sex, "
                                        "income, work, household and country-of-birth counts of "
                                        f"{', '.join(a.names)}. Worst table is {max(a.gaps.values()):.0%} off."
                                        + left_out + (" Few residents resemble this area, so results are rough."
                                                      if a.quality == "rough" else "")),
                             "matters_most": a.quality != "good"})
    return rows
