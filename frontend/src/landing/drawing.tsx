import type { CSSProperties } from "react";

/*
  Hand-drawn pieces shared by the welcome page: the little residents, and the marks a person
  makes with a pen (an underline, a tick, an arrow, a ring around a word, tally marks).
  Paths are drawn by hand with small irregularities on purpose; there is no icon library.
*/

export const INK = "#1f2a28";

const LOOKS = [
  { shirt: "#2f5d8f", legs: "#33383a", skin: "#e2b892", hair: "#2b211c" },
  { shirt: "#b8553a", legs: "#3f4d5a", skin: "#a8714f", hair: "#1d1d1d" },
  { shirt: "#d6a23a", legs: "#2c3e50", skin: "#f1d2b6", hair: "#8a6a48" },
  { shirt: "#24564c", legs: "#4a3c33", skin: "#c68e65", hair: "#2b211c" },
  { shirt: "#8f2f24", legs: "#33383a", skin: "#8d5a3b", hair: "#1d1d1d" },
  { shirt: "#6b5a7a", legs: "#2c3e50", skin: "#e8c4a0", hair: "#c9c2b8" },
  { shirt: "#7c9a6d", legs: "#3b3b3b", skin: "#d4a07a", hair: "#4a3426" },
  { shirt: "#3d4a5c", legs: "#5a4a3a", skin: "#f0cfb0", hair: "#6b4a2e" },
];

/** One resident: about 54 units tall, feet at y = 0, centred on x = 0. */
export function Figure({ look, walking = false }: { look: number; walking?: boolean }) {
  const l = LOOKS[look % LOOKS.length];
  const longHair = look % 3 === 1;
  return (
    <g className={walking ? "figure-walk" : undefined}>
      <g className="figure-body">
        <rect className="leg leg-a" x={-7} y={-16} width={5.5} height={16} rx={2.5} fill={l.legs} stroke={INK} strokeWidth={1.5} />
        <rect className="leg leg-b" x={1.5} y={-16} width={5.5} height={16} rx={2.5} fill={l.legs} stroke={INK} strokeWidth={1.5} />
        <path d="M-10 -16 L-9 -34 Q0 -40 9 -34 L10 -16 Z" fill={l.shirt} stroke={INK} strokeWidth={1.75} strokeLinejoin="round" />
        <circle cx={0} cy={-46} r={7.5} fill={l.skin} stroke={INK} strokeWidth={1.75} />
        {longHair ? (
          <path d="M-8 -47 Q-8 -56 0 -55 Q8 -56 8 -47 L8 -40 Q6 -45 4 -50 Q-2 -48 -6 -50 Q-7 -45 -8 -40 Z" fill={l.hair} stroke={INK} strokeWidth={1.25} />
        ) : (
          <path d="M-7.5 -47 Q-7 -55.5 0 -55 Q7.5 -55.5 7.5 -47 Q3 -50 -7.5 -47 Z" fill={l.hair} stroke={INK} strokeWidth={1.25} />
        )}
      </g>
    </g>
  );
}

type MarkProps = { className?: string; style?: CSSProperties; color?: string };

/** A quick pen underline, drawn left to right when `.draw` is in view (see styles.css). */
export function Underline({ className = "", style, color = "var(--color-bought)" }: MarkProps) {
  return (
    <svg viewBox="0 0 300 16" preserveAspectRatio="none" className={className} style={style} aria-hidden="true">
      <path className="pen" pathLength={1} d="M3 10 C60 6 120 4 170 6 C210 7 250 9 297 5" fill="none" stroke={color} strokeWidth={4} strokeLinecap="round" />
    </svg>
  );
}

/** A ring drawn around a word, slightly overshooting where it started. */
export function Ring({ className = "", style, color = "var(--color-alert)" }: MarkProps) {
  return (
    <svg viewBox="0 0 200 70" preserveAspectRatio="none" className={className} style={style} aria-hidden="true">
      <path
        className="pen"
        pathLength={1}
        d="M120 8 C60 2 8 14 6 36 C4 58 60 66 110 63 C160 60 196 50 194 32 C192 14 150 4 92 10"
        fill="none"
        stroke={color}
        strokeWidth={3}
        strokeLinecap="round"
      />
    </svg>
  );
}

/** A curved arrow, pointing right by default. */
export function Arrow({ className = "", style, color = INK }: MarkProps) {
  return (
    <svg viewBox="0 0 120 60" className={className} style={style} aria-hidden="true">
      <path className="pen" pathLength={1} d="M6 48 C30 50 60 40 80 26 C90 19 98 14 108 12" fill="none" stroke={color} strokeWidth={2.5} strokeLinecap="round" />
      <path d="M94 6 L110 11 L100 24" fill="none" stroke={color} strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

/** A handwritten tick for lists. */
export function Tick({ className = "", style, color = "currentColor" }: MarkProps) {
  return (
    <svg viewBox="0 0 24 24" className={className} style={style} aria-hidden="true">
      <path d="M4 13 C6 14 8 16 9.5 19 C12 12 16 7 21 4" fill="none" stroke={color} strokeWidth={2.4} strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

/** Tally marks: groups of four strokes crossed by a fifth, with a little jitter. */
export function Tally({ count, color = INK, className = "" }: { count: number; color?: string; className?: string }) {
  const groups = Math.ceil(count / 5);
  const width = groups * 46;
  return (
    <svg viewBox={`0 0 ${Math.max(width, 10)} 34`} width={Math.max(width, 10)} height={34} className={className} aria-hidden="true">
      {Array.from({ length: count }, (_, i) => {
        const g = Math.floor(i / 5);
        const k = i % 5;
        const x = g * 46 + 4 + k * 8;
        const j = ((i * 37) % 7) - 3; // deterministic wobble
        if (k === 4) {
          return <path key={i} d={`M${g * 46 + 1} ${24 + j * 0.3} L${g * 46 + 36} ${8 - j * 0.3}`} stroke={color} strokeWidth={2.4} strokeLinecap="round" />;
        }
        return <path key={i} d={`M${x + j * 0.2} 4 Q${x + 1.5} 16 ${x - j * 0.25} 30`} fill="none" stroke={color} strokeWidth={2.4} strokeLinecap="round" />;
      })}
    </svg>
  );
}
