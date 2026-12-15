import { Figure, INK } from "./drawing";
import { Container, SectionHead, stagger } from "./ui";

/* Three drawn panels, like a strip in a newspaper. Each drawing is plain SVG with ink lines. */

function FormDrawing() {
  return (
    <svg viewBox="0 0 240 150" className="h-auto w-full" aria-hidden="true">
      <g stroke={INK} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round">
        <rect x={62} y={14} width={116} height={128} rx={6} fill="#f3eee4" />
        <rect x={96} y={6} width={48} height={16} rx={4} fill="#8a6a48" />
        <text x={120} y={44} textAnchor="middle" stroke="none" fill={INK} fontFamily="Archivo Variable, sans-serif" fontWeight={600} fontSize={11}>
          Your shop
        </text>
        {[58, 78, 98, 118].map((y, i) => (
          <g key={y}>
            <line x1={76} y1={y} x2={100} y2={y} strokeWidth={1.5} />
            <line x1={106} y1={y} x2={[160, 148, 164, 140][i]} y2={y} stroke="#2f5d8f" strokeWidth={2.5} />
          </g>
        ))}
        <path d="M168 132 L198 60 L208 64 L178 136 Z" fill="#d6a23a" />
        <path d="M168 132 L172 142 L178 136" fill="#f1d2b6" />
      </g>
    </svg>
  );
}

function StreetDrawing() {
  return (
    <svg viewBox="0 0 240 150" className="h-auto w-full" aria-hidden="true">
      <g stroke={INK} strokeWidth={2} strokeLinejoin="round">
        <rect x={10} y={46} width={66} height={76} fill="#d99a76" />
        <rect x={82} y={30} width={78} height={92} fill="#f3eee4" />
        <rect x={166} y={52} width={64} height={70} fill="#a9c0b8" />
        <polygon points="84,70 158,70 162,80 80,80" fill="url(#mini-awning)" />
        <rect x={88} y={54} width={66} height={12} fill="#193f37" />
        <rect x={130} y={88} width={20} height={34} fill="#193f37" />
        <rect x={0} y={122} width={240} height={18} fill="#ddd6c8" />
      </g>
      <defs>
        <pattern id="mini-awning" width="12" height="10" patternUnits="userSpaceOnUse">
          <rect width="6" height="10" fill="#24564c" />
          <rect x="6" width="6" height="10" fill="#f3eee4" />
        </pattern>
      </defs>
      <g transform="translate(40,134) scale(0.6)">
        <Figure look={0} />
      </g>
      <g transform="translate(140,134) scale(0.6)">
        <Figure look={4} />
      </g>
      <g transform="translate(196,134) scale(0.6)">
        <Figure look={2} />
      </g>
    </svg>
  );
}

function ResultsDrawing() {
  const bars = [22, 34, 44, 60, 72, 84];
  return (
    <svg viewBox="0 0 240 150" className="h-auto w-full" aria-hidden="true">
      <g stroke={INK} strokeWidth={2} strokeLinejoin="round">
        <rect x={36} y={10} width={168} height={132} rx={4} fill="#fffdf7" />
        {bars.map((h, i) => (
          <rect key={i} x={56 + i * 22} y={124 - h} width={14} height={h} fill="#257de0" strokeWidth={1.5} />
        ))}
        <line x1={48} y1={124} x2={192} y2={124} />
        <line x1={48} y1={78} x2={192} y2={78} strokeDasharray="5 4" stroke="#8f2f24" />
        <text x={52} y={72} textAnchor="start" stroke="none" fill="#8f2f24" fontFamily="Archivo Variable, sans-serif" fontWeight={600} fontSize={10}>
          break-even
        </text>
      </g>
    </svg>
  );
}

const PANELS = [
  {
    title: "Describe your shop",
    text: "Cuisine, prices, opening hours, halal or vegetarian options, delivery apps, launch marketing and weekly costs. Start from the example or a blank form.",
    Drawing: FormDrawing,
    tilt: "-rotate-[0.6deg]",
  },
  {
    title: "Let the street run",
    text: "Nearby residents get hungry, hear about you or don't, weigh you up against the places around them and tell each other. Then it all happens nine more times with different luck.",
    Drawing: StreetDrawing,
    tilt: "rotate-[0.5deg]",
  },
  {
    title: "Read who came and why",
    text: "Sales against break-even, which kinds of people bought, why the others went elsewhere, and what five different prices would have done.",
    Drawing: ResultsDrawing,
    tilt: "-rotate-[0.3deg]",
  },
];

export function HowItWorks() {
  return (
    <section aria-labelledby="how" className="scroll-mt-20 border-t-2 border-ink py-16 sm:py-24">
      <Container>
        <SectionHead id="how" title="How it works" lead="Three steps. The middle one is the computer's, and ten runs take about half a minute." />
        <ol className="mt-12 grid gap-8 md:grid-cols-3 md:gap-6">
          {PANELS.map(({ title, text, Drawing, tilt }, i) => (
            <li key={title} className={`reveal ${tilt}`} style={stagger(i)}>
              <div className="panel overflow-hidden p-4">
                <Drawing />
              </div>
              <h3 className="wide mt-5 text-xl font-semibold">
                <span className="text-muted">{i + 1}.</span> {title}
              </h3>
              <p className="mt-2 text-muted">{text}</p>
            </li>
          ))}
        </ol>
      </Container>
    </section>
  );
}
