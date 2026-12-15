import { Link, useParams } from "react-router";
import { ApiError } from "../api/client";
import { useBusiness, useReport, useSimulation, useSuburbsByCode } from "../api/hooks";
import type { BusinessSpec } from "../api/types";
import { ErrorNote, Loading, ProgressBar } from "../components/Feedback";
import { capitalise, dateTime, describeBusiness } from "../lib/format";
import { Results } from "../results/Results";
import { NotFoundPage } from "./NotFoundPage";

export function SimulationPage() {
  const { simulationId } = useParams();
  const sim = useSimulation(simulationId);
  const business = useBusiness(sim.data?.business_id);
  const report = useReport(sim.data);
  const places = useSuburbsByCode((business.data?.spec as { suburbs?: string[] } | undefined)?.suburbs).data?.map((s) => s.name);

  if (sim.isPending) return <Loading label="Loading the simulation" />;
  if (sim.isError) {
    if (sim.error instanceof ApiError && (sim.error.status === 404 || sim.error.status === 422)) return <NotFoundPage what="simulation" />;
    return <ErrorNote error={sim.error} title="The simulation could not be loaded" />;
  }
  const s = sim.data;
  const spec = business.data?.spec as unknown as BusinessSpec | undefined;
  const params = s.params as { runs?: number; weeks?: number | null };
  const weeks = report.data?.scenarios["rules only"]?.weekly.length ?? params.weeks ?? 12;

  return (
    <div>
      {business.data && (
        <Link to={`/businesses/${business.data.id}`} className="link text-sm">
          {business.data.name}
        </Link>
      )}
      <h1 className="wide mt-2 text-[clamp(2rem,5vw,3rem)] font-bold leading-[1.05] tracking-tight">{business.data?.name ?? "Simulation"}</h1>
      {spec && (
        <p className="mt-2 text-lg text-muted">
          {describeBusiness(spec, undefined, places)}, {weeks} weeks and {params.runs ?? 10} runs, started {dateTime(s.created_at)}.
        </p>
      )}

      <div className="mt-10">
        {(s.status === "queued" || s.status === "running") && (
          <div className="max-w-xl">
            <ProgressBar value={s.progress} label={s.status === "queued" ? "Waiting for a free worker" : capitalise(s.message || "running")} />
            <p className="hint mt-3">
              You can leave this page. The simulation keeps running, and it's listed on the business page when it's done.
            </p>
          </div>
        )}
        {s.status === "failed" && (
          <div className="max-w-2xl">
            <ErrorNote error={new ApiError(0, s.error ?? "The worker stopped without saying why.")} title="This simulation failed" />
            {business.data && (
              <Link to={`/businesses/${business.data.id}`} className="btn btn-quiet mt-6">
                Back to the business to try again
              </Link>
            )}
          </div>
        )}
        {s.status === "finished" && report.isPending && <Loading label="Loading the results" />}
        {report.isError && <ErrorNote error={report.error} title="The results could not be loaded" />}
        {s.status === "finished" && report.data && spec && <Results sim={s} report={report.data} spec={spec} />}
      </div>
    </div>
  );
}
