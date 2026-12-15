// Shapes of the JSON documents the API returns as free-form objects
// (the report, the world preview, the form options and a business spec).
// They mirror src/engine/report.py, src/api/main.py and src/world/business.py.

export type Range = { median: number; low: number; high: number };

export type Hours = string | Record<string, string>;

export interface BusinessSpec {
  name: string;
  category: string;
  cuisine: string;
  location: string;
  average_spend_per_person: number;
  opening_hours: Hours;
  features?: string[];
  channels?: string[];
  menu?: Record<string, number>;
  description?: string;
  quality?: string;
  marketing?: {
    launch_weeks?: number;
    flyers?: number;
    social_media_weekly?: number;
    opening_discount_pct?: number;
    signage?: boolean;
  };
  fixed_costs_weekly?: Record<string, number>;
  cost_of_goods_pct?: number | null;
  /** Adults (15+) living within reach, if the owner knows; otherwise a typical area is used. */
  catchment_adults?: number | null;
  /** Other places of the same kind nearby, if the owner knows. */
  competitors_nearby?: number | null;
  /** ABS suburb codes (SAL...) the customers come from. */
  suburbs?: string[] | null;
}

export interface WorldArea {
  suburbs: { code: string; name: string }[];
  adults: number;
  effective_residents: number;
  quality: "good" | "fair" | "rough";
  skipped: string[];
}

export interface TypicalArea {
  competitors: number;
  adults_per_outlet: number;
  adults: number;
}

export interface Options {
  categories: Record<string, { reference_spend_per_person: number }>;
  locations: string[];
  cuisines: string[];
  features: string[];
  channels: string[];
  quality: string[];
  price_levels: Record<string, [number, number]>;
  limits: { max_runs: number; max_weeks: number };
  typical_area: Record<string, Record<string, TypicalArea>>;
  examples: Record<string, BusinessSpec>;
}

export interface Competitor {
  name: string;
  price_index: number;
  quality: number;
  delivery: boolean;
  features: string;
  hours: string;
}

export interface WorldPreview {
  competitors: Competitor[];
  calendar: { start: string; end: string; weeks: number; public_holidays: { date: string; name: string }[] };
  market: Record<string, string | number>;
  catchment_adults: number;
  catchment_from_owner: boolean;
  area: WorldArea | null;
  competitors_estimated: boolean;
  competitors_from_owner: boolean;
  adults_per_outlet: number;
  people_per_agent: number;
  price_level: string;
  fair_share_weekly_sales: number;
  break_even_weekly_sales: number | null;
}

export interface WeekRow {
  week: number;
  visits_median: number;
  visits_low: number;
  visits_high: number;
  new_customers_median: number;
  sales_median: number;
  sales_low: number;
  sales_high: number;
  aware_share_median: number;
  fair_share_sales: number;
}

export interface SegmentRow {
  segment: string;
  group: string;
  population_share: number;
  customer_share: number;
  index: number;
}

export interface ReasonRow {
  reason: string;
  share: number;
  meaning: string;
}

export interface Scenario {
  summary: {
    runs: number;
    "weekly sales, last 4 weeks": Range;
    "total sales, all weeks": Range;
    "people who bought at least once": Range;
    "repeat rate (customers who came back)": Range;
    "satisfied customers": Range;
    "aware of the business by the end": Range;
    "fair-share weekly sales (baseline)": number;
    "break-even weekly sales": number | null;
    "runs at or above break-even in the last 4 weeks": number | null;
  };
  weekly: WeekRow[];
  segments: SegmentRow[];
  reasons: ReasonRow[];
  awareness_sources: Record<string, number>;
}

export interface PriceRow {
  price_change_pct: number;
  average_spend: number;
  weekly_sales: Range;
  weekly_visits: number;
  weekly_after_food_costs: number;
  covers_fixed_costs_share: number | null;
}

export interface Assumption {
  group: string;
  assumption: string;
  value: string;
  basis: string;
  source: string;
  matters_most: boolean;
}

export interface Quote {
  agent_id: number;
  name: string;
  quote: string;
}

export interface FirstImpressions {
  agents: number;
  chose_real_business_pct: number;
  chose_stand_in_pct: number;
  chose_none_pct: number;
  concept_appeal: number;
  concept_appeal_low: number;
  concept_appeal_high: number;
  changed_answer_pct: number;
  note: string;
}

export interface Report {
  business: Record<string, unknown> & { name: string; category: string; cuisine: string; location: string; hours: Record<string, string> };
  market: Record<string, string | number>;
  fair_share_weekly_sales: number;
  break_even_weekly_sales: number | null;
  first_impressions: FirstImpressions | null;
  scenarios: Record<string, Scenario>;
  price_response: Record<string, PriceRow[]>;
  assumptions: Assumption[];
  quotes: Record<string, Quote[]> | null;
  runs: number;
  summary_text: string;
}
