import type { SegmentRow } from "../api/types";
import { capitalise, words } from "../lib/format";

export const SEGMENT_TITLES: Record<string, string> = {
  age: "Age",
  income: "Household income",
  household: "Household",
  background: "Background",
  "delivery app user": "Uses delivery apps",
  "looks for halal": "Eats halal",
  vegetarian: "Vegetarian",
};

const GROUP_WORDS: Record<string, string> = {
  lowest: "Lowest fifth",
  second: "Second fifth",
  third: "Middle fifth",
  fourth: "Fourth fifth",
  highest: "Highest fifth",
  couple_with_children: "Couple with children",
  couple_no_children: "Couple, no children",
  lone_person: "Living alone",
  one_parent: "Single parent",
  other_family: "Other family",
  group: "Share house",
  anglo_celtic: "Anglo-Celtic",
  east_asian: "East Asian",
  southeast_asian: "Southeast Asian",
  south_asian: "South Asian",
  middle_eastern: "Middle Eastern",
  european: "European",
  aboriginal: "Aboriginal and Torres Strait Islander",
  pacific: "Pacific Islander",
  latin_american: "Latin American",
  other: "Other",
  True: "Yes",
  False: "No",
  true: "Yes",
  false: "No",
};

const ORDER: Record<string, string[]> = {
  income: ["lowest", "second", "third", "fourth", "highest"],
};

export function groupLabel(segment: string, group: string): string {
  if (segment === "age") return group.endsWith("+") ? `${group.slice(0, -1)} and over` : group.replace("-", " to ");
  return GROUP_WORDS[group] ?? capitalise(words(group));
}

/** Segments in reading order: ages youngest first, income lowest first, others largest first. */
export function orderedSegments(rows: SegmentRow[]): [string, SegmentRow[]][] {
  const by = new Map<string, SegmentRow[]>();
  rows.forEach((r) => by.set(r.segment, [...(by.get(r.segment) ?? []), r]));
  return [...by.entries()].map(([seg, list]) => {
    const sorted = [...list];
    if (seg === "age") sorted.sort((a, b) => parseInt(a.group) - parseInt(b.group));
    else if (ORDER[seg]) sorted.sort((a, b) => ORDER[seg].indexOf(a.group) - ORDER[seg].indexOf(b.group));
    else if (list.every((r) => ["True", "False", "true", "false"].includes(String(r.group))))
      sorted.sort((a) => (String(a.group).toLowerCase() === "true" ? -1 : 1));
    else sorted.sort((a, b) => b.population_share - a.population_share);
    return [seg, sorted];
  });
}

/** Quotes are stored under slightly different wording for two reasons. */
export const QUOTE_KEY: Record<string, string> = {
  closed_then: "it was closed at the time they wanted to eat",
  no_delivery: "they wanted delivery and it is not on the delivery apps",
};

export const STATUS = {
  bought: { label: "Bought", colour: "var(--color-bought)", sentence: "bought from it" },
  went_elsewhere: { label: "Knew of it, went elsewhere", colour: "var(--color-elsewhere)", sentence: "knew of it but went elsewhere" },
  never_heard: { label: "Wanted this food, never heard of it", colour: "var(--color-unheard)", sentence: "wanted this kind of food but never heard of it" },
  no_need: { label: "Didn't want this food", colour: "var(--color-noneed)", sentence: "didn't want this kind of food in these weeks" },
} as const;
export type Status = keyof typeof STATUS;
export const STATUS_ORDER: Status[] = ["bought", "went_elsewhere", "never_heard", "no_need"];
