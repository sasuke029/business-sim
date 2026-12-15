import { Link } from "react-router";
import { INK, Tick } from "./drawing";
import { Container, SectionHead, stagger } from "./ui";

/* Limits from src/api/settings.py (daily_simulations, max_runs, max_weeks). */
const INCLUDED = [
  "Up to 20 simulations a day",
  "Any of 4,170 NSW suburbs",
  "Up to 30 runs and 26 weeks",
  "Five prices, first impressions and residents' reasons",
];

/** Pricing, written on the A-frame chalkboard you'd find outside a café. */
export function Pricing() {
  return (
    <section aria-labelledby="pricing" className="scroll-mt-20 border-t-2 border-ink py-16 sm:py-24">
      <Container className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_minmax(0,27rem)] lg:items-center lg:gap-20">
        <div>
          <SectionHead
            id="pricing"
            title="Free while it's in beta"
            lead="business-sim is new and still being checked against the real world. While that's happening, everything is free. All it needs from you is an email address, for your confirmation link and password resets."
          />
          <div className="reveal mt-8" style={stagger(2)}>
            <Link to="/signup" className="btn btn-primary">
              Create a free account
            </Link>
          </div>
        </div>

        <figure className="reveal mx-auto w-full max-w-[25rem]" style={stagger(1)}>
          <div className="chalkboard -rotate-1 px-7 pb-8 pt-6">
            <p className="chalk wide text-center text-lg font-semibold">Today's special</p>
            <p className="chalk mt-2 text-center font-serif text-[2.2rem] leading-tight">Everything</p>
            <p className="chalk wide mt-1 text-center text-[3.4rem] font-semibold leading-none tabular-nums">$0</p>
            <p className="chalk mt-1 text-center text-sm">while we're in beta</p>
            <ul className="mt-6 space-y-2">
              {INCLUDED.map((item) => (
                <li key={item} className="chalk flex gap-3">
                  <Tick className="mt-0.5 h-5 w-5 shrink-0" color="#ecebe2" />
                  <span>{item}</span>
                </li>
              ))}
            </ul>
          </div>
          {/* the A-frame's legs */}
          <svg viewBox="0 0 400 40" className="-mt-1 h-auto w-full" aria-hidden="true">
            <path d="M70 0 L46 38 M330 0 L354 38" stroke="#8a6a48" strokeWidth={12} strokeLinecap="round" />
            <path d="M70 0 L46 38 M330 0 L354 38" stroke={INK} strokeWidth={2} strokeLinecap="round" opacity={0.35} />
          </svg>
          <figcaption className="sr-only">Beta plan: everything for $0. {INCLUDED.join(". ")}.</figcaption>
        </figure>
      </Container>
    </section>
  );
}
