import { useEffect, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from "react";
import type { PeopleOut, Person } from "../api/client";
import { ageWords, count } from "../lib/format";
import { STATUS, STATUS_ORDER, type Status } from "./labels";

function useWidth<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const ro = new ResizeObserver(([e]) => setWidth(Math.floor(e.contentRect.width)));
    ro.observe(ref.current);
    return () => ro.disconnect();
  }, []);
  return [ref, width] as const;
}

export function personLine(p: Person): string {
  const did =
    p.status === "bought" ? `bought ${p.visits === 1 ? "once" : `${p.visits} times`}` : STATUS[p.status as Status].sentence;
  const w = p.weight ?? 1;
  const stands = Math.abs(w - 1) > 0.01 ? `; counts as ${w.toFixed(1)} average residents here` : "";
  return `${p.first_name || "Resident"}, ${ageWords(p.age)}, ${did}${stands}`;
}

/** One dot per resident nearby, grouped by what they did in the first run. Click a dot to meet them. */
export function PeopleField({ data, onOpen, selected }: { data: PeopleOut; onOpen: (p: Person) => void; selected?: number }) {
  const [box, width] = useWidth<HTMLDivElement>();
  const people = useMemo(
    () => [...data.people].sort((a, b) => STATUS_ORDER.indexOf(a.status as Status) - STATUS_ORDER.indexOf(b.status as Status) || a.agent_id - b.agent_id),
    [data.people],
  );
  const pitch = width < 560 ? 10 : 13;
  const r = width < 560 ? 3.6 : 4.6;
  // residents reweighted to real suburbs stand for different numbers of people: bigger dot, more people
  const weighted = data.people.some((p) => Math.abs((p.weight ?? 1) - 1) > 0.01);
  const radius = (p: Person) => (weighted ? Math.max(1.4, Math.min(pitch / 2 - 0.3, r * Math.sqrt(p.weight ?? 1))) : r);
  const cols = Math.max(10, Math.floor(width / pitch));
  const rows = Math.ceil(people.length / cols);
  const [hover, setHover] = useState<number | null>(null);
  const [active, setActive] = useState<number | null>(null);
  const shown = hover ?? active;

  const indexAt = (e: MouseEvent<SVGSVGElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    const c = Math.floor((e.clientX - rect.left) / pitch);
    const rr = Math.floor((e.clientY - rect.top) / pitch);
    const i = rr * cols + c;
    return c >= 0 && c < cols && i >= 0 && i < people.length ? i : null;
  };

  const onKey = (e: KeyboardEvent<SVGSVGElement>) => {
    const cur = active ?? 0;
    const step: Record<string, number> = { ArrowRight: 1, ArrowLeft: -1, ArrowDown: cols, ArrowUp: -cols, Home: -cur, End: people.length - 1 - cur };
    if (e.key in step) {
      e.preventDefault();
      setActive(Math.max(0, Math.min(people.length - 1, cur + step[e.key])));
    } else if ((e.key === "Enter" || e.key === " ") && active !== null) {
      e.preventDefault();
      onOpen(people[active]);
    }
  };

  const groups = STATUS_ORDER.map((s) => people.map((p, i) => [p, i] as const).filter(([p]) => p.status === s));
  const tip = shown !== null ? people[shown] : null;
  const tipX = shown !== null ? (shown % cols) * pitch + pitch / 2 : 0;
  const tipY = shown !== null ? Math.floor(shown / cols) * pitch : 0;

  return (
    <div>
      <ul className="flex flex-wrap gap-x-6 gap-y-2" aria-label="Legend">
        {STATUS_ORDER.map((s) => (
          <li key={s} className="flex items-center gap-2">
            <svg width="12" height="12" aria-hidden="true">
              <circle cx="6" cy="6" r="5" fill={STATUS[s].colour} stroke={s === "no_need" ? "var(--color-dot-edge)" : "none"} />
            </svg>
            <span>
              {STATUS[s].label} <span className="font-semibold">{weighted ? `about ${count(data.real_people?.[s] ?? 0)}` : count(data.counts[s] ?? 0)}</span>
            </span>
          </li>
        ))}
      </ul>
      <div ref={box} className="relative mt-5">
        {width > 0 && (
          <svg
            width={cols * pitch}
            height={rows * pitch}
            role="application"
            aria-roledescription="dot grid"
            aria-label={`${count(people.length)} residents. Use the arrow keys to move between them and Enter to meet one.`}
            tabIndex={0}
            className="block cursor-pointer select-none"
            onMouseMove={(e) => setHover(indexAt(e))}
            onMouseLeave={() => setHover(null)}
            onClick={(e) => {
              const i = indexAt(e);
              if (i !== null) {
                setActive(i);
                onOpen(people[i]);
              }
            }}
            onKeyDown={onKey}
            onFocus={() => active === null && setActive(0)}
            onBlur={() => setActive(null)}
          >
            {groups.map((g, gi) => (
              <g key={STATUS_ORDER[gi]} className="dot-group" style={{ animationDelay: `${gi * 140}ms` }}>
                {g.map(([p, i]) => (
                  <circle
                    key={p.agent_id}
                    cx={(i % cols) * pitch + pitch / 2}
                    cy={Math.floor(i / cols) * pitch + pitch / 2}
                    r={radius(p)}
                    fill={STATUS[p.status as Status].colour}
                  />
                ))}
              </g>
            ))}
            {shown !== null && (
              <circle cx={tipX} cy={tipY + pitch / 2} r={r + 2.2} fill="none" stroke="var(--color-ink)" strokeWidth={2} pointerEvents="none" />
            )}
            {selected !== undefined &&
              people.map((p, i) =>
                p.agent_id === selected ? (
                  <circle key="sel" cx={(i % cols) * pitch + pitch / 2} cy={Math.floor(i / cols) * pitch + pitch / 2} r={r + 2.2} fill="none" stroke="var(--color-eucalypt)" strokeWidth={2.5} pointerEvents="none" />
                ) : null,
              )}
          </svg>
        )}
        {tip && (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute z-10 w-max max-w-64 -translate-x-1/2 -translate-y-full rounded-md bg-ink px-3 py-2 text-sm text-canvas shadow-lg"
            style={{ left: Math.min(Math.max(tipX, 110), Math.max(110, width - 110)), top: tipY - 6 }}
          >
            {personLine(tip)}
          </div>
        )}
        <p className="sr-only" role="status" aria-live="polite">
          {active !== null ? personLine(people[active]) : ""}
        </p>
      </div>
    </div>
  );
}
