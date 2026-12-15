import { useState } from "react";
import { Link } from "react-router";
import { useMe } from "../api/auth";
import { useBusinesses, useOptions } from "../api/hooks";
import type { BusinessSpec } from "../api/types";
import { ErrorNote, Loading } from "../components/Feedback";
import { dateTime, describeBusiness } from "../lib/format";

function Examples({ examples }: { examples: Record<string, BusinessSpec> }) {
  return (
    <ul className="mt-4 divide-y divide-rule border-y border-rule">
      {Object.entries(examples).map(([key, spec]) => (
        <li key={key}>
          <Link to={`/new?example=${key}`} className="group flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 py-4">
            <span>
              <span className="wide font-bold group-hover:underline">{spec.name}</span>
              <span className="ml-3 text-muted">{describeBusiness(spec)}</span>
            </span>
            <span className="text-sm font-semibold text-eucalypt">Start from this example</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function HomePage() {
  const me = useMe();
  const [scope, setScope] = useState<"mine" | "all">("mine");
  const businesses = useBusinesses(scope);
  const options = useOptions();
  const items = businesses.data?.items ?? [];

  return (
    <>
      <section className="max-w-3xl">
        <h1 className="wide text-[clamp(2rem,5vw,3rem)] font-bold leading-[1.05] tracking-tight">
          Test a food business on 2,000 NSW residents before you open it
        </h1>
        <p className="mt-5 max-w-2xl text-lg text-muted">
          Describe your shop, its prices and its hours. Synthetic locals built from Census data decide, day by day for 12 weeks, whether to
          buy from you or from somewhere else. You see who came, who didn't, and why.
        </p>
      </section>

      <section className="mt-14" aria-labelledby="yours">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <h2 id="yours" className="wide text-2xl font-bold">
            Your businesses
          </h2>
          <div className="flex flex-wrap items-center gap-5">
            {me.data?.is_admin && (
              <div className="inline-flex rounded-md bg-eucalypt-tint p-1" role="group" aria-label="Whose businesses">
                {(["mine", "all"] as const).map((s) => (
                  <button
                    key={s}
                    className={`rounded px-3 py-1 ${scope === s ? "bg-surface font-semibold shadow-sm" : "text-eucalypt-dark"}`}
                    aria-pressed={scope === s}
                    onClick={() => setScope(s)}
                  >
                    {s === "mine" ? "Yours" : "Everyone's"}
                  </button>
                ))}
              </div>
            )}
            {items.length > 0 && (
              <Link to="/new" className="link">
                Add another business
              </Link>
            )}
          </div>
        </div>
        {businesses.isPending && <Loading label="Loading your businesses" />}
        {businesses.isError && (
          <div className="mt-4">
            <ErrorNote error={businesses.error} title="Your businesses could not be loaded" />
          </div>
        )}
        {businesses.isSuccess && items.length === 0 && (
          <p className="mt-3 max-w-2xl text-muted">You haven't added a business yet. Start from one of the examples below, or from a blank form.</p>
        )}
        {items.length > 0 && (
          <ul className="mt-4 divide-y divide-rule border-y border-rule">
            {items.map((b) => {
              const spec = b.spec as unknown as BusinessSpec;
              return (
                <li key={b.id}>
                  <Link to={`/businesses/${b.id}`} className="group grid gap-1 py-5 sm:grid-cols-[1fr_auto] sm:items-baseline sm:gap-6">
                    <span>
                      <span className="wide block text-xl font-bold group-hover:underline">{b.name}</span>
                      <span className="text-muted">{describeBusiness(spec)}</span>
                    </span>
                    <span className="text-sm text-muted">
                      {b.owner && scope === "all" ? `${b.owner.name}, ` : ""}added {dateTime(b.created_at)}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section className="mt-14" aria-labelledby="examples">
        <h2 id="examples" className="wide text-2xl font-bold">
          {items.length ? "Or start from an example" : "Examples"}
        </h2>
        <p className="mt-2 max-w-2xl text-muted">Each one fills in the form so you can change what's different about yours.</p>
        {options.data && <Examples examples={options.data.examples} />}
        {options.isError && (
          <div className="mt-4">
            <ErrorNote error={options.error} title="The examples could not be loaded" />
          </div>
        )}
        <Link to="/new" className="btn btn-quiet mt-6">
          Start with a blank form
        </Link>
      </section>
    </>
  );
}
