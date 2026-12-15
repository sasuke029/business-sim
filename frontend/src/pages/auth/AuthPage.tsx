import type { ReactNode } from "react";

/** The frame for sign-up, log-in and password pages: one narrow, left-aligned column. */
export function AuthPage({ title, intro, children }: { title: string; intro?: ReactNode; children: ReactNode }) {
  return (
    <div className="max-w-md">
      <h1 className="wide text-[clamp(1.9rem,4vw,2.5rem)] font-bold leading-tight">{title}</h1>
      {intro && <div className="mt-3 text-muted">{intro}</div>}
      <div className="mt-8">{children}</div>
    </div>
  );
}
