import { Container, SectionHead, stagger } from "./ui";

const LINES: [string, string][] = [
  ["Residents, fitted to the Census", "2,000"],
  ["NSW suburbs to choose from", "4,170"],
  ["Largest gap from any Census table", "1.12 pts"],
  ["Runs in every simulation", "10"],
  ["Weeks simulated", "12"],
];

const SOURCES = [
  "ABS 2021 Census (age, sex, income, work, household, country of birth)",
  "ABS Household Expenditure Survey 2015-16",
  "ABS Consumer Price Index, to bring spending to today's prices",
  "Roy Morgan cuisine preferences",
  "Checked against Uber Eats order rankings",
];

/** Social proof without customers: what the residents are made of, printed like a till docket. */
export function Proof() {
  return (
    <section aria-labelledby="proof-title" className="border-t-2 border-ink py-16 sm:py-24">
      <Container className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,25rem)] lg:items-start lg:gap-20">
        <div>
          <SectionHead
            id="proof-title"
            title="Built on public data you can check"
            lead="Nothing about the residents is made up by hand. Who they are comes from the Census. What they spend comes from the ABS spending survey, brought up to today's prices. Every assumption the simulation makes is listed with its source in your results."
          />
          <p className="reveal mt-6 max-w-[42rem] text-muted" style={stagger(2)}>
            The match is close: every Census table the residents were fitted to is within 1.12 percentage points, and for 1,125 of the 1,183 NSW suburbs
            with 1,000 or more adults the suburb version matches closely too. The nine that don't are flagged.
          </p>
        </div>

        <div className="reveal mx-auto w-full max-w-[25rem]" style={stagger(1)}>
          {/* the till's slot */}
          <div className="relative z-10 h-3 rounded-full bg-ink" aria-hidden="true" />
          <div className="-mt-1.5 overflow-hidden px-3 pt-1.5">
            <div className="docket-feed">
              <div className="docket -rotate-1 px-6 pt-6 shadow-[0_2px_0_rgb(31_42_40/0.08)]">
                <p className="text-center text-lg font-semibold">business-sim</p>
                <p className="text-center text-sm">Docket 2021 · residents of NSW</p>
                <p className="mt-4 border-t-2 border-dashed border-[#1f2a28]/40" aria-hidden="true" />
                <dl className="mt-3 space-y-2 text-[0.9375rem]">
                  {LINES.map(([label, value]) => (
                    <div key={label} className="flex items-baseline gap-2">
                      <dt>{label}</dt>
                      <span className="mb-1 flex-1 border-b-2 border-dotted border-[#1f2a28]/35" aria-hidden="true" />
                      <dd className="font-semibold tabular-nums">{value}</dd>
                    </div>
                  ))}
                </dl>
                <p className="mt-4 border-t-2 border-dashed border-[#1f2a28]/40" aria-hidden="true" />
                <p className="mt-3 text-sm font-semibold">Made from</p>
                <ul className="mt-1 space-y-1 text-sm">
                  {SOURCES.map((s) => (
                    <li key={s}>{s}</li>
                  ))}
                </ul>
                <p className="mt-4 border-t-2 border-dashed border-[#1f2a28]/40" aria-hidden="true" />
                <div className="mt-3 flex items-baseline justify-between text-lg font-semibold">
                  <span>Total during the beta</span>
                  <span className="tabular-nums">$0.00</span>
                </div>
                <p className="mt-4 text-center text-sm">Thanks, come again</p>
              </div>
            </div>
          </div>
        </div>
      </Container>
    </section>
  );
}
