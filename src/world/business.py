"""The business a user defines, checked before anything is simulated.

A business is written as YAML (see config/businesses/) or a dict, for example:

    name: Slice of Heaven
    category: takeaway
    cuisine: pizza
    location: greater_sydney
    average_spend_per_person: 18
    opening_hours: "16:00-22:00"
    features: [halal, family_deals, vegetarian_options]
    channels: [walk_in, phone, delivery_apps]

Fields that drive numbers in the simulation use fixed word lists (features,
channels, cuisine), so rules can read them. The free-text `description` is for
the language model's first impression of the business (Phase 4).
"""
import re
from dataclasses import dataclass, field

import yaml

from src.population.schema import categories

from .hours import DAYS, coverage, format_range, parse_week

FEATURES = ["halal", "vegetarian_options", "vegan_options", "gluten_free_options", "family_deals", "kids_menu",
            "loyalty_program", "dine_in_seating", "outdoor_seating", "healthy", "premium_ingredients"]
CHANNELS = ["walk_in", "phone", "online_order", "delivery_apps", "own_delivery"]
CUISINES = ["cafe", "pizza", "burgers", "chicken", "fish_and_chips", "chinese", "thai", "indian", "vietnamese",
            "middle_eastern", "japanese", "korean", "mexican", "bakery", "italian", "greek", "modern_australian",
            "pub", "nepalese", "other"]
# How good the user expects the food and service to be, on the same 0-1 scale
# as competitors. It is the user's own claim, so results should be read with it.
QUALITY = {"basic": 0.50, "good": 0.65, "excellent": 0.80}


class BusinessError(ValueError):
    """Raised with every problem found, one per line, so a form can show them all."""


@dataclass
class Marketing:
    launch_weeks: int = 4                 # weeks of launch marketing
    flyers: int = 0                       # letterbox flyers delivered in total
    social_media_weekly: float = 0.0      # $ per week during launch
    opening_discount_pct: float = 0.0     # e.g. 20 for 20% off in launch weeks
    signage: bool = True                  # visible shopfront


