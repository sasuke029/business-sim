import { Figure } from "./drawing";
import { Container, SectionHead, stagger } from "./ui";

/* Verbatim from outputs/impressions/takeaway_pizza-904802eb-q2/quotes.json (the example pizza shop). */
const QUOTES = [
  {
    name: "Stuart",
    reason: "expected better food elsewhere",
    look: 7,
    quote:
      "To be fair, we were expecting something a bit more special from Slice of Heaven, but the Thai takeaway was still pretty good, especially considering they've got all them family deals and vegetarian options on the apps.",
  },
  {
    name: "Jodie",
    reason: "stuck with her regular place",
    look: 2,
    quote:
      "We just love the food so much at our usual takeaway place, I'm not sure it's worth trying somewhere new when we've got a family deal that works for us.",
  },
  {
    name: "Trang",
    reason: "doesn't like that cuisine",
    look: 1,
    quote: "To be honest, I've just never been a fan of pizza, you know? There's something about the texture and taste that just doesn't agree with me.",
  },
];

/** Testimonials, honestly: simulated residents explaining a decision, labelled as such. */
export function Voices() {
  return (
    <section aria-labelledby="voices-title" className="border-t-2 border-ink bg-surface py-16 sm:py-24">
      <Container>
        <SectionHead
          id="voices-title"
          title="Overheard on the footpath"
          lead="These people are simulated. Once the simulation has decided what a resident did, a language model writes why, in their voice, from their persona card. Read them to understand the numbers, not as reviews."
        />
        <div className="mt-12 grid gap-12 md:grid-cols-3 md:items-end md:gap-8">
          {QUOTES.map((q, i) => (
            <figure key={q.name} className={`reveal ${i === 1 ? "md:mb-10" : ""}`} style={stagger(i)}>
              <blockquote className="speech px-5 py-4 font-serif text-[1.0625rem] leading-[1.6]">{q.quote}</blockquote>
              <figcaption className="mt-5 flex items-end gap-3">
                <svg viewBox="-16 -60 32 62" className="h-14 w-8 shrink-0" aria-hidden="true">
                  <Figure look={q.look} />
                </svg>
                <span className="pb-1 text-sm">
                  <span className="font-semibold">{q.name}</span>
                  <span className="text-muted">, {q.reason}</span>
                </span>
              </figcaption>
            </figure>
          ))}
        </div>
      </Container>
    </section>
  );
}
