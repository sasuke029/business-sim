import { useEffect, useRef, useState } from "react";
import { Figure, INK } from "./drawing";

/*
  The hero: one shopping strip, drawn by hand in SVG, going through one day in 24 seconds.
  Your shop (Slice of Heaven, the app's example) opens at 4 pm, like the real example does.
  Residents walk the footpath; some go into other shops, some into yours, and a few say why
  they didn't come in. Their reasons are the real top reasons from the example's simulation.

  Four stacked SVGs share one viewBox so the hand-inked scene (which uses a filter) never
  has to be repainted while the sky, lights and people move. Only opacity and transform animate.
*/

const W = 1440;
const H = 480;
const CYCLE = "24s";

type Shop = {
  x: number;
  w: number;
  top: number;
  facade: string;
  trim: string;
  name: string;
  sign: string;
  signText: string;
  awning: string;
  door: string;
  yours?: boolean;
};

const SHOPS: Shop[] = [
  { x: 150, w: 210, top: 172, facade: "#d99a76", trim: "#a8644a", name: "Bangkok Bowl", sign: "#2f4a5a", signText: "#f6efe3", awning: "#b8553a", door: "#5a3b2e" },
  { x: 370, w: 205, top: 150, facade: "#ece1c8", trim: "#b9a682", name: "Corner Café", sign: "#5b3a29", signText: "#f6efe3", awning: "#7c9a6d", door: "#3f5c4f" },
  { x: 585, w: 270, top: 118, facade: "#f3eee4", trim: "#c8bfae", name: "Slice of Heaven", sign: "#193f37", signText: "#f6efe3", awning: "stripes", door: "#193f37", yours: true },
  { x: 865, w: 205, top: 162, facade: "#a9c0b8", trim: "#7d978f", name: "Big Al's Burgers", sign: "#8f2f24", signText: "#f6efe3", awning: "#d6a23a", door: "#3b3b3b" },
  { x: 1080, w: 210, top: 140, facade: "#c9a27e", trim: "#9b7655", name: "Golden Crust Bakery", sign: "#f6efe3", signText: "#5b3a29", awning: "#9b6b45", door: "#5b3a29" },
];

const door = (s: Shop) => s.x + s.w - 14 - 23;
const [THAI, CAFE, YOURS, BURGERS, BAKERY] = SHOPS.map(door);

/** Upper-floor windows of a shop, as [x, y] of each 36×46 pane. */
function upperWindows(s: Shop) {
  const n = Math.max(2, Math.floor((s.w - 20) / 70));
  const gap = (s.w - n * 36) / (n + 1);
  return Array.from({ length: n }, (_, i) => [s.x + gap + i * (36 + gap), s.top + 30] as const);
}

/* ---------- keyframes ---------- */

type Frame = [pct: number, props: string];
const kf = (name: string, frames: Frame[]) =>
  `@keyframes ${name}{${frames
    .sort((a, b) => a[0] - b[0])
    .map(([p, v]) => `${Math.max(0, Math.min(100, p)).toFixed(2)}%{${v}}`)
    .join("")}}`;

/** Opacity that is on between `a`% and `b`% of the day, with short fades. */
const onBetween = (name: string, a: number, b: number, level = 1, fade = 1.5): string =>
  kf(name, [
    [0, `opacity:${a <= 0 ? level : 0}`],
    ...(a > 0 ? ([[a, "opacity:0"], [a + fade, `opacity:${level}`]] as Frame[]) : []),
    ...(b < 100 ? ([[b - fade, `opacity:${level}`], [b, "opacity:0"]] as Frame[]) : []),
    [100, `opacity:${b >= 100 ? level : 0}`],
  ]);

type Walker = {
  id: string;
  from: number;
  to: number;
  start: number; // % of the day
  end: number;
  lane: "front" | "back";
  enters?: boolean;
  look: number; // index into the looks
  bubble?: { text: string; from: number; to: number };
};

