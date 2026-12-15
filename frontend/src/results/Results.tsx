import { useCallback, useState, type ReactNode } from "react";
import type { Person, SimulationOut } from "../api/client";
import { usePeople, useSuburbsByCode } from "../api/hooks";
import type { BusinessSpec, Report, Scenario } from "../api/types";
import { ErrorNote, Loading } from "../components/Feedback";
import { capitalise, count, listWords, money, pct, words } from "../lib/format";
import { BarRows, PriceResponse, WeeklySales } from "./Charts";
import { groupLabel, orderedSegments, QUOTE_KEY, SEGMENT_TITLES } from "./labels";
import { PeopleField } from "./PeopleField";
import { PersonPanel } from "./PersonPanel";

const RULES = "rules only";
const IMPRESSIONS = "with first impressions";

function Section({ id, title, intro, children }: { id: string; title: string; intro?: ReactNode; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="mt-16">
      <h2 id={id} className="wide text-2xl font-bold">
        {title}
      </h2>
      {intro && <div className="mt-2 max-w-2xl text-muted">{intro}</div>}
      <div className="mt-6">{children}</div>
    </section>
  );
}

function runsWord(share: number | null, runs: number): string {
  if (share === null) return "";
  const n = Math.round(share * runs);
  return `${n} of ${runs} runs`;
}

function Verdict({ report }: { report: Report }) {
  const rules = report.scenarios[RULES];
  const imp = report.scenarios[IMPRESSIONS];
  const be = report.break_even_weekly_sales;
  const weeks = rules.weekly.length;
  const r = rules.summary["weekly sales, last 4 weeks"].median;
  return (
    <div className="max-w-3xl">
      <p className="wide text-[clamp(1.35rem,2.6vw,1.75rem)] font-semibold leading-snug">
        By its last month it sells about <span className="font-extrabold">{money(r)}</span> a week
        {imp ? (
          <>
            {" "}
            on the rules alone, or <span className="font-extrabold">{money(imp.summary["weekly sales, last 4 weeks"].median)}</span> if residents like the
            idea as much as the language model did
          </>
        ) : null}
        .
      </p>
      {be ? (
        <p className="mt-3 text-lg">
          Break-even is {money(be)} a week. It gets there in {runsWord(rules.summary["runs at or above break-even in the last 4 weeks"], report.runs)}
          {imp ? ` on the rules alone and ${runsWord(imp.summary["runs at or above break-even in the last 4 weeks"], report.runs)} with first impressions` : ""}.
          {imp ? " The real answer is likely between the two." : ""}
        </p>
      ) : (
        <p className="mt-3 text-lg">No weekly costs were entered, so there is no break-even line. {weeks} weeks simulated.</p>
      )}
    </div>
  );
}

function VersionSwitch({ versions, value, onChange }: { versions: string[]; value: string; onChange: (v: string) => void }) {
  if (versions.length < 2) return null;
  return (
    <fieldset className="mt-10 flex flex-wrap items-center gap-x-4 gap-y-2">
      <legend className="sr-only">Which version to show</legend>
      <span className="font-semibold" aria-hidden="true">
        Show details for
      </span>
      <div className="inline-flex rounded-md bg-eucalypt-tint p-1">
        {versions.map((v) => (
          <label
            key={v}
            className={`cursor-pointer rounded px-3 py-1.5 has-[:focus-visible]:outline has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-eucalypt ${
              v === value ? "bg-surface font-semibold shadow-sm" : "text-eucalypt-dark"
            }`}
          >
            <input type="radio" name="version" className="sr-only" value={v} checked={v === value} onChange={() => onChange(v)} />
            {v === RULES ? "Rules only" : "With first impressions"}
          </label>
        ))}
      </div>
    </fieldset>
  );
}