@dataclass
class Business:
    name: str
    category: str
    cuisine: str
    location: str
    average_spend_per_person: float
    opening_hours: dict                   # {day: (open, close) or None}
    features: list = field(default_factory=list)
    channels: list = field(default_factory=lambda: ["walk_in"])
    menu: dict = field(default_factory=dict)          # optional sample items: {name: price}
    description: str = ""
    quality: str = "good"
    marketing: Marketing = field(default_factory=Marketing)
    fixed_costs_weekly: dict = field(default_factory=dict)   # e.g. {rent: 1500, wages: 4000}
    cost_of_goods_pct: float = None       # None = the world default
    # Your area, if you know it. None = a typical area for the location and category.
    catchment_adults: int = None          # adults (15+) living within reach
    competitors_nearby: int = None        # other places of the same kind within reach
    suburbs: list = None                  # ABS suburb codes (SAL...) the customers come from

    # ------------------------------------------------------------ derived values
    def price_index(self, cfg) -> float:
        return self.average_spend_per_person / cfg["categories"][self.category]["reference_spend_per_person"]

    def price_level(self, cfg) -> str:
        p = self.price_index(cfg)
        return next(name for name, (lo, hi) in cfg["price_levels"].items() if lo <= p < hi)

    def quality_score(self) -> float:
        return QUALITY[self.quality]

    def coverage(self, day: str, cfg) -> float:
        """Share of the category's demand on this day of the week that falls in opening hours."""
        return coverage(self.opening_hours[day], self.category, cfg)

    def has_delivery(self) -> bool:
        return bool({"delivery_apps", "own_delivery"} & set(self.channels))

    def weekly_fixed_costs(self) -> float:
        return float(sum(self.fixed_costs_weekly.values()))

    def break_even_weekly_sales(self, cfg) -> float:
        """Weekly sales needed to cover fixed costs after the cost of food."""
        cogs = cfg["default_cost_of_goods_pct"] if self.cost_of_goods_pct is None else self.cost_of_goods_pct
        return self.weekly_fixed_costs() / (1 - cogs) if self.fixed_costs_weekly else float("nan")

    # ------------------------------------------------------------ loading
    @classmethod
    def from_dict(cls, data: dict, cfg: dict) -> "Business":
        errors = []
        data = dict(data or {})
        known = {"name", "category", "cuisine", "location", "average_spend_per_person", "opening_hours",
                 "features", "channels", "menu", "description", "quality", "marketing", "fixed_costs_weekly",
                 "cost_of_goods_pct", "catchment_adults", "competitors_nearby", "suburbs"}
        for key in sorted(set(data) - known):
            errors.append(f"unknown field '{key}' (known fields: {', '.join(sorted(known))})")

        def need(key):
            if data.get(key) in (None, ""):
                errors.append(f"'{key}' is required")
            return data.get(key)

        def one_of(key, options, value):
            if value is not None and value not in options:
                errors.append(f"{key} '{value}' is not one of: {', '.join(options)}")

        def list_of(key, options):
            value = data.get(key) or []
            if not isinstance(value, list):
                errors.append(f"'{key}' should be a list")
                return []
            for v in value:
                one_of(key[:-1] if key.endswith("s") else key, options, v)
            return list(dict.fromkeys(value))

        name, category, cuisine, location = need("name"), need("category"), need("cuisine"), need("location")
        one_of("category", list(cfg["categories"]), category)
        one_of("cuisine", CUISINES, cuisine)
        one_of("location", categories("location"), location)
        spend = need("average_spend_per_person")
        if spend is not None:
            try:
                spend = float(spend)
                if not 1 <= spend <= 500:
                    errors.append("average_spend_per_person should be between $1 and $500")
            except (TypeError, ValueError):
                errors.append("average_spend_per_person should be a number of dollars")
        hours = None
        if need("opening_hours") is not None:
            try:
                hours = parse_week(data["opening_hours"])
            except ValueError as e:
                errors.append(str(e))
        features, channels = list_of("features", FEATURES), list_of("channels", CHANNELS)
        if not channels and "channels" in data:
            errors.append("channels: list at least one way to buy (for example walk_in)")
        quality = data.get("quality", "good")
        one_of("quality", list(QUALITY), quality)

        marketing = Marketing()
        m = data.get("marketing") or {}
        if not isinstance(m, dict):
            errors.append("'marketing' should be a mapping")
            m = {}
        for key, value in m.items():
            if not hasattr(marketing, key):
                errors.append(f"marketing: unknown field '{key}'")
                continue
            kind = type(getattr(marketing, key))
            try:
                value = kind(value) if kind is not bool else bool(value)
            except (TypeError, ValueError):
                errors.append(f"marketing.{key} should be a {kind.__name__}")
                continue
            if kind is not bool and value < 0:
                errors.append(f"marketing.{key} cannot be negative")
            setattr(marketing, key, value)
        if marketing.opening_discount_pct > 90:
            errors.append("marketing.opening_discount_pct should be a percentage below 90")

        costs = data.get("fixed_costs_weekly") or {}
        if not isinstance(costs, dict) or any(not isinstance(v, (int, float)) or v < 0 for v in costs.values()):
            errors.append("fixed_costs_weekly should map names to dollar amounts, e.g. {rent: 1500}")
            costs = {}
        cogs = data.get("cost_of_goods_pct")
        if cogs is not None and not (isinstance(cogs, (int, float)) and 0 <= cogs < 1):
            errors.append("cost_of_goods_pct should be a share between 0 and 1, e.g. 0.3")
        menu = data.get("menu") or {}
        if not isinstance(menu, dict) or any(not isinstance(v, (int, float)) or v <= 0 for v in menu.values()):
            errors.append("menu should map item names to prices, e.g. {large pizza: 22}")
            menu = {}

        def whole_number(key, low, high, words):
            value = data.get(key)
            if value is None or value == "":
                return None
            if isinstance(value, bool) or not isinstance(value, (int, float)) or value != int(value) or not low <= value <= high:
                errors.append(f"{key} should be a whole number from {low:,} to {high:,} ({words})")
                return None
            return int(value)

        catchment = whole_number("catchment_adults", 100, 1_000_000, "adults living within reach")
        rivals = whole_number("competitors_nearby", 0, 60, "other places of the same kind nearby")

        suburbs = data.get("suburbs") or None
        if suburbs is not None:
            if (not isinstance(suburbs, list) or not all(isinstance(c, str) and re.fullmatch(r"SAL1\d{4}", c) for c in suburbs)):
                errors.append("suburbs should be a list of NSW suburb codes like SAL11971")
                suburbs = None
            elif len(set(suburbs)) != len(suburbs):
                errors.append("suburbs lists the same suburb twice")
                suburbs = None
            elif len(suburbs) > 20:
                errors.append("suburbs: choose at most 20")
                suburbs = None

        if errors:
            raise BusinessError("The business has problems:\n- " + "\n- ".join(errors))
        return cls(name=str(name), category=category, cuisine=cuisine, location=location,
                   average_spend_per_person=spend, opening_hours=hours, features=features,
                   channels=channels or ["walk_in"], menu=menu, description=str(data.get("description", "")),
                   quality=quality, marketing=marketing, fixed_costs_weekly=costs, cost_of_goods_pct=cogs,
                   catchment_adults=catchment, competitors_nearby=rivals, suburbs=suburbs)

    @classmethod
    def load(cls, path, cfg: dict) -> "Business":
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(yaml.safe_load(f), cfg)

    def summary(self, cfg) -> dict:
        week = {d: format_range(w) for d, w in self.opening_hours.items()}
        return {"name": self.name, "category": self.category, "cuisine": self.cuisine, "location": self.location,
                "average spend per person": f"${self.average_spend_per_person:,.2f}",
                "price level": f"{self.price_level(cfg)} (index {self.price_index(cfg):.2f})",
                "quality (stated)": self.quality, "features": ", ".join(self.features) or "none",
                "channels": ", ".join(self.channels), "hours": week,
                "adults within reach": self.catchment_adults or ("from the Census for your suburbs" if self.suburbs
                                                                 else "typical for the area"),
                "suburbs": ", ".join(self.suburbs) if self.suburbs else "none chosen",
                "competitors nearby": self.competitors_nearby if self.competitors_nearby is not None else "typical for the area",
                "share of category demand in opening hours": {d: round(self.coverage(d, cfg), 2) for d in DAYS}}