/*
  Morning (0-25%) and midday (25-50%): your shop is closed. Evening (50-75%) and night (75-100%): open.
  Bubbles quote the example's top reasons: closed when they wanted it (36.5%), hadn't heard of it (32%),
  doesn't like that cuisine (12.1%), stuck with their regular place (3.3%), and one who bought.
*/
const WALKERS: Walker[] = [
  { id: "w1", from: 1500, to: CAFE, start: 3, end: 22, lane: "front", enters: true, look: 0, bubble: { text: "Shut. I'll get a sandwich next door", from: 9, to: 18 } },
  { id: "w2", from: -60, to: THAI, start: 4, end: 14, lane: "front", enters: true, look: 1 },
  { id: "w3", from: -60, to: BURGERS, start: 27, end: 45, lane: "front", enters: true, look: 2, bubble: { text: "Pizza for lunch? They open at 4", from: 33, to: 41 } },
  { id: "w4", from: 1500, to: BAKERY, start: 28, end: 35, lane: "front", enters: true, look: 3 },
  { id: "w5", from: -60, to: YOURS, start: 51, end: 64, lane: "front", enters: true, look: 4, bubble: { text: "Family deal for tonight, sorted", from: 57, to: 64 } },
  { id: "w6", from: 1500, to: -60, start: 53, end: 82, lane: "back", look: 5, bubble: { text: "Never heard of this place", from: 64, to: 72 } },
  { id: "w7", from: 1500, to: YOURS, start: 61, end: 71, lane: "front", enters: true, look: 6 },
  { id: "w8", from: -60, to: 1500, start: 76, end: 99, lane: "front", look: 7, bubble: { text: "Not really a pizza person", from: 85, to: 93 } },
  { id: "w9", from: -60, to: YOURS, start: 78, end: 88, lane: "back", enters: true, look: 0 },
  { id: "w10", from: 1500, to: BURGERS, start: 80, end: 92, lane: "front", enters: true, look: 3, bubble: { text: "Sticking with my usual", from: 85, to: 92 } },
  { id: "w11", from: -60, to: 1500, start: 0, end: 46, lane: "back", look: 6 },
  { id: "w12", from: 1500, to: -60, start: 33, end: 60, lane: "back", look: 1 },
];

const LANE = { front: { y: 446, s: 1 }, back: { y: 420, s: 0.86 } };

function walkFrames(w: Walker): string {
  const { y, s } = LANE[w.lane];
  const at = (x: number, extra = "") => `transform:translate(${x}px,${y}px) scale(${s})${extra}`;
  const frames: Frame[] = [
    [0, `${at(w.from)};opacity:0`],
    [w.start, `${at(w.from)};opacity:0`],
    [w.start + 0.3, `${at(w.from)};opacity:1`],
    [w.end, `${at(w.to)};opacity:1`],
  ];
  if (w.enters) {
    frames.push([w.end + 1.4, `transform:translate(${w.to}px,${y - 6}px) scale(${s * 0.94});opacity:0`]);
    frames.push([100, `transform:translate(${w.to}px,${y - 6}px) scale(${s * 0.94});opacity:0`]);
  } else {
    frames.push([w.end + 0.2, `${at(w.to)};opacity:0`], [100, `${at(w.to)};opacity:0`]);
  }
  return kf(`street-${w.id}`, frames);
}

function buildCss() {
  const parts: string[] = WALKERS.map(walkFrames);
  for (const w of WALKERS) {
    if (w.bubble) parts.push(onBetween(`street-${w.id}-say`, w.bubble.from, w.bubble.to, 1, 1));
  }
  parts.push(
    kf("street-dusk", [[0, "opacity:0"], [44, "opacity:0"], [56, "opacity:0.55"], [66, "opacity:0.25"], [72, "opacity:0"], [100, "opacity:0"]]),
    kf("street-night", [[0, "opacity:0"], [54, "opacity:0"], [72, "opacity:0.6"], [95, "opacity:0.6"], [100, "opacity:0"]]),
    kf("street-sun", [
      [0, "transform:translate(140px,190px);opacity:1"],
      [30, "transform:translate(620px,70px);opacity:1"],
      [60, "transform:translate(1180px,230px);opacity:1"],
      [64, "transform:translate(1260px,300px);opacity:0"],
      [96, "transform:translate(140px,240px);opacity:0"],
      [100, "transform:translate(140px,190px);opacity:1"],
    ]),
    onBetween("street-moon", 70, 96),
    onBetween("street-open", 50, 97),
    kf("street-closed", [[0, "opacity:1"], [49, "opacity:1"], [50, "opacity:0"], [97, "opacity:0"], [98, "opacity:1"], [100, "opacity:1"]]),
    onBetween("street-inside", 50, 97, 0.9),
    onBetween("street-late", 58, 97, 0.85),
    onBetween("street-morning-in", 0, 56, 0.7),
    onBetween("street-up-a", 62, 96, 1),
    onBetween("street-up-b", 70, 92, 1),
    onBetween("street-lamp", 60, 97, 1),
    onBetween("street-t1", 0, 25, 1, 0.6),
    onBetween("street-t2", 25, 50, 1, 0.6),
    onBetween("street-t3", 50, 75, 1, 0.6),
    onBetween("street-t4", 75, 100, 1, 0.6),
  );
  return parts.join("\n");
}
const CSS = buildCss();

