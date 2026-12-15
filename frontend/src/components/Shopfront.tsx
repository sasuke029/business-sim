import type { Hours } from "../api/types";
import { plateRows, toWeek } from "../lib/hours";

/** The business name set like a shop sign: a fascia with an awning edge. */
export function ShopSign({ name, size = "large" }: { name: string; size?: "large" | "medium" }) {
  return (
    <div className="overflow-hidden rounded-md">
      <div className={`bg-sign text-on-sign ${size === "large" ? "px-6 py-6 sm:px-9 sm:py-8" : "px-5 py-4"}`}>
        <h1 className={`sign break-words ${size === "large" ? "text-[clamp(2.1rem,6vw,var(--text-sign))]" : "text-[clamp(1.6rem,4vw,2.25rem)]"} leading-[1.02]`}>
          {name}
        </h1>
      </div>
      <div
        aria-hidden="true"
        className="h-2.5"
        style={{ background: "repeating-linear-gradient(90deg, var(--color-sign) 0 22px, var(--color-canvas) 22px 44px)" }}
      />
    </div>
  );
}

/** Opening hours, the way they appear on a shop door. */
export function HoursPlate({ hours }: { hours: Hours }) {
  const rows = plateRows(toWeek(hours));
  return (
    <div className="rounded-lg border border-rule bg-surface px-5 py-4">
      <h3 className="wide font-bold">Opening hours</h3>
      <dl className="mt-2 grid grid-cols-[auto_1fr] gap-x-6 gap-y-1">
        {rows.map(([days, time]) => (
          <div key={days} className="contents">
            <dt className="font-medium">{days}</dt>
            <dd className={time === "Closed" ? "text-muted" : ""}>{time}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
