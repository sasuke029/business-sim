import { memo, useMemo, useRef } from "react";
import { money } from "../lib/format";
import { BREAK_EVEN, RESIDENTS, WEEKS } from "./exampleRun";
import { useScrollProgress, useTicker } from "./motion";
import { Container, SectionHead } from "./ui";

type State = "unheard" | "elsewhere" | "bought";
const STATES: State[] = ["unheard", "elsewhere", "bought"];

const LABEL: Record<State | "waiting", string> = {
  waiting: "Hasn't wanted takeaway yet",
  unheard: "Wanted takeaway, hadn't heard of it",
  elsewhere: "Knew of it, went elsewhere",
  bought: "Bought from it",
};
const FILL: Record<State | "waiting", string> = {
  waiting: "var(--color-noneed)",
  unheard: "var(--color-unheard)",
  elsewhere: "var(--color-elsewhere)",
  bought: "var(--color-bought)",
};

const NEVER = 99;
const week = (c: string) => (c === "z" ? NEVER : parseInt(c, 16));

/** Each resident's first week wanting takeaway, first week knowing the shop, first week buying. */
const PEOPLE = Array.from({ length: RESIDENTS.length / 3 }, (_, i) => ({
  wanted: week(RESIDENTS[i * 3]),
  knew: week(RESIDENTS[i * 3 + 1]),
  bought: week(RESIDENTS[i * 3 + 2]),
}));
const COLS = 36;
const PITCH = 10;
const R = 3.4;
const pos = (i: number) => ({ cx: (i % COLS) * PITCH + PITCH / 2, cy: Math.floor(i / COLS) * PITCH + PITCH / 2 });

function stateAt(p: (typeof PEOPLE)[number], w: number): State | "waiting" {
  if (p.bought <= w) return "bought";
  if (p.knew <= w) return "elsewhere";
  if (p.wanted <= w) return "unheard";
  return "waiting";
}

/** Residents who reach `state` in week `w`, drawn once; only the layer's opacity changes. */
const Layer = memo(function Layer({ state, w, visible }: { state: State; w: number; visible: boolean }) {
  const key = state === "unheard" ? "wanted" : state === "elsewhere" ? "knew" : "bought";
  const dots = PEOPLE.flatMap((p, i) => (p[key] === w ? [i] : []));
  return (
    <g className="week-layer" style={{ opacity: visible ? 1 : 0 }}>
      {dots.map((i) => (
        <circle key={i} {...pos(i)} r={R} fill={FILL[state]} />
      ))}
    </g>
  );
});

const Field = memo(function Field({ current }: { current: number }) {
  return (
    <svg viewBox={`0 0 ${COLS * PITCH} ${Math.ceil(PEOPLE.length / COLS) * PITCH}`} className="h-full max-h-full w-full" aria-hidden="true">
      <g>
        {PEOPLE.map((_, i) => (
          <circle key={i} {...pos(i)} r={R} fill={FILL.waiting} />
        ))}
      </g>
      {STATES.map((s) =>
        Array.from({ length: 12 }, (_, k) => k + 1).map((w) => <Layer key={`${s}-${w}`} state={s} w={w} visible={current >= w} />),
      )}
    </svg>
  );
});

