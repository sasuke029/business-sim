import { useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { ApiError, type ImpressionsOut, type SimulationOut } from "../api/client";
import { useBusiness, useImpressionRuns, useOptions, useSimulations, useStartImpressions, useStartSimulation, useWorld } from "../api/hooks";
import type { BusinessSpec, FirstImpressions, WorldPreview } from "../api/types";
import { ErrorNote, Loading, ProgressBar } from "../components/Feedback";
import { HoursPlate, ShopSign } from "../components/Shopfront";
import { capitalise, count, dateTime, describeBusiness, listWords, money, shortDate, words } from "../lib/format";
import { NotFoundPage } from "./NotFoundPage";

export function BusinessPage() {
  const { businessId } = useParams();
  const business = useBusiness(businessId);
  const world = useWorld(businessId);

  if (business.isPending) return <Loading label="Loading the business" />;
  if (business.isError) {
    if (business.error instanceof ApiError && (business.error.status === 404 || business.error.status === 422)) return <NotFoundPage what="business" />;
    return <ErrorNote error={business.error} title="The business could not be loaded" />;
  }
  const spec = business.data.spec as unknown as BusinessSpec;

  return (
    <div>
      <Link to="/" className="link text-sm">
        Your businesses
      </Link>
      <div className="mt-3">
        <ShopSign name={business.data.name} />
      </div>
      <p className="mt-5 max-w-3xl text-lg">
        {describeBusiness(spec, world.data?.price_level, world.data?.area?.suburbs.map((s) => s.name))}.{spec.description ? ` ${spec.description.trim()}` : ""}
      </p>

      <div className="mt-10 grid gap-12 lg:grid-cols-[minmax(0,1fr)_19rem]">
        <div className="min-w-0 space-y-14">
          <MarketSentence world={world.data} error={world.error} pending={world.isPending} spec={spec} businessId={business.data.id} />
          <RunSimulation businessId={business.data.id} />
          <PastSimulations businessId={business.data.id} />
          <Impressions businessId={business.data.id} />
        </div>
        <aside className="space-y-6" aria-label="What you entered">
          <HoursPlate hours={spec.opening_hours} />
          <Entered spec={spec} places={world.data?.area?.suburbs.map((s) => s.name)} />
          <Link to={`/new?from=${business.data.id}`} className="btn btn-quiet w-full">
            Change a copy
          </Link>
          <p className="hint">Saved businesses don't change, so past results always match what was tested.</p>
        </aside>
      </div>
    </div>
  );
}

function MarketSentence({ world, error, pending, spec, businessId }: { world?: WorldPreview; error: unknown; pending: boolean; spec: BusinessSpec; businessId: string }) {
  if (pending) return <Loading label="Looking at the local market" />;
  if (!world) return <ErrorNote error={error} title="The local market could not be loaded" />;
  const others = world.competitors.length;
  const kind = spec.category === "cafe" ? "cafes" : `${spec.category}s`;
  const adults = <strong className="font-semibold">{count(world.catchment_adults)} adults</strong>;
  const rivals = (
    <strong className="font-semibold">
      {others} other {others === 1 ? spec.category : kind}
    </strong>
  );
  const area = world.area;
  const typical = !area && (!world.catchment_from_owner || !world.competitors_from_owner);
  const places = area ? listWords(area.suburbs.map((s) => s.name)) : "";
  return (
    <section aria-labelledby="market">
      <h2 id="market" className="wide text-2xl font-bold">
        The local market
      </h2>
      <p className="mt-3 max-w-2xl text-lg">
        {area && (
          <>
            {world.catchment_from_owner ? (
              <>You said about {adults} live within reach. </>
            ) : (
              <>
                Your customers come from {places}: {adults} aged 15 and over in the 2021 Census.{" "}
              </>
            )}
            {world.competitors_estimated ? (
              <>
                There are about {rivals} nearby, estimated from the population (one per {count(world.adults_per_outlet)} adults, the NSW average).
              </>
            ) : (
              <>You said there are {rivals} nearby.</>
            )}
          </>
        )}
        {!area && world.catchment_from_owner && world.competitors_from_owner && (
          <>
            You said about {adults} live within reach, with {rivals} nearby.
          </>
        )}
        {!area && world.catchment_from_owner && !world.competitors_from_owner && (
          <>
            You said about {adults} live within reach. For competitors this uses a typical {spec.category} in {words(spec.location)}: {rivals} nearby.
          </>
        )}
        {!area && !world.catchment_from_owner && world.competitors_from_owner && (
          <>
            You said there are {rivals} nearby. Without your population, this assumes the NSW average of {count(world.adults_per_outlet)} adults per{" "}
            {spec.category}: about {adults} within reach.
          </>
        )}
        {!area && !world.catchment_from_owner && !world.competitors_from_owner && (
          <>
            This uses a typical {spec.category} in {words(spec.location)}, not your real area: {rivals} nearby and about {adults} within reach (
            {others + 1} {kind} × {count(world.adults_per_outlet)} adults, the NSW average).
          </>
        )}{" "}
        An even share of what they spend on this kind of food, at your opening hours, would be{" "}
        <strong className="font-semibold">{money(world.fair_share_weekly_sales)} a week</strong>.
        {world.break_even_weekly_sales ? (
          <>
            {" "}
            To cover your fixed costs you need <strong className="font-semibold">{money(world.break_even_weekly_sales)}</strong>.
          </>
        ) : (
          " Add weekly costs to see a break-even line."
        )}
      </p>
      <details className="mt-4 max-w-3xl">
        <summary className="link cursor-pointer font-semibold">See the {others} competitors</summary>
        <div className="mt-3 overflow-x-auto">
          <table className="w-full min-w-[34rem] text-left text-sm">
            <thead className="text-muted">
              <tr className="border-b border-rule">
                <th className="py-2 pr-4 font-medium">Place</th>
                <th className="py-2 pr-4 font-medium">Price</th>
                <th className="py-2 pr-4 font-medium">Quality</th>
                <th className="py-2 pr-4 font-medium">Hours</th>
                <th className="py-2 font-medium">Delivery</th>
              </tr>
            </thead>
            <tbody>
              {world.competitors.map((c) => (
                <tr key={c.name} className="border-b border-rule last:border-0">
                  <td className="py-2 pr-4">{c.name}</td>
                  <td className="py-2 pr-4">{c.price_index.toFixed(2)}×</td>
                  <td className="py-2 pr-4">{Math.round(c.quality * 100)}</td>
                  <td className="py-2 pr-4">{c.hours}</td>
                  <td className="py-2">{c.delivery ? "Yes" : "No"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="hint mt-2">Price is relative to a typical {spec.category} (1.00×). Quality is on a 0–100 scale; yours counts as {spec.quality === "excellent" ? 80 : spec.quality === "basic" ? 50 : 65}.</p>
        </div>
      </details>
      {area && <AreaMatch area={area} />}
      {area && world.competitors_estimated && (
        <p className="mt-3 max-w-2xl">
          Know how many there really are?{" "}
          <Link to={`/new?from=${businessId}`} className="link">
            Change a copy
          </Link>{" "}
          and enter the number.
        </p>
      )}
      {typical && (
        <p className="mt-3 max-w-2xl">
          Every sales figure scales with these numbers.{" "}
          <Link to={`/new?from=${businessId}`} className="link">
            Change a copy
          </Link>{" "}
          to enter your own population and competitors.
        </p>
      )}
      {world.calendar.public_holidays.length > 0 && (
        <p className="hint mt-3 max-w-2xl text-base">
          The next {world.calendar.weeks} weeks run from {shortDate(world.calendar.start)} and include{" "}
          {listWords(world.calendar.public_holidays.map((h) => h.name))}.
        </p>
      )}
    </section>
  );
}

/** How well the 2,000 residents could be reweighted to stand for the chosen suburbs. */
function AreaMatch({ area }: { area: NonNullable<WorldPreview["area"]> }) {
  const text = {
    good: "The 2,000 residents were reweighted to match these suburbs' ages, incomes, jobs, households and birthplaces, and they match closely.",
    fair: "The 2,000 residents were reweighted to match these suburbs' ages, incomes, jobs, households and birthplaces. They match, but fewer residents carry the result, so expect a wider range.",
    rough:
      "Few of the 2,000 residents resemble the people here, so they can only partly match these suburbs' mix (often an unusually large group born in one region, or many students). Treat the results as rough, or add neighbouring suburbs.",
  }[area.quality];
  return (
    <p className={`mt-3 max-w-2xl ${area.quality === "rough" ? "note-warn" : "text-muted"}`}>
      {text}
      {area.skipped.length > 0 && " The Census household table has almost nobody here (no private homes, as on a campus or in a nursing home), so it was left out."}
    </p>
  );
}

function RunSimulation({ businessId }: { businessId: string }) {
  const navigate = useNavigate();
  const options = useOptions();
  const impressions = useImpressionRuns(businessId);
  const start = useStartSimulation(businessId);
  const [runs, setRuns] = useState(10);
  const [weeks, setWeeks] = useState(12);
  const [startDate, setStartDate] = useState("");
  const [prices, setPrices] = useState(true);
  const finishedImpressions = impressions.data?.items.find((r) => r.status === "finished");
  const [useImpressions, setUseImpressions] = useState(true);
  const limits = options.data?.limits ?? { max_runs: 30, max_weeks: 26 };

  const submit = (e: FormEvent) => {
    e.preventDefault();
    start.mutate(
      { runs, weeks, start_date: startDate || null, price_response: prices, use_first_impressions: useImpressions && !!finishedImpressions },
      { onSuccess: (sim) => navigate(`/simulations/${sim.id}`) },
    );
  };

  return (
    <section aria-labelledby="run">
      <h2 id="run" className="wide text-2xl font-bold">
        Run a simulation
      </h2>
      <p className="mt-2 max-w-2xl text-muted">
        Each run plays out every day with different chance events. More runs give a steadier range, and take longer.
      </p>
      <form onSubmit={submit} className="mt-5 max-w-2xl space-y-5">
        <div className="grid gap-5 sm:grid-cols-3">
          <div>
            <label htmlFor="runs" className="label">
              Runs
            </label>
            <input id="runs" type="number" min={1} max={limits.max_runs} className="field" value={runs} onChange={(e) => setRuns(Math.max(1, Math.min(limits.max_runs, Number(e.target.value) || 1)))} />
          </div>
          <div>
            <label htmlFor="weeks" className="label">
              Weeks
            </label>
            <input id="weeks" type="number" min={1} max={limits.max_weeks} className="field" value={weeks} onChange={(e) => setWeeks(Math.max(1, Math.min(limits.max_weeks, Number(e.target.value) || 1)))} />
          </div>
          <div>
            <label htmlFor="start" className="label">
              Opening day
            </label>
            <input id="start" type="date" className="field" value={startDate} onChange={(e) => setStartDate(e.target.value)} aria-describedby="start-hint" />
            <p id="start-hint" className="hint mt-1">
              Empty means next Monday.
            </p>
          </div>
        </div>
        <div className="flex items-start gap-2">
          <input id="prices" type="checkbox" className="mt-1 h-4 w-4 accent-eucalypt" checked={prices} onChange={(e) => setPrices(e.target.checked)} aria-describedby="prices-hint" />
          <div>
            <label htmlFor="prices">Also try prices 20% lower to 20% higher</label>
            <p id="prices-hint" className="hint">
              Adds about five short runs per price.
            </p>
          </div>
        </div>
        <div className={`flex items-start gap-2 ${finishedImpressions ? "" : "text-muted"}`}>
          <input
            id="use-impressions"
            type="checkbox"
            className="mt-1 h-4 w-4 accent-eucalypt"
            checked={useImpressions && !!finishedImpressions}
            disabled={!finishedImpressions}
            onChange={(e) => setUseImpressions(e.target.checked)}
            aria-describedby="impressions-hint"
          />
          <div>
            <label htmlFor="use-impressions">Include a version with first impressions</label>
            <p id="impressions-hint" className="hint">
              {finishedImpressions
                ? `Uses the answers from ${dateTime(finishedImpressions.finished_at)}.`
                : "Ask residents for first impressions below to make this available."}
            </p>
          </div>
        </div>
        {start.isError && <ErrorNote error={start.error} title="The simulation could not be started" />}
        <button className="btn btn-primary" disabled={start.isPending}>
          {start.isPending ? "Starting" : "Run simulation"}
        </button>
      </form>
    </section>
  );
}

function status(sim: SimulationOut | ImpressionsOut): string {
  if (sim.status === "queued") return "Waiting to start";
  if (sim.status === "running") return `Running, ${Math.round(sim.progress * 100)}%`;
  if (sim.status === "failed") return "Failed";
  return "Finished";
}

function PastSimulations({ businessId }: { businessId: string }) {
  const sims = useSimulations(businessId);
  if (sims.isPending) return null;
  if (sims.isError) return <ErrorNote error={sims.error} title="Past simulations could not be loaded" />;
  if (!sims.data.items.length) return null;
  return (
    <section aria-labelledby="past">
      <h2 id="past" className="wide text-2xl font-bold">
        Past simulations
      </h2>
      <ul className="mt-4 divide-y divide-rule border-y border-rule">
        {sims.data.items.map((s) => {
          const p = s.params as { runs?: number; weeks?: number | null };
          return (
            <li key={s.id}>
              <Link to={`/simulations/${s.id}`} className="group flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-3">
                <span>
                  <span className="font-semibold group-hover:underline">{dateTime(s.created_at)}</span>
                  <span className="ml-3 text-muted">
                    {p.runs ?? 10} runs, {p.weeks ?? 12} weeks{s.impression_run_id ? ", with first impressions" : ""}
                  </span>
                </span>
                <span className={s.status === "failed" ? "font-semibold text-alert" : s.status === "finished" ? "text-eucalypt" : "text-muted"}>
                  {status(s)}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function appealWords(a: number): string {
  if (a >= 0.5) return "a clear pull";
  if (a >= 0.15) return "a small pull";
  if (a > -0.15) return "no clear effect";
  if (a > -0.5) return "a small push away";
  return "a clear push away";
}

function Impressions({ businessId }: { businessId: string }) {
  const runs = useImpressionRuns(businessId);
  const start = useStartImpressions(businessId);
  const [sample, setSample] = useState(20);
  const latest = runs.data?.items[0];
  const active = latest && (latest.status === "queued" || latest.status === "running");
  const summary = latest?.summary as unknown as FirstImpressions | undefined;

  return (
    <section aria-labelledby="impressions">
      <h2 id="impressions" className="wide text-2xl font-bold">
        First impressions
      </h2>
      <p className="mt-2 max-w-2xl text-muted">
        A language model reads your name, description and menu as each of a sample of residents, next to a plain stand-in with the same
        menu. How often they pick yours becomes a second version of the results. It tends to be more generous than real people, so the
        truth is likely between the two versions.
      </p>

      {latest && (
        <div className="mt-5 max-w-2xl">
          {active && <ProgressBar value={latest.progress} label={capitalise(latest.message || "asking residents")} />}
          {latest.status === "failed" && (
            <ErrorNote
              error={new ApiError(0, latest.error ?? "The language model did not answer.", ["First impressions need a language model: Ollama running with llama3.2:3b where the API can reach it, or BIZSIM_LLM_PROVIDER=anthropic with an API key."])}
              title="Asking residents failed"
            />
          )}
          {latest.status === "finished" && summary && (
            <p className="text-lg">
              Of {summary.agents} residents, <strong className="font-semibold">{Math.round(summary.chose_real_business_pct)}%</strong> picked yours and <strong className="font-semibold">{Math.round(summary.chose_stand_in_pct)}%</strong> the stand-in. That
              reads as {appealWords(summary.concept_appeal)} ({summary.concept_appeal >= 0 ? "+" : ""}
              {summary.concept_appeal.toFixed(2)}, likely between {summary.concept_appeal_low.toFixed(2)} and {summary.concept_appeal_high.toFixed(2)}).
            </p>
          )}
          {latest.status === "finished" && latest.model && <p className="hint mt-1">Answered by {latest.model}.</p>}
        </div>
      )}

      <form
        className="mt-5 flex flex-wrap items-end gap-3"
        onSubmit={(e) => {
          e.preventDefault();
          start.mutate(sample);
        }}
      >
        <div>
          <label htmlFor="sample" className="label">
            Residents to ask
          </label>
          <select id="sample" className="field w-32" value={sample} onChange={(e) => setSample(Number(e.target.value))}>
            {[20, 40, 60, 100].map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </div>
        <button className="btn btn-quiet" disabled={start.isPending || !!active}>
          {active ? "Asking residents" : latest?.status === "finished" ? `Ask ${sample} again` : `Ask ${sample} residents`}
        </button>
      </form>
      <p className="hint mt-2">Takes a few minutes with a local model: about 4 questions per resident.</p>
      {start.isError && (
        <div className="mt-3">
          <ErrorNote error={start.error} title="Could not start asking residents" />
        </div>
      )}
    </section>
  );
}

function Entered({ spec, places }: { spec: BusinessSpec; places?: string[] }) {
  const m = spec.marketing ?? {};
  const costs = Object.entries(spec.fixed_costs_weekly ?? {});
  const marketing = [
    m.launch_weeks ? `${m.launch_weeks} weeks of launch marketing` : "",
    m.flyers ? `${count(m.flyers)} flyers` : "",
    m.social_media_weekly ? `${money(m.social_media_weekly)} a week on social media` : "",
    m.opening_discount_pct ? `${m.opening_discount_pct}% off at opening` : "",
  ].filter(Boolean);
  const rows: [string, string][] = [
    ["Average spend", money(spec.average_spend_per_person, true)],
    ["Quality", capitalise(spec.quality ?? "good")],
    ["Ways to buy", capitalise(listWords((spec.channels ?? []).map(words)))],
    ["Features", spec.features?.length ? capitalise(listWords(spec.features.map(words))) : "None listed"],
    ["Marketing", marketing.length ? capitalise(listWords(marketing)) : "None"],
  ];
  if (costs.length) rows.push(["Weekly costs", costs.map(([k, v]) => `${capitalise(k)} ${money(v)}`).join(", ")]);
  const own = [
    spec.catchment_adults ? `${count(spec.catchment_adults)} adults` : "",
    spec.competitors_nearby !== undefined && spec.competitors_nearby !== null ? `${spec.competitors_nearby} competitors` : "",
  ].filter(Boolean);
  if (spec.suburbs?.length) rows.push(["Suburbs", places?.length ? listWords(places) : `${spec.suburbs.length} chosen`]);
  rows.push(["Your area", own.length ? own.join(", ") : spec.suburbs?.length ? "From the Census for your suburbs" : "Not given (typical area used)"]);
  return (
    <div>
      <h3 className="wide font-bold">What you entered</h3>
      <dl className="mt-2 space-y-2">
        {rows.map(([k, v]) => (
          <div key={k}>
            <dt className="text-sm text-muted">{k}</dt>
            <dd>{v}</dd>
          </div>
        ))}
        {spec.menu && Object.keys(spec.menu).length > 0 && (
          <div>
            <dt className="text-sm text-muted">Menu</dt>
            <dd>
              <ul>
                {Object.entries(spec.menu).map(([item, price]) => (
                  <li key={item} className="flex justify-between gap-3">
                    <span>{capitalise(item)}</span>
                    <span>{money(price, true)}</span>
                  </li>
                ))}
              </ul>
            </dd>
          </div>
        )}
      </dl>
    </div>
  );
}
