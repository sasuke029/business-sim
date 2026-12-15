"""One simulation run: the daily loop over the 12-week calendar.

For every local agent, every day:

1. Awareness  unaware agents may learn the business exists (signage, flyers,
              social media, delivery apps, word of mouth).
2. Need       a Poisson number of occasions to buy from the category, from the
              agent's own weekly spending, the day's demand and an hour of day.
3. Choice     the agent picks among the options open at that hour (multinomial
              logit). The new business is only an option if they know of it.
4. Experience a visit reveals the business's quality; satisfaction compares it
              with what the price led them to expect.
5. Aftermath  a first visit makes the agent tell others; satisfied repeat
              customers make it their regular place.

Every occasion is logged with what the agent did and why. All behaviour
numbers come from config/engine.yaml.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
import yaml

from src.world.hours import hourly_demand, open_fraction
from src.world.business import QUALITY
from src.world.world import World, category_spend

COMPONENTS = ["price", "quality", "halal", "vegetarian", "family_deals", "cuisine", "liking", "habit", "novelty",
              "concept"]
REASON_TEXT = {
    "price": "another place was better value for them",
    "quality": "expected better food elsewhere",
    "halal": "needs halal food",
    "vegetarian": "needs vegetarian food",
    "family_deals": "wanted family deals",
    "cuisine": "preferred a cuisine closer to their background",
    "liking": "does not like that cuisine",
    "habit": "stuck with their regular place",
    "novelty": "prefers places they already know",
    "concept": "the idea of the business did not appeal to them",
    "chance": "just felt like something else",
}
CHILDREN_AT_HOME = {"couple_with_children", "one_parent"}


def load_engine_config(path="config/engine.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@dataclass
class RunResult:
    seed: int
    daily: pd.DataFrame        # one row per day
    agents: pd.DataFrame       # one row per local agent: awareness, visits, satisfaction
    decisions: pd.DataFrame    # one row per occasion: what the agent did and why
    people_per_agent: float


class Simulation:
    def __init__(self, world: World, ecfg: dict, seed: int = 0):
        self.world, self.e, self.seed = world, ecfg, seed
        self.rng = np.random.default_rng(seed)
        a, b, comps = world.agents, world.business, world.competitors
        self.n, self.m = len(a), len(comps)
        self.ids = a["agent_id"].to_numpy()
        self.people = world.people_per_agent()
        # how many people each agent stands for, relative to the average (all 1 unless the
        # residents were reweighted to real suburbs); equal weights keep the original code paths
        self.w = a["weight"].to_numpy(float) / a["weight"].mean()
        self.uniform = bool(np.allclose(self.w, 1.0))
        self.w_spread = float((self.w ** 2).sum() / self.w.sum())     # average weight of someone picked by weight
        ref = world.category["reference_spend_per_person"]
        self.rate = (category_spend(a, b.category, world.cfg) * a["weight"]).to_numpy() / ref / 7
        self.hourly = hourly_demand(b.category, world.cfg)

        # options 0..m-1 are competitors, option m is the new business
        self.price = np.array([c.price_index for c in comps] + [b.price_index(world.cfg)])
        self.quality = np.array([c.quality for c in comps] + [b.quality_score()])
        feats = [set(c.features) for c in comps] + [set(b.features)]
        self.halal = np.array(["halal" in f for f in feats])
        self.veg = np.array([bool({"vegetarian_options", "vegan_options"} & f) for f in feats])
        self.family = np.array(["family_deals" in f for f in feats])
        self.delivery = np.array([c.has_delivery() for c in comps] + [b.has_delivery()])
        cuisines = [c.cuisine for c in comps] + [b.cuisine]
        # the quality people are used to; with no other places nearby, an ordinary "good" place
        self.market_q = float(np.mean(self.quality[:-1])) if self.m else QUALITY["good"]

        # agents
        self.ps = a["price_sensitivity"].to_numpy(float)
        self.novelty = a["novelty_seeking"].to_numpy(float)
        self.habit_loyalty = a["habit_loyalty"].to_numpy(float)
        self.reach = a["word_of_mouth_reach"].to_numpy(float)
        flag = lambda col: a[col].astype(str).str.lower().isin(["true", "1"]).to_numpy()
        self.needs_halal, self.needs_veg, self.app_user = flag("diet_halal"), flag("diet_vegetarian"), flag("uses_delivery_apps")
        self.parent = (a["living"].isin(["partnered", "lone_parent"]) & a["household_type"].isin(CHILDREN_AT_HOME)).to_numpy()
        affinity = ecfg["choice"].get("cuisine_affinity", ecfg.get("cuisine_affinity", {}))
        bg = a["cultural_background"].astype(str).to_numpy() if "cultural_background" in a else np.full(self.n, "")
        self.match = np.array([[g in affinity.get(cu, []) for cu in cuisines] for g in bg]).reshape(self.n, self.m + 1)
        # does each agent like each cuisine (drawn once per agent and cuisine, so two
        # places with the same cuisine are liked or disliked together); own background always liked
        liking = ecfg.get("cuisine_liking", {})
        kinds = sorted(set(cuisines))
        likes_kind = self.rng.random((self.n, len(kinds))) < np.array([liking.get(k, 1.0) for k in kinds])[None, :]
        self.likes = likes_kind[:, [kinds.index(cu) for cu in cuisines]] | self.match
        self.social_weight = a["age"].map(ecfg["awareness"]["social_age_weight"]).fillna(1.0).to_numpy(float).copy()
        self.social_weight /= self.social_weight.mean()

        # fixed utility parts, agents x options, one array per component
        w = ecfg["choice"]
        self.parts = {
            "price": -w["price"] * self.ps[:, None] * (self.price[None, :] - 1),
            "quality": np.broadcast_to(w["quality"] * (self.quality - self.market_q), (self.n, self.m + 1)).copy(),
            "halal": np.where(self.needs_halal[:, None] & ~self.halal[None, :], w["halal_missing"], 0.0),
            "vegetarian": np.where(self.needs_veg[:, None] & ~self.veg[None, :], w["vegetarian_missing"], 0.0),
            "family_deals": np.where(self.parent[:, None] & self.family[None, :], w["family_deals"], 0.0),
            "cuisine": np.where(self.match, w["cuisine_match"], 0.0),
            "liking": np.where(self.likes, 0.0, w.get("cuisine_dislike", 0.0)),
        }
        # each agent's regular place among the existing competitors
        # (-1: no regular place, when there are no competitors)
        fixed = sum(self.parts.values())[:, :-1]
        self.regular = (np.argmax(fixed + self.rng.gumbel(size=fixed.shape), axis=1) if self.m
                        else np.full(self.n, -1))

        # state of each agent towards the new business
        self.aware = np.zeros(self.n, bool)
        self.aware_day = np.full(self.n, -1)
        self.aware_source = np.full(self.n, "", dtype=object)
        self.expected_q = np.full(self.n, self.market_q)   # quality they expect before trying it
        self.visits = np.zeros(self.n, int)
        self.sat_sum = np.zeros(self.n)
        self.first_visit_day = np.full(self.n, -1)

    # ------------------------------------------------------------------ awareness
    def _awareness_chances(self, launch: bool) -> list:
        b, aw = self.world.business, self.e["awareness"]
        chances = []
        if b.marketing.signage:
            chances.append(("signage", np.full(self.n, aw["signage_daily"])))
        launch_days = max(b.marketing.launch_weeks, 1) * 7
        if launch and b.marketing.flyers:
            households = self.world.catchment_adults() / aw["adults_per_household"]
            total = min(1.0, b.marketing.flyers / households) * aw["flyer_recall"]
            chances.append(("flyer", np.full(self.n, 1 - (1 - total) ** (1 / launch_days))))
        if launch and b.marketing.social_media_weekly:
            people = b.marketing.social_media_weekly / aw["social_cost_per_1000"] * 1000 / aw["social_frequency"]
            weekly = np.clip(min(1.0, people / self.world.catchment_adults()) * aw["social_recall"]
                             * self.social_weight, 0, 1)
            chances.append(("social_media", 1 - (1 - weekly) ** (1 / 7)))
        if "delivery_apps" in b.channels:
            chances.append(("delivery_app", np.where(self.app_user, aw["delivery_app_daily"], 0.0)))
        return chances

    def _update_awareness(self, day: int, launch: bool):
        for source, p in self._awareness_chances(launch):
            new = ~self.aware & (self.rng.random(self.n) < p)
            self.aware[new], self.aware_day[new], self.aware_source[new] = True, day, source

    # ------------------------------------------------------------------ choice
    def _business_parts(self, i: int, price_paid: float) -> dict:
        w = self.e["choice"]
        tried = self.visits[i] > 0
        q = self.sat_q[i] if tried else self.expected_q[i]
        return {
            "price": -w["price"] * self.ps[i] * (price_paid - 1),
            "quality": w["quality"] * (q - self.market_q),
            "halal": self.parts["halal"][i, -1], "vegetarian": self.parts["vegetarian"][i, -1],
            "family_deals": self.parts["family_deals"][i, -1], "cuisine": self.parts["cuisine"][i, -1],
            "liking": self.parts["liking"][i, -1],
            "habit": w["habit"] * self.habit_loyalty[i] if self.regular[i] == self.m else 0.0,
            "novelty": 0.0 if tried else w["novelty"] * (self.novelty[i] - 0.5),
            # from first impressions (src/engine/impressions.py); 0 when none were collected
            "concept": self.e.get("concept_appeal", 0.0),
        }

    def _competitor_parts(self, i: int, j: int) -> dict:
        out = {k: self.parts[k][i, j] for k in self.parts}
        out["habit"] = self.e["choice"]["habit"] * self.habit_loyalty[i] if self.regular[i] == j else 0.0
        out["novelty"] = 0.0
        out["concept"] = 0.0
        return out

    def _reason(self, chosen: dict, mine: dict) -> str:
        gaps = {k: chosen[k] - mine[k] for k in COMPONENTS}
        k = max(gaps, key=gaps.get)
        return k if gaps[k] > 1e-9 else "chance"

    # ------------------------------------------------------------------ experience
    def _visit(self, i: int, day: int, price_paid: float):
        ex = self.e["experience"]
        q = self.quality[-1] + self.rng.normal(0, ex["quality_noise"])
        satisfaction = q - (self.market_q + ex["price_expectation"] * (price_paid - 1))
        first = self.visits[i] == 0
        self.sat_q[i] = q if first else (self.sat_q[i] * self.visits[i] + q) / (self.visits[i] + 1)
        self.visits[i] += 1
        self.sat_sum[i] += satisfaction
        if first:
            self.first_visit_day[i] = day
            self._word_of_mouth(i, q, satisfaction > ex["satisfied_above"])
        if (self.visits[i] >= ex["regular_after_visits"]
                and self.sat_sum[i] / self.visits[i] > ex["satisfied_above"]):
            self.regular[i] = self.m
        return satisfaction

    def _word_of_mouth(self, i: int, q: float, happy: bool):
        wm = self.e["word_of_mouth"]
        # This agent stands for `people` real customers, each telling about
        # reach x talk_share real people. In agents that is the same number again:
        # (people x told) / people.
        if self.uniform:
            n = self.rng.poisson(self.reach[i] * wm["talk_share"] * (1 if happy else wm["unhappy_factor"]))
            if n == 0:
                return
            others = self.rng.choice(np.delete(np.arange(self.n), i), size=min(n, self.n - 1), replace=False)
        else:
            # weighted residents: this one stands for w[i] people, and listeners are picked in
            # proportion to the people they stand for (so each listener is w_spread people on average)
            told = self.reach[i] * wm["talk_share"] * (1 if happy else wm["unhappy_factor"]) * self.w[i] / self.w_spread
            n = self.rng.poisson(told)
            if n == 0:
                return
            pool = np.delete(np.arange(self.n), i)
            p = self.w[pool] / self.w[pool].sum()
            others = self.rng.choice(pool, size=min(n, int((p > 0).sum())), replace=False, p=p)
        for r in others:
            if self.visits[r]:
                continue
            self.expected_q[r] += wm["prior_weight"] * (q - self.expected_q[r])
            if not self.aware[r]:
                self.aware[r], self.aware_day[r], self.aware_source[r] = True, self.today, "word_of_mouth"

    # ------------------------------------------------------------------ the loop
    def run(self) -> RunResult:
        w, b, cal = self.world, self.world.business, self.world.calendar
        self.sat_q = np.zeros(self.n)
        biz_hours = {d: open_fraction(b.opening_hours[d]) for d in b.opening_hours}
        # competitors x 24 hours (an empty 0 x 24 array when there are none)
        comp_hours = {d: np.array([open_fraction(c.opening_hours[d]) for c in w.competitors]).reshape(self.m, 24)
                      for d in b.opening_hours}
        delivery_share = self.e["delivery_share_for_app_users"]
        daily, log = [], []
        for t, day in enumerate(cal.itertuples(index=False)):
            self.today = t
            launch = day.week <= b.marketing.launch_weeks
            price_paid = self.price[-1] * (1 - (b.marketing.opening_discount_pct / 100 if launch else 0))
            self._update_awareness(t, launch)
            occasions = self.rng.poisson(self.rate * getattr(day, f"demand_{b.category}"))
            visits = new = lost = 0
            for i in np.flatnonzero(occasions):
                for _ in range(occasions[i]):
                    hour = self.rng.choice(24, p=self.hourly)
                    by_delivery = self.app_user[i] and self.rng.random() < delivery_share
                    channel = "delivery" if by_delivery else "in_person"
                    comp_open = self.rng.random(self.m) < comp_hours[day.day][:, hour]
                    if by_delivery:
                        comp_open &= self.delivery[:-1]
                    biz_open = self.rng.random() < biz_hours[day.day][hour] and (self.delivery[-1] or not by_delivery)
                    can_choose_biz = biz_open and self.aware[i]
                    if not comp_open.any() and not can_choose_biz:
                        lost += 1
                        log.append((t, self.ids[i], "no_option_open", "", channel, -1))
                        continue
                    options = list(np.flatnonzero(comp_open)) + ([self.m] if can_choose_biz else [])
                    parts = {j: (self._business_parts(i, price_paid) if j == self.m else self._competitor_parts(i, j))
                             for j in options}
                    u = np.array([sum(parts[j].values()) for j in options])
                    p = np.exp(u - u.max())
                    j = options[self.rng.choice(len(options), p=p / p.sum())]
                    if j == self.m:
                        new += self.w[i] if self.visits[i] == 0 else 0
                        s = self._visit(i, t, price_paid)
                        visits += 1
                        log.append((t, self.ids[i], "visited", "satisfied" if s > self.e["experience"]["satisfied_above"]
                                    else "unsatisfied", channel, int(j)))
                    elif not self.aware[i]:
                        log.append((t, self.ids[i], "went_elsewhere", "not_aware", channel, int(j)))
                    elif not biz_open:
                        log.append((t, self.ids[i], "went_elsewhere",
                                    "no_delivery" if by_delivery and not self.delivery[-1] else "closed_then", channel, int(j)))
                    else:
                        log.append((t, self.ids[i], "went_elsewhere", self._reason(parts[j], parts[self.m]), channel, int(j)))
            daily.append({"date": day.date, "week": day.week, "day": day.day, "public_holiday": day.public_holiday,
                          "occasions": int(occasions.sum()), "lost": lost,
                          "visits": visits * self.people, "new_customers": new * self.people,
                          "sales": visits * self.people * b.average_spend_per_person * (price_paid / self.price[-1]),
                          "aware_share": float(self.aware.mean() if self.uniform else np.average(self.aware, weights=self.w))})
        agents = pd.DataFrame({"agent_id": self.ids, "aware_day": self.aware_day, "aware_source": self.aware_source,
                               "visits": self.visits, "first_visit_day": self.first_visit_day,
                               "mean_satisfaction": np.divide(self.sat_sum, self.visits, out=np.full(self.n, np.nan),
                                                              where=self.visits > 0),
                               "regular_is_business": self.regular == self.m})
        decisions = pd.DataFrame(log, columns=["day", "agent_id", "outcome", "reason", "channel", "chosen"])
        return RunResult(self.seed, pd.DataFrame(daily), agents, decisions, self.people)


def simulate(world: World, ecfg: dict, seed: int = 0) -> RunResult:
    return Simulation(world, ecfg, seed).run()
