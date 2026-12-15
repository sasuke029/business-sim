import { Link } from "react-router";
import { Underline } from "./drawing";
import { Street } from "./Street";
import { Container, stagger } from "./ui";

const LEAD = ["Test", "a", "food", "business", "on", "2,000", "NSW", "residents", "before", "you", "sign"];
const TAIL = ["the", "lease"];

export function Hero() {
  return (
    <section aria-labelledby="hero-title">
      <Container className="grid gap-8 pb-10 pt-10 sm:pt-12 lg:grid-cols-[minmax(0,1.35fr)_minmax(0,1fr)] lg:items-end lg:gap-16 lg:pb-12">
        <h1 id="hero-title" className="wide text-[clamp(2.3rem,5.4vw,3.55rem)] font-semibold leading-[1.08] tracking-tight">
          {LEAD.map((w, i) => (
            <span key={i}>
              <span className="word" style={stagger(i)}>
                {w}
              </span>{" "}
            </span>
          ))}
          <span className="relative inline-block whitespace-nowrap">
            {TAIL.map((w, i) => (
              <span key={i}>
                <span className="word" style={stagger(LEAD.length + i)}>
                  {w}
                </span>
                {i < TAIL.length - 1 ? " " : ""}
              </span>
            ))}
            <span className="pen-now absolute -bottom-2 left-0 right-0 block h-3" style={{ ["--d" as string]: "750ms" }}>
              <Underline className="h-full w-full" />
            </span>
          </span>
        </h1>
        <div>
          <p className="rise font-serif text-xl leading-[1.6] text-muted" style={{ ["--d" as string]: "450ms" }}>
            Every resident is built from the 2021 Census, with a job, a household, a budget and a life story. Describe your shop, pick your suburbs and
            watch 12 weeks of them deciding whether to come in.
          </p>
          <div className="rise mt-7 flex flex-wrap items-center gap-x-6 gap-y-4" style={{ ["--d" as string]: "550ms" }}>
            <Link to="/signup" className="btn btn-primary">
              Test your shop
            </Link>
            <a href="#demo" className="link font-semibold">
              Watch the 12 weeks
            </a>
          </div>
        </div>
      </Container>
      <div className="rise" style={{ ["--d" as string]: "200ms" }}>
        <Street />
      </div>
      <Container>
        <p className="py-4 text-sm text-muted">
          The example shop's day, drawn. It opens at 4 pm, so lunch goes elsewhere. Their reasons are the top ones from its simulation. Free during the
          beta.
        </p>
      </Container>
    </section>
  );
}