function Stats({ current }: { current: number }) {
  const row = current > 0 ? WEEKS[current - 1] : null;
  const sales = useTicker(row?.sales ?? 0, 250);
  const counts = useMemo(() => {
    const c = { waiting: 0, unheard: 0, elsewhere: 0, bought: 0 };
    for (const p of PEOPLE) c[stateAt(p, current)]++;
    return c;
  }, [current]);
  const firstAbove = WEEKS.find((w) => w.sales >= BREAK_EVEN)?.week;
  const scale = 32000;

  return (
    <div className="flex flex-col gap-4 lg:gap-8">
      <div className="flex items-baseline gap-3 lg:block">
        <p className="wide whitespace-nowrap text-[clamp(1.6rem,4vw,2.45rem)] font-semibold leading-none tracking-tight">
          {current === 0 ? "Opening day" : `Week ${current}`}
        </p>
        <p className="text-sm text-muted lg:mt-2">
          of 12<span className="hidden lg:inline"> · Slice of Heaven, Greater Sydney</span>
        </p>
      </div>

      <div>
        <p className="text-sm text-muted">Sales this week, median of 10 runs</p>
        <p className="wide mt-1 text-[clamp(1.6rem,4vw,2.45rem)] font-semibold leading-none tracking-tight tabular-nums">{money(Math.round(sales))}</p>
        <div className="relative mt-3 h-2 rounded-full bg-noneed" aria-hidden="true">
          <div
            className="absolute inset-y-0 left-0 w-full origin-left rounded-full bg-bought transition-transform duration-[var(--dur-base)] ease-[var(--ease-enter)]"
            style={{ transform: `scaleX(${Math.min(1, (row?.sales ?? 0) / scale)})` }}
          />
          <div className="absolute -bottom-1 -top-1 w-0.5 bg-ink" style={{ left: `${(BREAK_EVEN / scale) * 100}%` }} />
        </div>
        <p className="mt-2 text-sm text-muted">
          Break-even {money(BREAK_EVEN)}
          {row && firstAbove && current >= firstAbove ? ` · above it since week ${firstAbove}` : ""}
          {row ? ` · ${Math.round(row.aware * 100)}% have heard of it` : ""}
        </p>
      </div>

      <ul className="grid gap-y-1 text-sm lg:gap-y-2">
        {(["bought", "elsewhere", "unheard", "waiting"] as const).map((s) => (
          <li key={s} className="flex items-center gap-2">
            <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: FILL[s] }} aria-hidden="true" />
            <span className="wide w-12 shrink-0 font-semibold tabular-nums">{counts[s].toLocaleString("en-AU")}</span>
            <span className="text-muted">{LABEL[s]}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/**
 * The standout scroll moment: a pinned panel where scrolling plays the example shop's
 * 12 weeks. Residents change colour as they want takeaway, hear of the shop and buy.
 */
export function TwelveWeeks() {
  const track = useRef<HTMLDivElement>(null);
  const progress = useScrollProgress(track);
  // A short pause at each end: opening day before the first week, week 12 held at the end.
  const current = progress < 0.04 ? 0 : Math.min(12, Math.ceil(((progress - 0.04) / 0.9) * 12));

  return (
    <section aria-labelledby="demo" className="scroll-mt-16 border-t-2 border-ink">
      <Container className="pt-16 sm:pt-24">
        <SectionHead
          id="demo"
          title="Twelve weeks of Slice of Heaven, in one scroll"
          lead="Slice of Heaven is the example business in the app: wood-fired halal pizza in Sydney, $18 a head, open 4 pm to 10 pm, with flyers and delivery apps. Keep scrolling and watch 1,284 nearby residents decide."
        />
      </Container>

      <div ref={track} className="relative h-[340vh]">
        <div className="sticky top-16 flex h-[calc(100svh-4rem)] items-center">
          <Container className="grid h-full max-h-[46rem] grid-rows-[auto_minmax(0,1fr)] items-center gap-6 py-6 lg:grid-cols-[minmax(0,22rem)_minmax(0,1fr)] lg:grid-rows-1 lg:gap-16">
            <Stats current={current} />
            <div className="flex h-full min-h-0 items-center justify-center">
              <Field current={current} />
            </div>
          </Container>
        </div>
      </div>

      <Container className="pb-16 sm:pb-24">
        <p className="max-w-[42rem] text-sm text-muted">
          Residents: one run of the simulation. Sales: the middle of 10 runs. This run includes first impressions from a language model, which liked the
          shop's description. Without them the same shop sells about $10,800 a week, so the app shows you both versions.
        </p>
        <details className="faq mt-6 max-w-[42rem] rounded-lg border border-rule bg-surface">
          <summary className="flex min-h-12 cursor-pointer items-center justify-between gap-4 px-5 font-semibold">
            See the numbers week by week
            <span className="faq-icon text-xl leading-none text-muted" aria-hidden="true">
              +
            </span>
          </summary>
          <div className="faq-answer overflow-x-auto px-5 pb-5">
            <table className="w-full text-sm">
              <caption className="sr-only">Weekly sales of the example pizza shop, median and range across 10 runs</caption>
              <thead>
                <tr className="text-left text-muted">
                  <th scope="col" className="py-2 pr-4 font-medium">
                    Week
                  </th>
                  <th scope="col" className="py-2 pr-4 text-right font-medium">
                    Sales (median)
                  </th>
                  <th scope="col" className="py-2 pr-4 text-right font-medium">
                    Range across runs
                  </th>
                  <th scope="col" className="py-2 text-right font-medium">
                    Heard of it
                  </th>
                </tr>
              </thead>
              <tbody>
                {WEEKS.map((w) => (
                  <tr key={w.week} className="border-t border-rule">
                    <th scope="row" className="py-2 pr-4 text-left font-normal">
                      {w.week}
                    </th>
                    <td className="py-2 pr-4 text-right tabular-nums">{money(w.sales)}</td>
                    <td className="py-2 pr-4 text-right tabular-nums text-muted">
                      {money(w.low)} to {money(w.high)}
                    </td>
                    <td className="py-2 text-right tabular-nums">{Math.round(w.aware * 100)}%</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      </Container>
    </section>
  );
}
