import type { CSSProperties, ReactNode } from "react";

/** The page width used by every welcome-page section (matches the header). */
export function Container({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`mx-auto w-full max-w-6xl px-5 ${className}`}>{children}</div>;
}

/** Stagger index for a `.reveal` child: each step waits a little longer. */
export const stagger = (i: number) => ({ ["--i" as string]: i }) as CSSProperties;

/** A section heading with an optional lead paragraph, revealed as it scrolls in. */
export function SectionHead({ id, title, lead, className = "" }: { id: string; title: ReactNode; lead?: ReactNode; className?: string }) {
  return (
    <div className={`max-w-[42rem] ${className}`}>
      <h2 id={id} className="wide reveal text-[clamp(1.95rem,4vw,2.45rem)] font-semibold tracking-tight">
        {title}
      </h2>
      {lead && (
        <p className="reveal mt-4 font-serif text-lg leading-[1.6] text-muted" style={stagger(1)}>
          {lead}
        </p>
      )}
    </div>
  );
}
