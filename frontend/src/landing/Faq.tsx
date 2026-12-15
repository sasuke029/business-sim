import { Container, SectionHead, stagger } from "./ui";

/* Answers drawn from docs/validation_report.md and the README. All visible: no accordion to open. */
const QUESTIONS: [string, string][] = [
  [
    "Is this a revenue forecast?",
    "No. Absolute sales depend on how good you say your food is and on market-size data, so treat the dollar figures as rough. What it does well is compare versions of the same business: a different price, longer hours, halal or not, another suburb. A difference of 5% or more between two versions is bigger than the simulation's own noise.",
  ],
  [
    "Who are the 2,000 residents?",
    "Synthetic people fitted to the 2021 Census for NSW: age, sex, income, work, their place in the household and country of birth. Their spending comes from the ABS Household Expenditure Survey, brought up to today's prices. Each has a persona card written by a small language model running locally.",
  ],
  [
    "What kinds of business can I test?",
    "Cafes, takeaways and restaurants anywhere in NSW, with cuisines from pizza and Thai to Nepalese and Korean. You set the prices, hours, menu, dietary options, delivery apps, launch marketing and weekly costs.",
  ],
  [
    "What if my suburb is unusual?",
    "The app tells you. Nine suburbs with 1,000 or more adults, such as Cabramatta and Haymarket, can only be matched roughly, and they're flagged on the business page and in the results. Choosing neighbouring suburbs together usually helps.",
  ],
  [
    "How sure are the results?",
    "One run can differ from the typical result by 6 to 8%, which is why every simulation runs 10 times and shows the range. The middle of those 10 runs moves only 2 to 4%. The weak spot is cuisine popularity: tested against Uber Eats rankings, burgers, pizza and Mexican came out in the right order, but Mexican placed lower than it should.",
  ],
  [
    "How long does a simulation take?",
    "About 20 to 35 seconds for 10 runs and the price test. It runs in the background with live progress, so you can leave the page and come back.",
  ],
];

export function Faq() {
  return (
    <section aria-labelledby="faq" className="scroll-mt-20 border-t-2 border-ink bg-surface py-16 sm:py-24">
      <Container>
        <SectionHead id="faq" title="Questions a careful owner would ask" />
        <dl className="mt-12 grid gap-x-16 gap-y-10 md:grid-cols-2">
          {QUESTIONS.map(([q, a], i) => (
            <div key={q} className="reveal" style={stagger(i % 2)}>
              <dt className="wide text-lg font-semibold">{q}</dt>
              <dd className="mt-2 max-w-[60ch] font-serif text-[1.0625rem] leading-[1.6] text-muted">{a}</dd>
            </div>
          ))}
        </dl>
      </Container>
    </section>
  );
}
