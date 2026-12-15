import type { Hours } from "../api/types";

export const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"] as const;
export type Day = (typeof DAYS)[number];
export const DAY_NAMES: Record<Day, string> = {
  mon: "Mon",
  tue: "Tue",
  wed: "Wed",
  thu: "Thu",
  fri: "Fri",
  sat: "Sat",
  sun: "Sun",
};

export interface DayHours {
  closed: boolean;
  open: string; // "16:00"
  close: string; // "22:00"
}
export type Week = Record<Day, DayHours>;

const RANGE = /^\s*(\d{1,2}):(\d{2})\s*-\s*(\d{1,2}):(\d{2})\s*$/;

function pad(t: string): string {
  const [h, m] = t.split(":");
  return `${h.padStart(2, "0")}:${m}`;
}

function parseDay(value: string | undefined): DayHours {
  if (!value || value.trim().toLowerCase() === "closed") return { closed: true, open: "09:00", close: "17:00" };
  const m = RANGE.exec(value);
  if (!m) return { closed: true, open: "09:00", close: "17:00" };
  return { closed: false, open: pad(`${m[1]}:${m[2]}`), close: pad(`${m[3]}:${m[4]}`) };
}

/** The API's opening_hours (a range, or {default, mon, ...}) as one entry per day. */
export function toWeek(hours: Hours | undefined): Week {
  const spec: Record<string, string> = typeof hours === "string" ? { default: hours } : (hours ?? { default: "09:00-17:00" });
  return Object.fromEntries(DAYS.map((d) => [d, parseDay(spec[d] ?? spec.default ?? "closed")])) as Week;
}

function dayText(h: DayHours): string {
  return h.closed ? "closed" : `${h.open}-${h.close}`;
}

/** Back to the API's shape: one string when every day is the same, else the most common day as default. */
export function fromWeek(week: Week): Hours {
  const texts = DAYS.map((d) => dayText(week[d]));
  if (texts.every((t) => t === texts[0])) return texts[0];
  const counts = new Map<string, number>();
  texts.forEach((t) => counts.set(t, (counts.get(t) ?? 0) + 1));
  const common = [...counts.entries()].sort((a, b) => b[1] - a[1])[0][0];
  const out: Record<string, string> = { default: common };
  DAYS.forEach((d, i) => {
    if (texts[i] !== common) out[d] = texts[i];
  });
  return out;
}

/** "16:00" -> "4pm", "06:30" -> "6:30am", "24:00" -> "midnight" */
export function clock(t: string): string {
  const [h, m] = t.split(":").map(Number);
  if ((h === 0 || h === 24) && m === 0) return "midnight";
  if (h === 12 && m === 0) return "noon";
  const hour = h % 12 === 0 ? 12 : h % 12;
  return `${hour}${m ? `:${String(m).padStart(2, "0")}` : ""}${h < 12 || h === 24 ? "am" : "pm"}`;
}

/** Days grouped for a door plate: [["Mon–Thu", "4pm–10pm"], ["Fri", "closed"]] */
export function plateRows(week: Week): [string, string][] {
  const rows: [string, string][] = [];
  let start = 0;
  for (let i = 1; i <= DAYS.length; i++) {
    if (i === DAYS.length || dayText(week[DAYS[i]]) !== dayText(week[DAYS[start]])) {
      const h = week[DAYS[start]];
      const label = i - start === 1 ? DAY_NAMES[DAYS[start]] : `${DAY_NAMES[DAYS[start]]}–${DAY_NAMES[DAYS[i - 1]]}`;
      rows.push([label, h.closed ? "Closed" : `${clock(h.open)}–${clock(h.close)}`]);
      start = i;
    }
  }
  return rows;
}