const anim = (name: string) => ({ animation: `${name} ${CYCLE} linear infinite` });

/* ---------- static, hand-inked scene ---------- */

function Skyline() {
  const blocks = [
    [20, 160, 120], [130, 110, 90], [235, 140, 130], [470, 90, 110], [700, 70, 80], [790, 120, 120], [960, 100, 150], [1140, 120, 110], [1300, 150, 140],
  ];
  return (
    <g fill="#c3d0cb" stroke="#9fb0aa" strokeWidth={1.5}>
      {blocks.map(([x, y, w]) => (
        <g key={x}>
          <rect x={x} y={y} width={w} height={400 - y} />
          {Array.from({ length: Math.floor((400 - y - 30) / 34) }, (_, r) =>
            Array.from({ length: Math.floor(w / 30) }, (_, c) => (
              <rect key={`${r}-${c}`} x={x + 10 + c * 30} y={y + 14 + r * 34} width={12} height={16} fill="#b2c1bb" stroke="none" />
            )),
          )}
        </g>
      ))}
    </g>
  );
}

function ShopFront({ s }: { s: Shop }) {
  const glassW = s.w * 0.56;
  return (
    <g stroke={INK} strokeWidth={2} strokeLinejoin="round">
      <rect x={s.x} y={s.top} width={s.w} height={400 - s.top} fill={s.facade} />
      <rect x={s.x - 5} y={s.top - 10} width={s.w + 10} height={12} fill={s.trim} />
      {upperWindows(s).map(([x, y]) => (
        <g key={x}>
          <rect x={x} y={y} width={36} height={46} fill="#cddadc" />
          <line x1={x + 18} y1={y} x2={x + 18} y2={y + 46} strokeWidth={1.5} />
          <rect x={x - 4} y={y + 46} width={44} height={6} fill={s.trim} />
        </g>
      ))}
      <rect x={s.x + 12} y={250} width={s.w - 24} height={36} fill={s.sign} />
      <text
        x={s.x + s.w / 2}
        y={274}
        textAnchor="middle"
        fill={s.signText}
        stroke="none"
        fontFamily="Archivo Variable, sans-serif"
        fontWeight={s.yours ? 800 : 600}
        fontSize={s.yours ? 20 : 16}
        style={{ fontStretch: s.yours ? "125%" : "110%" }}
      >
        {s.name}
      </text>
      <polygon points={`${s.x + 6},292 ${s.x + s.w - 6},292 ${s.x + s.w + 6},318 ${s.x - 6},318`} fill={s.awning === "stripes" ? "url(#awning)" : s.awning} />
      <rect x={s.x + 14} y={326} width={glassW} height={66} fill="#cfdde0" />
      <line x1={s.x + 14 + glassW / 2} y1={326} x2={s.x + 14 + glassW / 2} y2={392} strokeWidth={1.5} />
      <rect x={s.x + s.w - 60} y={320} width={46} height={80} fill={s.door} />
      <rect x={s.x + s.w - 54} y={328} width={34} height={30} fill="#cfdde0" strokeWidth={1.5} />
      <circle cx={s.x + s.w - 52} cy={366} r={2.5} fill="#e7d9b5" strokeWidth={1} />
      <rect x={s.x} y={392} width={s.w} height={8} fill={s.trim} />
      {s.yours && (
        <text x={s.x + 14 + glassW / 2} y={384} textAnchor="middle" fill="#193f37" stroke="none" fontFamily="Source Serif 4 Variable, serif" fontSize={13}>
          wood-fired · halal
        </text>
      )}
    </g>
  );
}

