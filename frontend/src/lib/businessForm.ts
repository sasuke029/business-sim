import type { Suburb } from "../api/client";
import type { BusinessSpec, Options } from "../api/types";
import { DAYS, fromWeek, toWeek, type Week } from "./hours";

export interface Row {
  name: string;
  amount: string;
}

export interface FormState {
  name: string;
  category: string;
  cuisine: string;
  location: string;
  spend: string;
  quality: string;
  description: string;
  sameHours: boolean;
  week: Week;
  features: string[];
  channels: string[];
  menu: Row[];
  launchWeeks: string;
  flyers: string;
  social: string;
  discount: string;
  signage: boolean;
  costs: Row[];
  foodCostPct: string;
  adults: string;
  competitors: string;
  /** Real suburbs the customers come from (names and populations filled in from the API). */
  suburbs: Suburb[];
}

export const BLANK: BusinessSpec = {
  name: "",
  category: "takeaway",
  cuisine: "pizza",
  location: "greater_sydney",
  average_spend_per_person: 18,
  opening_hours: "11:00-21:00",
  features: [],
  channels: ["walk_in"],
  quality: "good",
  marketing: { launch_weeks: 4, flyers: 0, social_media_weekly: 0, opening_discount_pct: 0, signage: true },
};

const str = (v: number | undefined | null) => (v === undefined || v === null ? "" : String(v));

export function fromSpec(spec: BusinessSpec): FormState {
  const week = toWeek(spec.opening_hours);
  const first = JSON.stringify(week.mon);
  const m = spec.marketing ?? {};
  const costs = Object.entries(spec.fixed_costs_weekly ?? {}).map(([name, v]) => ({ name, amount: str(v) }));
  return {
    name: spec.name ?? "",
    category: spec.category,
    cuisine: spec.cuisine,
    location: spec.location,
    spend: str(spec.average_spend_per_person),
    quality: spec.quality ?? "good",
    description: (spec.description ?? "").trim(),
    sameHours: DAYS.every((d) => JSON.stringify(week[d]) === first),
    week,
    features: spec.features ?? [],
    channels: spec.channels ?? ["walk_in"],
    menu: Object.entries(spec.menu ?? {}).map(([name, v]) => ({ name, amount: str(v) })),
    launchWeeks: str(m.launch_weeks ?? 4),
    flyers: str(m.flyers ?? 0),
    social: str(m.social_media_weekly ?? 0),
    discount: str(m.opening_discount_pct ?? 0),
    signage: m.signage ?? true,
    costs: costs.length ? costs : [{ name: "rent", amount: "" }, { name: "wages", amount: "" }, { name: "other", amount: "" }],
    foodCostPct: spec.cost_of_goods_pct === undefined || spec.cost_of_goods_pct === null ? "" : str(Math.round(spec.cost_of_goods_pct * 100)),
    adults: str(spec.catchment_adults),
    competitors: str(spec.competitors_nearby),
    suburbs: (spec.suburbs ?? []).map((code) => ({ code, name: "", adults: 0, people: 0, region: "" })),
  };
}

const num = (s: string): number | undefined => {
  if (s.trim() === "") return undefined;
  const n = Number(s);
  return Number.isFinite(n) ? n : NaN;
};

/** The form as the API's business shape. Empty optional fields are left out. */
export function toSpec(f: FormState): BusinessSpec {
  const week = f.sameHours ? (Object.fromEntries(DAYS.map((d) => [d, f.week.mon])) as Week) : f.week;
  const menu = Object.fromEntries(
    f.menu.filter((r) => r.name.trim() && r.amount.trim()).map((r) => [r.name.trim(), num(r.amount) as number]),
  );
  const costs = Object.fromEntries(
    f.costs.filter((r) => r.name.trim() && r.amount.trim()).map((r) => [r.name.trim(), num(r.amount) as number]),
  );
  const spec: BusinessSpec = {
    name: f.name.trim(),
    category: f.category,
    cuisine: f.cuisine,
    location: f.location,
    average_spend_per_person: num(f.spend) as number,
    opening_hours: fromWeek(week),
    features: f.features,
    channels: f.channels,
    quality: f.quality,
    marketing: {
      launch_weeks: num(f.launchWeeks) ?? 0,
      flyers: num(f.flyers) ?? 0,
      social_media_weekly: num(f.social) ?? 0,
      opening_discount_pct: num(f.discount) ?? 0,
      signage: f.signage,
    },
  };
  if (f.description.trim()) spec.description = f.description.trim();
  if (Object.keys(menu).length) spec.menu = menu;
  // All-zero costs would put break-even at $0, which says nothing.
  if (Object.values(costs).some((v) => v > 0)) spec.fixed_costs_weekly = costs;
  const food = num(f.foodCostPct);
  if (food !== undefined) spec.cost_of_goods_pct = food / 100;
  const adults = num(f.adults.replace(/,/g, ""));
  if (adults !== undefined) spec.catchment_adults = adults;
  const rivals = num(f.competitors);
  if (rivals !== undefined) spec.competitors_nearby = rivals;
  if (f.suburbs.length) spec.suburbs = f.suburbs.map((s) => s.code);
  return spec;
}

