import { useEffect, useId, useState, type InputHTMLAttributes, type ReactNode } from "react";
import { loadStrength, STRENGTH_WORDS, type Strength } from "../lib/strength";

export function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} className="mt-1.5 text-sm font-medium text-alert">
      {message}
    </p>
  );
}

type TextProps = Omit<InputHTMLAttributes<HTMLInputElement>, "onChange"> & {
  label: string;
  value: string;
  onChange: (v: string) => void;
  hint?: ReactNode;
  error?: string;
};

/** A labelled input with its hint and error wired up for screen readers. */
export function TextField({ label, value, onChange, hint, error, id, ...rest }: TextProps) {
  const auto = useId();
  const fieldId = id ?? auto;
  const describedBy = [error ? `${fieldId}-error` : "", hint ? `${fieldId}-hint` : ""].filter(Boolean).join(" ") || undefined;
  return (
    <div>
      <label htmlFor={fieldId} className="label">
        {label}
      </label>
      <input id={fieldId} className="field" value={value} onChange={(e) => onChange(e.target.value)} aria-invalid={!!error || undefined} aria-describedby={describedBy} {...rest} />
      <FieldError id={`${fieldId}-error`} message={error} />
      {hint && (
        <p id={`${fieldId}-hint`} className="hint mt-1.5">
          {hint}
        </p>
      )}
    </div>
  );
}

/** A password input with a show/hide button and, for new passwords, a strength meter. */
export function PasswordField({ label, value, onChange, error, id, autoComplete, strengthFor, hint }: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  error?: string;
  id?: string;
  autoComplete: "new-password" | "current-password";
  strengthFor?: { email: string; name: string };
  hint?: ReactNode;
}) {
  const auto = useId();
  const fieldId = id ?? auto;
  const [shown, setShown] = useState(false);
  const [strength, setStrength] = useState<Strength | null>(null);
  const meter = !!strengthFor;

  useEffect(() => {
    if (!meter || !value) {
      setStrength(null);
      return;
    }
    let live = true;
    const t = setTimeout(() => {
      loadStrength().then((check) => live && setStrength(check(value, [strengthFor!.email, strengthFor!.name])));
    }, 120);
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [meter, value, strengthFor?.email, strengthFor?.name]); // eslint-disable-line react-hooks/exhaustive-deps

  const describedBy = [error ? `${fieldId}-error` : "", meter ? `${fieldId}-strength` : "", hint ? `${fieldId}-hint` : ""].filter(Boolean).join(" ") || undefined;
  const tone = !strength ? "" : strength.score >= 3 ? "bg-eucalypt" : strength.score === 2 ? "bg-warn" : "bg-alert";
  return (
    <div>
      <label htmlFor={fieldId} className="label">
        {label}
      </label>
      <div className="relative">
        <input
          id={fieldId}
          type={shown ? "text" : "password"}
          className="field pr-20"
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onFocus={() => meter && loadStrength()}
          autoComplete={autoComplete}
          aria-invalid={!!error || undefined}
          aria-describedby={describedBy}
          spellCheck={false}
          autoCapitalize="none"
        />
        <button
          type="button"
          className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded px-2.5 py-1.5 text-sm font-semibold text-eucalypt hover:bg-eucalypt-tint"
          onClick={() => setShown((s) => !s)}
          aria-pressed={shown}
          aria-label={shown ? "Hide password" : "Show password"}
        >
          {shown ? "Hide" : "Show"}
        </button>
      </div>
      <FieldError id={`${fieldId}-error`} message={error} />
      {meter && (
        <div id={`${fieldId}-strength`} className="mt-2" aria-live="polite">
          <div className="grid grid-cols-4 gap-1" aria-hidden="true">
            {[1, 2, 3, 4].map((i) => (
              <span key={i} className={`h-1.5 rounded-full ${strength && strength.score >= i ? tone : "bg-rule"}`} />
            ))}
          </div>
          <p className="hint mt-1.5">
            {strength
              ? `${STRENGTH_WORDS[strength.score]}.${strength.score < 3 && strength.warning ? ` ${strength.warning}` : ""}${strength.score < 3 && strength.suggestion ? ` ${strength.suggestion}` : ""}`
              : "At least 12 characters. A phrase of four or more unrelated words is strong and easy to remember."}
          </p>
        </div>
      )}
      {hint && (
        <p id={`${fieldId}-hint`} className="hint mt-1.5">
          {hint}
        </p>
      )}
    </div>
  );
}

/** Success or information in the page's voice. */
export function Notice({ children, tone = "ok" }: { children: ReactNode; tone?: "ok" | "info" }) {
  return (
    <div role="status" className={`rounded-md border-l-4 px-4 py-3 ${tone === "ok" ? "border-eucalypt bg-eucalypt-tint" : "border-muted bg-surface"}`}>
      {children}
    </div>
  );
}