function Scene() {
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="absolute inset-0 h-full w-full" aria-hidden="true">
      <defs>
        <pattern id="awning" width="44" height="30" patternUnits="userSpaceOnUse">
          <rect width="22" height="30" fill="#24564c" />
          <rect x="22" width="22" height="30" fill="#f3eee4" />
        </pattern>
        {/* A slight wobble so the ink lines look drawn, not plotted. */}
        <filter id="ink" x="-2%" y="-2%" width="104%" height="104%">
          <feTurbulence type="fractalNoise" baseFrequency="0.035" numOctaves="2" seed="7" />
          <feDisplacementMap in="SourceGraphic" scale="2.6" />
        </filter>
      </defs>
      <g filter="url(#ink)">
        <Skyline />
        {/* bus stop on the left */}
        <g stroke={INK} strokeWidth={2}>
          <line x1={118} y1={270} x2={118} y2={436} />
          <rect x={90} y={282} width={56} height={42} fill="#2f5d8f" />
          <text x={118} y={309} textAnchor="middle" fill="#f6efe3" stroke="none" fontFamily="Archivo Variable, sans-serif" fontWeight={600} fontSize={12}>
            Bus 452
          </text>
        </g>
        {SHOPS.map((s) => (
          <ShopFront key={s.name} s={s} />
        ))}
        {/* chalkboard outside the café */}
        <g stroke={INK} strokeWidth={2} strokeLinejoin="round">
          <polygon points="458,404 494,404 500,446 452,446" fill="#25312d" />
          <line x1="462" y1="418" x2="490" y2="418" stroke="#e9e4d6" strokeWidth={1.5} />
          <line x1="464" y1="428" x2="486" y2="428" stroke="#e9e4d6" strokeWidth={1.5} />
        </g>
        {/* street lamp */}
        <g stroke={INK} strokeWidth={2}>
          <line x1={1316} y1={150} x2={1316} y2={440} />
          <path d="M1316 150 q0 -18 -26 -18" fill="none" />
          <rect x={1276} y={130} width={20} height={12} fill="#e7d9b5" />
        </g>
        {/* eucalyptus on the right */}
        <g stroke={INK} strokeWidth={2}>
          <path d="M1378 440 C1374 380 1382 330 1370 280" fill="none" strokeWidth={6} stroke="#c9bfb0" />
          <path d="M1378 440 C1374 380 1382 330 1370 280" fill="none" strokeWidth={2} />
          <path d="M1320 300 C1300 250 1340 210 1375 222 C1400 190 1440 210 1430 260 C1450 290 1420 320 1385 310 C1360 330 1325 325 1320 300 Z" fill="#7c9a6d" />
          <path d="M1345 270 C1360 250 1380 255 1390 268" fill="none" strokeWidth={1.5} />
        </g>
        {/* footpath, kerb and road */}
        <g stroke={INK} strokeWidth={2}>
          <rect x={-10} y={400} width={W + 20} height={58} fill="#ddd6c8" />
          {Array.from({ length: 24 }, (_, i) => (
            <line key={i} x1={i * 64} y1={400} x2={i * 64 - 10} y2={458} strokeWidth={1} stroke="#bdb4a3" />
          ))}
          <rect x={-10} y={458} width={W + 20} height={6} fill="#b9b1a2" />
          <rect x={-10} y={464} width={W + 20} height={30} fill="#5d6663" />
        </g>
      </g>
    </svg>
  );
}

/* ---------- moving layers ---------- */

function Sky() {
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="absolute inset-0 h-full w-full" aria-hidden="true">
      <rect width={W} height={H} fill="#d5e4df" />
      <circle r={30} fill="#f4d982" stroke={INK} strokeWidth={2} style={anim("street-sun")} />
      <circle cx={1020} cy={92} r={20} fill="#eef0e4" stroke={INK} strokeWidth={2} style={anim("street-moon")} />
    </svg>
  );
}