/** Problems the browser can catch before asking the server; the server checks everything again. */
export function checkForm(f: FormState): Record<string, string> {
  const out: Record<string, string> = {};
  if (!f.name.trim()) out.name = "Give the business a name.";
  const spend = num(f.spend);
  if (spend === undefined || Number.isNaN(spend)) out.spend = "Enter what one customer spends on a typical visit, in dollars.";
  else if (spend < 1 || spend > 500) out.spend = "Average spend should be between $1 and $500.";
  if (!f.channels.length) out.channels = "Choose at least one way people can buy.";
  const week = f.sameHours ? [f.week.mon] : DAYS.map((d) => f.week[d]);
  if (week.every((h) => h.closed)) out.hours = "Open on at least one day.";
  if (f.menu.some((r) => r.name.trim() && !(Number(r.amount) > 0))) out.menu = "Give every menu item a price above $0.";
  if (f.costs.some((r) => r.amount.trim() && !(Number(r.amount) >= 0))) out.costs = "Weekly costs should be dollar amounts.";
  const food = num(f.foodCostPct);
  if (food !== undefined && !(food >= 0 && food < 100)) out.foodCostPct = "Food cost should be a percentage between 0 and 99.";
  const adults = num(f.adults.replace(/,/g, ""));
  if (adults !== undefined && !(Number.isInteger(adults) && adults >= 100 && adults <= 1_000_000))
    out.adults = "Enter a whole number of adults from 100 to 1,000,000, or leave it empty.";
  const rivals = num(f.competitors);
  if (rivals !== undefined && !(Number.isInteger(rivals) && rivals >= 0 && rivals <= 60))
    out.competitors = "Enter a whole number from 0 to 60, or leave it empty.";
  const disc = num(f.discount);
  if (disc !== undefined && !(disc >= 0 && disc < 90)) out.discount = "The opening discount should be below 90%.";
  return out;
}

/** Which form field a server problem is about, so it can be shown next to that field. */
export function fieldOf(problem: string): string | undefined {
  const map: [RegExp, string][] = [
    [/^'?name/, "name"],
    [/average_spend/, "spend"],
    [/opening.hours|opening_hours/, "hours"],
    [/^channel/, "channels"],
    [/^feature/, "features"],
    [/^menu/, "menu"],
    [/fixed_costs/, "costs"],
    [/cost_of_goods/, "foodCostPct"],
    [/opening_discount/, "discount"],
    [/^cuisine/, "cuisine"],
    [/^category/, "category"],
    [/catchment_adults/, "adults"],
    [/competitors_nearby/, "competitors"],
  ];
  return map.find(([re]) => re.test(problem))?.[1];
}

export function priceLevel(options: Options | undefined, category: string, spend: number): { level: string; index: number; reference: number } | null {
  if (!options || !(spend > 0)) return null;
  const reference = options.categories[category]?.reference_spend_per_person;
  if (!reference) return null;
  const index = spend / reference;
  const level = Object.entries(options.price_levels).find(([, [lo, hi]]) => lo <= index && index < hi)?.[0] ?? "";
  return { level, index, reference };
}

export interface AreaPicture {
  adults: number;
  competitors: number;
  adultsFromOwner: boolean;
  competitorsFromOwner: boolean;
  /** Census population of the chosen suburbs (0 when none are chosen). */
  censusAdults: number;
  /** Competitors worked out from the population (suburbs chosen, no count given). */
  competitorsEstimated: boolean;
  perOutlet: number;
  typical: { competitors: number; adults_per_outlet: number; adults: number };
  /** Set when the two numbers together are far from what is usual in NSW. */
  unusual: "crowded" | "sparse" | null;
}

/** The area the simulation will use, worked out the same way as the API. */
export function areaPicture(
  options: Options | undefined,
  f: Pick<FormState, "location" | "category" | "adults" | "competitors"> & { suburbs?: Suburb[] },
): AreaPicture | null {
  const typical = options?.typical_area?.[f.location]?.[f.category];
  if (!typical) return null;
  const rivalsIn = num(f.competitors);
  const adultsIn = num(f.adults.replace(/,/g, ""));
  const censusAdults = (f.suburbs ?? []).reduce((s, x) => s + (x.adults || 0), 0);
  const ownAdults = adultsIn !== undefined && adultsIn >= 100 ? Math.round(adultsIn) : undefined;
  const ownRivals = rivalsIn !== undefined && Number.isInteger(rivalsIn) && rivalsIn >= 0 ? rivalsIn : undefined;
  // same order as the API: your numbers, then the Census for your suburbs, then a typical area
  const competitorsEstimated = ownRivals === undefined && censusAdults > 0;
  const estimate = Math.max(0, Math.min(60, Math.round((ownAdults ?? censusAdults) / typical.adults_per_outlet) - 1));
  const competitors = ownRivals ?? (competitorsEstimated ? estimate : typical.competitors);
  const adults = ownAdults ?? (censusAdults > 0 ? censusAdults : (competitors + 1) * typical.adults_per_outlet);
  const perOutlet = adults / (competitors + 1);
  const ratio = perOutlet / typical.adults_per_outlet;
  return {
    adults,
    competitors,
    adultsFromOwner: adultsIn !== undefined,
    competitorsFromOwner: rivalsIn !== undefined,
    censusAdults,
    competitorsEstimated,
    perOutlet,
    typical,
    // A town with a few times the average per shop is plausible; far beyond that, the numbers are probably off.
    unusual: ratio > 6 ? "sparse" : ratio < 1 / 6 ? "crowded" : null,
  };
}
