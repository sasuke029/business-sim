const money0 = new Intl.NumberFormat("en-AU", { style: "currency", currency: "AUD", maximumFractionDigits: 0 });
const money2 = new Intl.NumberFormat("en-AU", { style: "currency", currency: "AUD", minimumFractionDigits: 2, maximumFractionDigits: 2 });
const int = new Intl.NumberFormat("en-AU", { maximumFractionDigits: 0 });

/** $10,733 (whole dollars) or $5.20 when cents matter. */
export function money(value: number | null | undefined, cents = false): string {
  if (value === null || value === undefined || Number.isNaN(value)) return "–";
  return (cents ? money2 : money0).format(value).replace("A$", "$");
}

/** Short money for chart axes: $9k, $12.5k. */
export function moneyShort(value: number): string {
  if (Math.abs(value) >= 1000) return `$${(value / 1000).toFixed(value % 1000 === 0 ? 0 : 1)}k`;
  return `$${Math.round(value)}`;
}

export function count(value: number | null | undefined): string {
  if (value === null || value === undefined) return "–";
  return int.format(value);
}

/** 0.348 -> "35%" */
export function pct(share: number | null | undefined, digits = 0): string {
  if (share === null || share === undefined) return "–";
  return `${(share * 100).toFixed(digits)}%`;
}

const WORDS: Record<string, string> = {
  greater_sydney: "Greater Sydney",
  rest_of_nsw: "regional NSW",
  fish_and_chips: "fish and chips",
  middle_eastern: "Middle Eastern",
  modern_australian: "modern Australian",
  walk_in: "walk-in",
  phone: "phone orders",
  online_order: "online ordering",
  delivery_apps: "delivery apps",
  own_delivery: "own delivery",
  vegetarian_options: "vegetarian options",
  vegan_options: "vegan options",
  gluten_free_options: "gluten-free options",
  family_deals: "family deals",
  kids_menu: "kids menu",
  loyalty_program: "loyalty program",
  dine_in_seating: "dine-in seating",
  outdoor_seating: "outdoor seating",
  premium_ingredients: "premium ingredients",
  social_media: "social media",
  word_of_mouth: "word of mouth",
  delivery_app: "delivery apps",
  signage: "the shopfront",
  flyer: "letterbox flyers",
  thai: "Thai",
  indian: "Indian",
  chinese: "Chinese",
  vietnamese: "Vietnamese",
  japanese: "Japanese",
  korean: "Korean",
  mexican: "Mexican",
  italian: "Italian",
  greek: "Greek",
  nepalese: "Nepalese",
};

/** greater_sydney -> Greater Sydney; vegan_options -> vegan options */
export function words(code: string | null | undefined): string {
  if (!code) return "";
  return WORDS[code] ?? code.replace(/_/g, " ");
}

export function capitalise(text: string): string {
  return text ? text[0].toUpperCase() + text.slice(1) : text;
}

/** ["a","b","c"] -> "a, b and c" */
export function listWords(items: string[]): string {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")} and ${items[items.length - 1]}`;
}

/** "a" or "an" for the next word. */
export function article(next: string): string {
  return /^[aeiou]/i.test(next) ? "an" : "a";
}

/** A pizza takeaway in Greater Sydney (or in Hurstville and Penshurst, when the suburbs are known) */
export function describeBusiness(spec: { cuisine: string; category: string; location: string }, priceLevel?: string, places?: string[]): string {
  const cuisine = spec.cuisine === spec.category || spec.cuisine === "cafe" ? "" : words(spec.cuisine);
  const parts = [priceLevel ? `${priceLevel}-priced` : "", cuisine, spec.category].filter(Boolean).join(" ");
  const where = places && places.length ? (places.length > 3 ? `${places.slice(0, 2).join(", ")} and ${places.length - 2} more suburbs` : listWords(places)) : words(spec.location);
  return `${capitalise(article(parts))} ${parts} in ${where}`;
}

export function dateTime(iso: string | null | undefined): string {
  if (!iso) return "–";
  const d = new Date(iso.endsWith("Z") || iso.includes("+") ? iso : `${iso}Z`);
  return d.toLocaleString("en-AU", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

export function shortDate(iso: string): string {
  return new Date(`${iso}T00:00:00`).toLocaleDateString("en-AU", { day: "numeric", month: "short", year: "numeric" });
}

export function ageWords(age: string): string {
  if (age.endsWith("+")) return `${age.slice(0, -1)} or older`;
  return age.replace("-", " to ");
}