function Lights() {
  const yours = SHOPS[2];
  const glass = (s: Shop) => ({ x: s.x + 14, y: 326, width: s.w * 0.56, height: 66 });
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden="true">
      <rect width={W} height={400} fill="#efc19a" style={anim("street-dusk")} />
      <rect width={W} height={H} fill="#16202a" style={anim("street-night")} />
      {/* shop interiors: the café is a morning place; Thai, burgers and you are open in the evening */}
      <rect {...glass(SHOPS[1])} fill="#f6d79a" style={anim("street-morning-in")} />
      <rect {...glass(SHOPS[0])} fill="#f6c77d" style={anim("street-late")} />
      <rect {...glass(SHOPS[3])} fill="#f6c77d" style={anim("street-late")} />
      <rect {...glass(yours)} fill="#f8c66f" style={anim("street-inside")} />
      {SHOPS.flatMap((s, i) =>
        upperWindows(s).map(([x, y], k) =>
          (i + k) % 3 === 2 ? null : (
            <rect key={`${s.name}-${x}`} x={x + 1} y={y + 1} width={34} height={44} fill="#f3cf86" style={anim((i + k) % 2 ? "street-up-a" : "street-up-b")} />
          ),
        ),
      )}
      <rect x={1277} y={131} width={18} height={10} fill="#fbe7a8" style={anim("street-lamp")} />
      {/* the sign in your window */}
      <g style={anim("street-open")}>
        <rect x={yours.x + 26} y={334} width={56} height={22} rx={3} fill="#24564c" stroke={INK} strokeWidth={1.5} />
        <text x={yours.x + 54} y={350} textAnchor="middle" fill="#f6efe3" fontFamily="Archivo Variable, sans-serif" fontWeight={700} fontSize={13}>
          OPEN
        </text>
      </g>
      <g style={anim("street-closed")}>
        <rect x={yours.x + 22} y={334} width={64} height={22} rx={3} fill="#f6efe3" stroke={INK} strokeWidth={1.5} />
        <text x={yours.x + 54} y={350} textAnchor="middle" fill="#8f2f24" fontFamily="Archivo Variable, sans-serif" fontWeight={700} fontSize={13}>
          CLOSED
        </text>
      </g>
    </svg>
  );
}

function Bubble({ text }: { text: string }) {
  const w = Math.round(text.length * 8.6 + 28);
  return (
    <g transform={`translate(${-w / 2}, -112)`}>
      <rect width={w} height={36} rx={12} fill="#fffdf7" stroke={INK} strokeWidth={1.75} />
      <path d={`M${w / 2 - 8} 35 L${w / 2 + 2} 50 L${w / 2 + 8} 35`} fill="#fffdf7" stroke={INK} strokeWidth={1.75} strokeLinejoin="round" />
      <rect x={w / 2 - 7} y={32} width={14} height={4} fill="#fffdf7" />
      <text x={w / 2} y={24} textAnchor="middle" fill={INK} fontFamily="Archivo Variable, sans-serif" fontWeight={500} fontSize={17}>
        {text}
      </text>
    </g>
  );
}

function People() {
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden="true">
      {/* back lane first, so the front lane walks in front of it */}
      {[...WALKERS]
        .sort((a, b) => (a.lane === b.lane ? 0 : a.lane === "back" ? -1 : 1))
        .map((w) => (
          <g key={w.id} className="walker" style={{ ...anim(`street-${w.id}`), opacity: 0 }}>
            <Figure look={w.look} walking />
            {w.bubble && (
              <g style={anim(`street-${w.id}-say`)}>
                <Bubble text={w.bubble.text} />
              </g>
            )}
          </g>
        ))}
    </svg>
  );
}

