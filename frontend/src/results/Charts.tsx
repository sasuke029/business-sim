import { Area, Bar, CartesianGrid, Cell, ComposedChart, LabelList, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { PriceRow, WeekRow } from "../api/types";
import { count, money, moneyShort, pct } from "../lib/format";

const AXIS = { fontSize: 13, fill: "var(--color-muted)" };

/** Round axis ticks from 0: steps of 1, 2, 2.5 or 5 times a power of ten. */
export function niceTicks(max: number, target = 4): number[] {
  if (!(max > 0)) return [0, 1];
  const raw = max / target;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((v) => v >= raw) ?? 10 * power;
  const ticks = [];
  for (let v = 0; v < max + step; v += step) ticks.push(Math.round(v * 100) / 100);
  return ticks;
}

function TipBox({ title, lines }: { title: string; lines: string[] }) {
  return (
    <div className="rounded-md border border-rule bg-surface px-3 py-2 text-sm shadow-md">
      <p className="font-semibold">{title}</p>
      {lines.map((l) => (
        <p key={l}>{l}</p>
      ))}
    </div>
  );
}

/** Weekly sales: the median run as a line, the range across runs as a band, break-even and an even share as reference lines. */
export function WeeklySales({ weeks, breakEven, fairShare }: { weeks: WeekRow[]; breakEven: number | null; fairShare: number }) {
  const data = weeks.map((w) => ({ week: w.week, median: w.sales_median, band: [w.sales_low, w.sales_high] as [number, number], row: w }));
  const ticks = niceTicks(Math.max(...weeks.map((w) => w.sales_high), breakEven ?? 0, fairShare) * 1.05);
  const top = ticks[ticks.length - 1];
  return (
    <div>
      <div className="h-72 sm:h-80" role="img" aria-label="Weekly sales by week, with the range across runs">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={data} margin={{ top: 22, right: 12, bottom: 18, left: 0 }}>
            <CartesianGrid vertical={false} stroke="var(--color-rule)" />
            <XAxis dataKey="week" tick={AXIS} tickLine={false} axisLine={{ stroke: "var(--color-rule)" }} label={{ value: "Week", position: "insideBottom", offset: -10, ...AXIS }} />
            <YAxis tick={AXIS} tickLine={false} axisLine={false} tickFormatter={moneyShort} domain={[0, top]} ticks={ticks} width={56} />
            <Area dataKey="band" stroke="none" fill="var(--color-band)" isAnimationActive={false} activeDot={false} />
            <ReferenceLine y={fairShare} stroke="var(--color-muted)" strokeDasharray="5 4" label={{ value: `Even share of the market ${money(fairShare)}`, position: breakEven && fairShare < breakEven ? "insideTopLeft" : "insideBottomLeft", ...AXIS }} />
            {breakEven && (
              <ReferenceLine y={breakEven} stroke="var(--color-ink)" strokeDasharray="5 4" label={{ value: `Break-even ${money(breakEven)}`, position: fairShare > breakEven ? "insideTopLeft" : "insideBottomLeft", fontSize: 13, fill: "var(--color-ink)" }} />
            )}
            <Line dataKey="median" stroke="var(--color-series)" strokeWidth={2} dot={false} isAnimationActive={false} activeDot={{ r: 5, stroke: "var(--color-surface)", strokeWidth: 2 }} />
            <Tooltip
              cursor={{ stroke: "var(--color-muted)", strokeWidth: 1 }}
              content={({ active, payload }) => {
                const w = active && payload?.[0] ? (payload[0].payload as { row: WeekRow }).row : null;
                if (!w) return null;
                return (
                  <TipBox
                    title={`Week ${w.week}`}
                    lines={[
                      `Sales ${money(w.sales_median)} (runs ${money(w.sales_low)} to ${money(w.sales_high)})`,
                      `${count(w.visits_median)} visits, ${count(w.new_customers_median)} first-timers`,
                      `${pct(w.aware_share_median)} of residents have heard of it`,
                    ]}
                  />
                );
              }}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="hint mt-1">The line is the middle run; the shaded band shows the range across runs.</p>
    </div>
  );
}

/** Money left after food costs at each price, with fixed costs as the line to clear. */
export function PriceResponse({ rows, fixedCosts }: { rows: PriceRow[]; fixedCosts: number | null }) {
  const data = rows.map((r) => ({ ...r, label: r.price_change_pct === 0 ? `${money(r.average_spend, true)} now` : `${money(r.average_spend, true)}` }));
  const ticks = niceTicks(Math.max(...rows.map((r) => r.weekly_after_food_costs), fixedCosts ?? 0) * 1.05);
  const top = ticks[ticks.length - 1];
  return (
    <div className="h-72" role="img" aria-label="Weekly money after food costs at five prices">
      <ResponsiveContainer width="100%" height="100%">
        <ComposedChart data={data} margin={{ top: 12, right: 124, bottom: 4, left: 0 }} barCategoryGap="28%">
          <CartesianGrid vertical={false} stroke="var(--color-rule)" />
          <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={{ stroke: "var(--color-rule)" }} />
          <YAxis tick={AXIS} tickLine={false} axisLine={false} tickFormatter={moneyShort} domain={[0, top]} ticks={ticks} width={56} />
          <Bar dataKey="weekly_after_food_costs" radius={[4, 4, 0, 0]} isAnimationActive={false}>
            {data.map((d) => (
              <Cell key={d.price_change_pct} fill={d.price_change_pct === 0 ? "var(--color-series)" : "var(--color-series-tint)"} />
            ))}
            <LabelList
              dataKey="weekly_after_food_costs"
              content={(p) => {
                const { x, y, width, index } = p as { x: number; y: number; width: number; index: number };
                const current = data[index]?.price_change_pct === 0;
                return (
                  <text x={x + width / 2} y={y + 20} textAnchor="middle" fontSize={13} fontWeight={600} fill={current ? "var(--color-on-series)" : "var(--color-ink)"}>
                    {moneyShort(data[index].weekly_after_food_costs)}
                  </text>
                );
              }}
            />
          </Bar>
          {fixedCosts && (
            <ReferenceLine y={fixedCosts} stroke="var(--color-ink)" strokeDasharray="5 4" label={{ value: `Fixed costs ${moneyShort(fixedCosts)}`, position: "right", fontSize: 13, fill: "var(--color-ink)" }} />
          )}
          <Tooltip
            cursor={{ fill: "var(--color-canvas)" }}
            content={({ active, payload }) => {
              const r = active && payload?.[0] ? (payload[0].payload as PriceRow) : null;
              if (!r) return null;
              const change = r.price_change_pct === 0 ? "Your price" : `${r.price_change_pct > 0 ? "+" : ""}${r.price_change_pct}% on your price`;
              return (
                <TipBox
                  title={`${money(r.average_spend, true)} a head (${change})`}
                  lines={[
                    `${count(r.weekly_visits)} visits and ${money(r.weekly_sales.median)} sales a week`,
                    `${money(r.weekly_after_food_costs)} left after food costs`,
                    ...(r.covers_fixed_costs_share === null ? [] : [`Covers fixed costs in ${pct(r.covers_fixed_costs_share)} of runs`]),
                  ]}
                />
              );
            }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}

export interface BarRow {
  key: string;
  label: string;
  value: number;
  display: string;
  colour?: string;
  muted?: boolean;
}

/** Labelled horizontal bars, as a table so every value is readable without the bar. */
export function BarRows({ rows, max, caption, colour = "var(--color-series)", reference }: {
  rows: BarRow[];
  max: number;
  caption: string;
  colour?: string;
  reference?: { value: number; label: string };
}) {
  return (
    <table className="w-full border-collapse">
      <caption className="sr-only">{caption}</caption>
      <tbody>
        {rows.map((r) => (
          <tr key={r.key} className={r.muted ? "text-muted" : ""}>
            <th scope="row" className="w-[38%] py-1.5 pr-3 text-left align-middle font-normal leading-snug">
              {r.label}
            </th>
            <td className="py-1.5 align-middle">
              <div className="relative h-4">
                {reference && (
                  <span
                    aria-hidden="true"
                    className="absolute -bottom-1 -top-1 w-px bg-ink"
                    style={{ left: `${(reference.value / max) * 100}%` }}
                  />
                )}
                <span
                  aria-hidden="true"
                  className="absolute left-0 top-0 h-full rounded-r-[4px]"
                  style={{ width: `${Math.max(0.5, Math.min(100, (r.value / max) * 100))}%`, background: r.colour ?? colour, opacity: r.muted ? 0.45 : 1 }}
                />
              </div>
            </td>
            <td className="w-14 py-1.5 pl-3 text-right align-middle font-medium">{r.display}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
