import { Arrow, Ring, Tally } from "./drawing";
import { Container, SectionHead, stagger } from "./ui";

/* Figures from docs/validation_report.md and the example run's reasons.csv. */

/** The example's reasons for going elsewhere, scaled to "out of every 20 people". */
const TALLY: [string, number][] = [
  ["It was closed when they wanted to eat", 7],
  ["Hadn't heard of it", 6],
  ["Not a fan of pizza", 3],
  ["Expected better food elsewhere", 2],
  ["Another place was better value", 1],
  ["Stuck with their regular place", 1],
];

/* Match quality from src/population/reweight.py for each suburb on its own (checked Dec 2026). */
const SUBURBS: { name: string; note: string; rough?: boolean }[] = [
  { name: "Hurstville", note: "fair match" },
  { name: "Dubbo", note: "good match" },
  { name: "Newtown", note: "good match" },
  { name: "Cabramatta", note: "rough match, flagged", rough: true },
  { name: "Penrith", note: "good match" },
  { name: "Wollongong", note: "good match" },
];

function Suburbs() {
  return (
    <div className="reveal" style={stagger(0)}>
      <h3 className="wide text-2xl font-semibold">Pick the suburbs your customers live in</h3>
      <p className="mt-3 max-w-[34rem] text-muted">
        Any of 4,170 NSW suburbs. The residents are reweighted to match those suburbs' Census counts, so a shop in Hurstville and one in Dubbo are
        tested on different crowds. If a suburb is too unusual to match closely, the app says so.
      </p>
      <ul className="mt-6 flex flex-wrap gap-x-7 gap-y-4" aria-label="Example suburbs and how closely they match">
        {SUBURBS.map((s) => (
          <li key={s.name} className="relative">
            <span className={`wide text-lg font-semibold ${s.rough ? "text-alert" : ""}`}>{s.name}</span>
            <span className="block text-sm text-muted">{s.note}</span>
            {s.rough && <Ring className="pointer-events-none absolute -left-4 -top-2 h-[4.2rem] w-[calc(100%+2rem)]" />}
          </li>
        ))}
      </ul>
    </div>
  );
}

function PersonaCard() {
  return (
    <figure className="reveal relative mx-auto w-full max-w-[24rem] rotate-[1.5deg]" style={stagger(1)}>
      <span className="tape -left-5 -top-2 -rotate-[28deg]" aria-hidden="true" />
      <span className="tape -right-5 -top-2 rotate-[24deg]" aria-hidden="true" />
      <div className="index-card px-6 pb-6 pt-5">
        <p className="wide text-xl font-semibold">Salote</p>
        <p className="text-sm text-[#5a6b68]">Customer service officer · two children · moderate budget</p>
        <blockquote className="mt-5 font-serif text-[1.0625rem] leading-[28px]">
          When she's tired, she often orders takeaway or eats out from familiar spots nearby. She occasionally treats the family to a special meal,
          usually through food delivery apps that offer discounts.
        </blockquote>
      </div>
      <figcaption className="mt-4 text-center text-sm text-muted">One of the 2,000 persona cards. Select anyone in your results to read theirs.</figcaption>
    </figure>
  );
}

function Tallies() {
  return (
    <div className="reveal" style={stagger(0)}>
      <h3 className="wide text-2xl font-semibold">Hear why people went elsewhere</h3>
      <p className="mt-3 max-w-[34rem] text-muted">
        For the example pizza shop, open 4 pm to 10 pm, the biggest loss wasn't the food. It was the hours. Out of every 20 residents who wanted
        takeaway and went somewhere else:
      </p>
      <table className="mt-6 w-full max-w-[36rem]">
        <caption className="sr-only">Reasons residents gave for going elsewhere, out of every 20</caption>
        <tbody>
          {TALLY.map(([reason, n]) => (
            <tr key={reason} className="border-t border-rule">
              <td className="w-[8.5rem] py-2 align-middle text-ink">
                <Tally count={n} color="var(--color-ink)" />
              </td>
              <th scope="row" className="py-2 pl-3 text-left font-normal">
                <span className="wide mr-2 font-semibold tabular-nums">{n}</span>
                {reason}
              </th>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function PriceTags() {
  return (
    <div className="reveal" style={stagger(1)}>
      <h3 className="wide text-2xl font-semibold">Change one thing and run it again</h3>
      <p className="mt-3 max-w-[30rem] text-muted">
        Saved businesses never change, so you compare versions instead of guessing. Each of these moved the example the way you'd expect.
      </p>
      <div className="mt-8 flex flex-wrap items-center gap-x-3 gap-y-4">
        <div className="tag -rotate-6 px-5 py-3 text-center" aria-label="Before: $18 a head">
          <span className="block text-sm">a head</span>
          <span className="wide text-3xl font-semibold tabular-nums">$18</span>
        </div>
        <Arrow className="h-10 w-16 shrink-0 text-ink sm:h-12 sm:w-24" color="currentColor" />
        <div className="tag rotate-3 px-5 py-3 text-center" aria-label="After: $26 a head">
          <span className="block text-sm">a head</span>
          <span className="wide text-3xl font-semibold tabular-nums">$26</span>
        </div>
        <span className="ml-2 max-w-[7rem] text-sm font-semibold">fewer visits</span>
      </div>
      <ul className="mt-8 space-y-2">
        {[
          ["Open at 11 am instead of 4 pm", "more visits"],
          ["Stop serving halal", "loses over 30% of halal-seeking customers"],
          ["Skip flyers and delivery apps", "fewer people hear of you"],
        ].map(([change, effect]) => (
          <li key={change} className="flex flex-wrap gap-x-2 border-t border-rule pt-2">
            <span className="font-semibold">{change}:</span>
            <span className="text-muted">{effect}</span>
          </li>
        ))}
      </ul>
      <p className="mt-4 text-sm text-muted">A difference of 5% or more between two versions is bigger than run-to-run noise.</p>
    </div>
  );
}

export function Features() {
  return (
    <section aria-labelledby="features-title" className="overflow-x-clip border-t-2 border-ink bg-surface py-16 sm:py-24">
      <Container>
        <SectionHead
          id="features-title"
          title="More than a yes or no"
          lead="A spreadsheet tells you what you need to sell. This shows you who would come in, who wouldn't, and what would change their mind."
        />
        <div className="mt-14 grid gap-16 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)] lg:items-center lg:gap-20 [&>*]:min-w-0">
          <Suburbs />
          <PersonaCard />
        </div>
        <div className="mt-20 grid gap-16 lg:grid-cols-2 lg:gap-20 [&>*]:min-w-0">
          <Tallies />
          <PriceTags />
        </div>
      </Container>
    </section>
  );
}