/** What the street looks like with reduced motion: an evening, your shop open, two reasons said. */
function StillPeople() {
  const still: [number, number, number, string?][] = [
    [YOURS - 70, 446, 4, "Family deal for tonight, sorted"],
    [YOURS + 190, 420, 5],
    [CAFE - 120, 446, 7, "Never heard of this place"],
    [BURGERS + 40, 446, 3],
  ];
  return (
    <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden="true">
      {still.map(([x, y, look, say]) => (
        <g key={x} transform={`translate(${x},${y}) scale(${y < 440 ? 0.86 : 1})`}>
          <Figure look={look} />
          {say && <Bubble text={say} />}
        </g>
      ))}
    </svg>
  );
}

export function Street() {
  const box = useRef<HTMLDivElement>(null);
  const [paused, setPaused] = useState(false);
  const [offscreen, setOffscreen] = useState(false);

  // Stop the day while the street is off screen, so it costs nothing while you read further down.
  useEffect(() => {
    const el = box.current;
    if (!el || typeof IntersectionObserver === "undefined") return;
    const io = new IntersectionObserver(([e]) => setOffscreen(!e.isIntersecting));
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <figure className="relative">
      <style>{CSS}</style>
      <div
        ref={box}
        className={`street relative h-[22rem] w-full overflow-hidden border-y-2 border-ink sm:h-[26rem] lg:h-[30rem] ${paused || offscreen ? "street-paused" : ""}`}
        role="img"
        aria-label="An illustrated shopping strip over one day. Slice of Heaven, a pizza shop, is closed in the morning and at lunch, and opens at 4 pm. Residents walk past: some go to the café, the Thai place, the burger shop or the bakery; some go into the pizza shop. A few say why they didn't: it was shut when they were hungry, they'd never heard of it, they're not a pizza person, or they're sticking with their usual."
      >
        <div className="street-moving">
          <Sky />
          <Scene />
          <Lights />
          <People />
          <p className="absolute left-3 top-3 z-10 h-9 w-40 rounded-[3px] border-2 border-ink bg-[#fffdf7] text-sm font-semibold text-[#1c2b2a]" aria-hidden="true">
            {["Tuesday, 8:00 am", "Tuesday, 12:30 pm", "Tuesday, 5:00 pm", "Tuesday, 8:30 pm"].map((t, i) => (
              <span key={t} className="absolute inset-0 flex items-center px-3 tabular-nums" style={{ ...anim(`street-t${i + 1}`), opacity: 0 }}>
                {t}
              </span>
            ))}
          </p>
        </div>
        <div className="street-still">
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="absolute inset-0 h-full w-full" aria-hidden="true">
            <rect width={W} height={H} fill="#e6c9a8" />
          </svg>
          <Scene />
          <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="xMidYMax slice" className="pointer-events-none absolute inset-0 h-full w-full" aria-hidden="true">
            <rect width={W} height={H} fill="#16202a" opacity={0.28} />
            <rect x={SHOPS[2].x + 14} y={326} width={SHOPS[2].w * 0.56} height={66} fill="#f8c66f" opacity={0.9} />
            <rect x={SHOPS[2].x + 26} y={334} width={56} height={22} rx={3} fill="#24564c" stroke={INK} strokeWidth={1.5} />
            <text x={SHOPS[2].x + 54} y={350} textAnchor="middle" fill="#f6efe3" fontFamily="Archivo Variable, sans-serif" fontWeight={700} fontSize={13}>
              OPEN
            </text>
          </svg>
          <StillPeople />
          <p className="absolute left-3 top-3 z-10 flex h-9 items-center rounded-[3px] border-2 border-ink bg-[#fffdf7] px-3 text-sm font-semibold text-[#1c2b2a]" aria-hidden="true">
            Tuesday, 5:00 pm
          </p>
        </div>
        <button
          type="button"
          onClick={() => setPaused((p) => !p)}
          className="street-control absolute bottom-3 right-3 z-10 rounded-[3px] border-2 border-ink bg-[#fffdf7] px-3 py-1.5 text-sm font-semibold text-[#1c2b2a] transition-transform duration-150 active:translate-y-px"
        >
          {paused ? "Play the street" : "Pause the street"}
        </button>
      </div>
      <figcaption className="sr-only">The example shop's day, drawn: closed until 4 pm, then open until 10.</figcaption>
    </figure>
  );
}
