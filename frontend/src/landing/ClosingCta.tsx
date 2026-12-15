import { Link } from "react-router";
import { Figure, INK } from "./drawing";
import { Container, stagger } from "./ui";

/** An empty shopfront at night with the lights on, waiting for a name. */
function EmptyShop() {
  return (
    <svg viewBox="0 0 420 330" className="h-auto w-full" role="img" aria-label="A drawn shopfront at night with its lights on and a sign that says Your shop here">
      <defs>
        <pattern id="close-awning" width="40" height="30" patternUnits="userSpaceOnUse">
          <rect width="20" height="30" fill="#24564c" />
          <rect x="20" width="20" height="30" fill="#f3eee4" />
        </pattern>
      </defs>
      <g stroke={INK} strokeWidth={2.5} strokeLinejoin="round">
        <rect x={40} y={20} width={340} height={270} fill="#2a3a36" />
        <rect x={30} y={10} width={360} height={14} fill="#1f2c29" />
        <rect x={70} y={40} width={50} height={56} fill="#f3cf86" />
        <rect x={185} y={40} width={50} height={56} fill="#33433f" />
        <rect x={300} y={40} width={50} height={56} fill="#f3cf86" />
        <rect x={56} y={118} width={308} height={46} fill="#f3eee4" />
        <text x={210} y={150} textAnchor="middle" stroke="none" fill="#193f37" fontFamily="Archivo Variable, sans-serif" fontWeight={800} fontSize={26} style={{ fontStretch: "125%" }}>
          Your shop here
        </text>
        <polygon points="48,170 372,170 384,200 36,200" fill="url(#close-awning)" />
        <rect x={60} y={210} width={190} height={72} fill="#f8c66f" />
        <rect x={290} y={204} width={56} height={86} fill="#193f37" />
        <rect x={297} y={212} width={42} height={34} fill="#f8c66f" strokeWidth={2} />
        <rect x={88} y={226} width={60} height={22} rx={3} fill="#24564c" strokeWidth={1.75} />
        <text x={118} y={242} textAnchor="middle" stroke="none" fill="#f6efe3" fontFamily="Archivo Variable, sans-serif" fontWeight={700} fontSize={13}>
          OPEN
        </text>
        <rect x={0} y={290} width={420} height={40} fill="#4d5552" />
      </g>
      <g transform="translate(270,318) scale(1.15)">
        <Figure look={4} />
      </g>
    </svg>
  );
}

/** The last call to action, at night on the shop-sign green. Repeats the hero's offer, nothing new. */
export function ClosingCta() {
  return (
    <section aria-labelledby="closing-title" className="border-t-2 border-ink bg-sign text-on-sign">
      <Container className="grid items-center gap-12 py-16 sm:py-24 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:gap-20">
        <div>
          <h2 id="closing-title" className="wide reveal text-[clamp(1.95rem,4.5vw,3rem)] font-semibold leading-[1.1] tracking-tight">
            Find out who'd walk past before you sign the lease
          </h2>
          <p className="reveal mt-5 max-w-[34rem] font-serif text-xl leading-[1.6] text-on-sign-muted" style={stagger(1)}>
            Start from the example pizza shop or a blank form. Your first results are about half a minute away.
          </p>
          <div className="reveal mt-8 flex flex-wrap items-center gap-x-6 gap-y-4" style={stagger(2)}>
            <Link to="/signup" className="btn bg-on-sign text-sign shadow-[0_3px_0_#0b1a17] hover:bg-white">
              Test your shop
            </Link>
            <Link to="/login" className="font-semibold text-on-sign underline decoration-1 underline-offset-4 hover:decoration-2">
              Log in
            </Link>
          </div>
        </div>
        <div className="reveal mx-auto w-full max-w-[26rem]" style={stagger(1)}>
          <EmptyShop />
        </div>
      </Container>
    </section>
  );
}
