import { ApiError } from "../api/client";

/** What went wrong and what to do: never a bare "error". */
export function ErrorNote({ error, title }: { error: unknown; title?: string }) {
  const err = error instanceof ApiError ? error : null;
  const message = err?.message ?? (error instanceof Error ? error.message : "Something went wrong.");
  return (
    <div role="alert" className="rounded-md border-l-4 border-alert bg-alert-tint px-4 py-3">
      <p className="font-semibold">{title ?? message}</p>
      {title && <p className="mt-1">{message}</p>}
      {err && err.problems.length > 0 && (
        <ul className="mt-2 list-disc space-y-1 pl-5">
          {err.problems.map((p) => (
            <li key={p}>{p}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <p className="flex items-center gap-3 py-10 text-muted" role="status">
      <span className="inline-block h-3 w-3 animate-pulse rounded-full bg-eucalypt" aria-hidden="true" />
      {label}
    </p>
  );
}

export function ProgressBar({ value, label }: { value: number; label: string }) {
  const pctValue = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div>
      <div className="flex justify-between gap-4 text-sm">
        <span>{label}</span>
        <span className="text-muted">{pctValue}%</span>
      </div>
      <div className="mt-2 h-2 overflow-hidden rounded-full bg-rule" role="progressbar" aria-valuenow={pctValue} aria-valuemin={0} aria-valuemax={100} aria-label={label}>
        <div className="h-full rounded-full bg-eucalypt transition-[width] duration-500" style={{ width: `${pctValue}%` }} />
      </div>
    </div>
  );
}