function Reasons({ scenario, quotes }: { scenario: Scenario; quotes: Report["quotes"] }) {
  const rows = scenario.reasons.filter((r) => r.share >= 0.005);
  const max = Math.max(...rows.map((r) => r.share));
  const withQuotes = rows
    .map((r) => ({ r, q: quotes?.[QUOTE_KEY[r.reason] ?? r.meaning] ?? [] }))
    .filter((x) => x.q.length)
    .slice(0, 4);
  return (
    <div className="grid gap-10 lg:grid-cols-2">
      <BarRows
        caption="Why people who wanted this kind of food went elsewhere"
        max={max}
        rows={rows.map((r) => ({
          key: r.reason,
          label: capitalise(r.meaning),
          value: r.share,
          display: pct(r.share),
          colour: r.reason === "not_aware" ? "var(--color-unheard)" : "var(--color-elsewhere)",
        }))}
      />
      {withQuotes.length > 0 && (
        <div className="space-y-6">
          {withQuotes.map(({ r, q }) => (
            <figure key={r.reason}>
              <blockquote className="border-l-[3px] border-elsewhere pl-4 text-lg leading-snug">“{q[0].quote}”</blockquote>
              <figcaption className="mt-1.5 pl-4 text-sm text-muted">
                <span className="font-semibold text-ink">{q[0].name}</span>, on why: {r.meaning}
              </figcaption>
            </figure>
          ))}
          <p className="hint">Quotes are written by the language model in each resident's voice, about the reason the simulation gave.</p>
        </div>
      )}
    </div>
  );
}

function Segments({ scenario }: { scenario: Scenario }) {
  const groups = orderedSegments(scenario.segments);
  const max = Math.max(140, ...scenario.segments.map((s) => s.index)) * 1.05;
  return (
    <div className="grid gap-x-12 gap-y-10 md:grid-cols-2">
      {groups.map(([seg, rows]) => (
        <div key={seg}>
          <h3 className="mb-2 font-semibold">{SEGMENT_TITLES[seg] ?? capitalise(seg)}</h3>
          <BarRows
            caption={`${SEGMENT_TITLES[seg] ?? seg}: how often each group bought, where 100 is the average`}
            max={max}
            reference={{ value: 100, label: "average" }}
            rows={rows.map((r) => ({
              key: r.group,
              label: groupLabel(seg, String(r.group)) + (r.population_share < 0.02 ? " (few people)" : ""),
              value: r.index,
              display: String(r.index),
              muted: r.population_share < 0.02,
            }))}
          />
        </div>
      ))}
    </div>
  );
}

