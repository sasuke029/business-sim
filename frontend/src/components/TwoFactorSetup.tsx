import { useState, type FormEvent } from "react";
import { useTwoFactorEnable, useTwoFactorSetup } from "../api/auth";
import { ErrorNote } from "./Feedback";

export function RecoveryCodes({ codes, onDone }: { codes: string[]; onDone: () => void }) {
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);
  const text = `business-sim recovery codes (each works once)\n\n${codes.join("\n")}\n`;
  const download = () => {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = "business-sim-recovery-codes.txt";
    a.click();
    URL.revokeObjectURL(url);
  };
  return (
    <div className="space-y-4">
      <p>
        <strong className="font-semibold">Save these recovery codes now.</strong> If you lose your phone, each one lets you log in once. They won't be
        shown again.
      </p>
      <ul className="grid max-w-sm grid-cols-2 gap-x-6 gap-y-1.5 rounded-md border border-rule bg-surface px-5 py-4 font-mono text-[1.05rem]" aria-label="Recovery codes">
        {codes.map((c) => (
          <li key={c}>{c}</li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-3">
        <button type="button" className="btn btn-quiet" onClick={() => navigator.clipboard?.writeText(text).then(() => setCopied(true))}>
          {copied ? "Codes copied" : "Copy codes"}
        </button>
        <button type="button" className="btn btn-quiet" onClick={download}>
          Download as a text file
        </button>
      </div>
      <label className="flex items-center gap-2">
        <input type="checkbox" className="h-4 w-4 accent-eucalypt" checked={saved} onChange={(e) => setSaved(e.target.checked)} />
        I've saved my recovery codes somewhere safe
      </label>
      <button className="btn btn-primary" disabled={!saved} onClick={onDone}>
        Done
      </button>
    </div>
  );
}

/** Turning on two-factor: scan a QR code, type the code the app shows, save the recovery codes. */
export function TwoFactorSetup({ onDone, onCancel }: { onDone: () => void; onCancel?: () => void }) {
  const setup = useTwoFactorSetup();
  const enable = useTwoFactorEnable();
  const [code, setCode] = useState("");
  const [showSecret, setShowSecret] = useState(false);

  if (enable.isSuccess) return <RecoveryCodes codes={enable.data.recovery_codes} onDone={onDone} />;

  if (!setup.data) {
    return (
      <div className="space-y-4">
        <p>You'll need an authenticator app on your phone, such as Google Authenticator, Microsoft Authenticator or 1Password.</p>
        {setup.isError && <ErrorNote error={setup.error} />}
        <div className="flex flex-wrap gap-3">
          <button className="btn btn-primary" disabled={setup.isPending} onClick={() => setup.mutate()}>
            {setup.isPending ? "Preparing" : "Set up two-factor sign-in"}
          </button>
          {onCancel && (
            <button className="btn btn-quiet" onClick={onCancel}>
              Cancel
            </button>
          )}
        </div>
      </div>
    );
  }

  const submit = (e: FormEvent) => {
    e.preventDefault();
    enable.mutate(code);
  };
  const grouped = setup.data.secret.match(/.{1,4}/g)?.join(" ");
  return (
    <form onSubmit={submit} className="space-y-5">
      <ol className="list-decimal space-y-5 pl-5">
        <li>
          <p>In your authenticator app, add an account and scan this code.</p>
          <img src={setup.data.qr_svg_data_uri} alt="QR code to add business-sim to an authenticator app" className="mt-3 h-44 w-44 rounded-md border border-rule bg-white p-1" />
          <button type="button" className="link mt-2 text-sm" onClick={() => setShowSecret((s) => !s)} aria-expanded={showSecret}>
            Can't scan it? Type a key instead
          </button>
          {showSecret && (
            <p className="mt-2">
              Key: <span className="select-all font-mono text-[1.05rem]">{grouped}</span>
              <span className="hint block">Choose "time-based" if the app asks.</span>
            </p>
          )}
        </li>
        <li>
          <label htmlFor="setup-code" className="block">
            Type the 6-digit code the app shows.
          </label>
          <input
            id="setup-code"
            className="field mt-2 max-w-48 text-xl tracking-[0.3em]"
            value={code}
            onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
            inputMode="numeric"
            autoComplete="one-time-code"
            aria-describedby={enable.isError ? "setup-code-error" : undefined}
          />
        </li>
      </ol>
      {enable.isError && (
        <div id="setup-code-error">
          <ErrorNote error={enable.error} />
        </div>
      )}
      <div className="flex flex-wrap gap-3">
        <button className="btn btn-primary" disabled={code.length !== 6 || enable.isPending}>
          {enable.isPending ? "Checking" : "Turn on two-factor sign-in"}
        </button>
        {onCancel && (
          <button type="button" className="btn btn-quiet" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