function Assumptions({ report }: { report: Report }) {
  const groups = [...new Set(report.assumptions.map((a) => a.group))];
  return (
    <div className="space-y-8">
      {groups.map((g) => (
        <div key={g} className="overflow-x-auto">
          <h3 className="mb-2 font-semibold">{g}</h3>
          <table className="w-full min-w-[40rem] text-left">
            <thead className="text-sm text-muted">
              <tr className="border-b border-rule">
                <th className="w-[38%] py-2 pr-4 font-medium">Assumption</th>
                <th className="w-[16%] py-2 pr-4 font-medium">Value</th>
                <th className="py-2 font-medium">Based on</th>
              </tr>
            </thead>
            <tbody>
              {report.assumptions
                .filter((a) => a.group === g)
                .map((a) => (
                  <tr key={a.assumption} className="border-b border-rule align-top last:border-0">
                    <td className="py-2.5 pr-4">
                      {a.assumption}
                      {a.matters_most && <span className="ml-2 whitespace-nowrap rounded bg-eucalypt-tint px-1.5 py-0.5 text-xs font-semibold text-eucalypt-dark">Matters most</span>}
                    </td>
                    <td className="py-2.5 pr-4 font-medium">{a.value}</td>
                    <td className="py-2.5 text-sm text-muted">{a.source}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      ))}
    </div>
  );
}

function download(report: Report, name: string) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = `${name.toLowerCase().replace(/[^a-z0-9]+/g, "-")}-report.json`;
  a.click();
  URL.revokeObjectURL(url);
}

export function Results({ sim, report, spec }: { sim: SimulationOut; report: Report; spec: BusinessSpec }) {
  const versions = Object.keys(report.scenarios);
  const [version, setVersion] = useState(versions.includes(RULES) ? RULES : versions[0]);
  const scenario = report.scenarios[version];
  const people = usePeople(sim, version);
  const [person, setPerson] = useState<Person | null>(null);
  const close = useCallback(() => setPerson(null), []);
  const s = scenario.summary;
  const prices = report.price_response?.[version] ?? [];
  const fixedCosts = Number(String(report.market["weekly fixed costs"] ?? "").replace(/[^0-9.]/g, "")) || null;
  const best = prices.length ? prices.reduce((a, b) => (b.weekly_after_food_costs > a.weekly_after_food_costs ? b : a)) : null;
  const now = prices.find((p) => p.price_change_pct === 0);
  const heard = Object.entries(scenario.awareness_sources).sort((a, b) => b[1] - a[1]);
  const [copied, setCopied] = useState(false);
  const places = useSuburbsByCode(spec.suburbs).data?.map((s) => s.name) ?? [];
  const perResident = Math.round(Number(report.market["real people per agent"]) || 7);

  return (
    <>
      <Verdict report={report} />
      <VersionSwitch versions={versions} value={version} onChange={setVersion} />

      <Section
        id="who"
        title="Who bought"
        intro={
          spec.suburbs?.length ? (
            <>
              Each dot is one synthetic resident, reweighted so that together they match {places.length ? listWords(places) : "your suburbs"} in the 2021 Census.
              Bigger dots stand for more real people (about {perResident} each on average). This is the first run; other runs differ a little. Select a
              dot to meet that person.
            </>
          ) : (
            <>
              Each dot is one synthetic resident of {words(spec.location)}, standing in for about {perResident} real adults. This is the first run; other
              runs differ a little. Select a dot to meet that person.
            </>
          )
        }
      >
        {people.isPending && <Loading label="Placing residents" />}
        {people.isError && <ErrorNote error={people.error} title="The residents could not be loaded" />}
        {people.data && <PeopleField data={people.data} onOpen={setPerson} selected={person?.agent_id} />}
      </Section>

      <Section
        id="weeks"
        title="Sales week by week"
        intro={
          <>
            About {count(Math.round(s["people who bought at least once"].median / 10) * 10)} real people buy at least once,
            and {pct(s["repeat rate (customers who came back)"].median)} of them come back. By the end {pct(s["aware of the business by the end"].median)} of
            residents have heard of it.
          </>
        }
      >
        <WeeklySales weeks={scenario.weekly} breakEven={report.break_even_weekly_sales} fairShare={report.fair_share_weekly_sales} />
      </Section>

      {prices.length > 0 && best && now && (
        <Section
          id="price"
          title="What price leaves the most money"
          intro={
            <>
              After food costs, {best.price_change_pct === 0 ? "your current price" : `${money(best.average_spend, true)} a head`} leaves the most:{" "}
              {money(best.weekly_after_food_costs)} a week, against {money(now.weekly_after_food_costs)} at your price. Lower prices bring more customers but less
              money from each. Small differences are within the run-to-run noise.
            </>
          }
        >
          <PriceResponse rows={prices} fixedCosts={fixedCosts} />
        </Section>
      )}

      <Section
        id="why"
        title="Why people went elsewhere"
        intro="Among residents who wanted this kind of food and chose another place, the reason the simulation recorded."
      >
        <Reasons scenario={scenario} quotes={report.quotes} />
      </Section>

      <Section id="suits" title="Who it suits" intro="How often each group bought compared with residents overall. 100 is average; 150 means half as often again.">
        <Segments scenario={scenario} />
      </Section>

      <Section id="heard" title="How people heard about it" intro="Where residents who knew of the business first heard of it.">
        <div className="max-w-2xl">
          <BarRows
            caption="How people first heard about the business"
            max={Math.max(...heard.map(([, v]) => v))}
            rows={heard.map(([k, v]) => ({ key: k, label: capitalise(words(k)), value: v, display: pct(v) }))}
          />
        </div>
      </Section>

      <Section
        id="assumptions"
        title="What these results rest on"
        intro="Every number the simulation assumes, and where it comes from. The ones marked matter most: change them and the results move the most."
      >
        <Assumptions report={report} />
      </Section>

      <Section id="share" title="Summary to share">
        <p className="max-w-3xl text-lg">{report.summary_text}</p>
        <div className="mt-6 flex flex-wrap gap-3">
          <button
            className="btn btn-quiet"
            onClick={() => navigator.clipboard?.writeText(report.summary_text).then(() => setCopied(true), () => setCopied(false))}
          >
            {copied ? "Summary copied" : "Copy summary"}
          </button>
          <button className="btn btn-quiet" onClick={() => download(report, String(report.business.name))}>
            Download full report
          </button>
        </div>
      </Section>

      {person && <PersonPanel person={person} businessName={String(report.business.name)} onClose={close} />}
    </>
  );
}
