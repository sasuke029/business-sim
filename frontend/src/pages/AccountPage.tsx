import { useState, type FormEvent, type ReactNode } from "react";
import { useNavigate } from "react-router";
import {
  useChangePassword,
  useDeleteAccount,
  useLogout,
  useMe,
  useNewRecoveryCodes,
  useRename,
  useTwoFactorDisable,
} from "../api/auth";
import { ApiError, type Me } from "../api/client";
import { ErrorNote, Loading } from "../components/Feedback";
import { Notice, PasswordField, TextField } from "../components/Fields";
import { RecoveryCodes, TwoFactorSetup } from "../components/TwoFactorSetup";
import { dateTime } from "../lib/format";
import { passwordRules } from "../lib/strength";

function Section({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="border-t border-rule pt-7">
      <h2 id={id} className="wide text-xl font-bold">
        {title}
      </h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function problem(err: unknown): string | undefined {
  return err instanceof ApiError ? (err.problems[0] ?? err.message) : undefined;
}

function Details({ me }: { me: Me }) {
  const rename = useRename();
  const [name, setName] = useState(me.name);
  const [editing, setEditing] = useState(false);
  if (editing) {
    return (
      <form
        className="max-w-md space-y-4"
        onSubmit={(e) => {
          e.preventDefault();
          rename.mutate(name, { onSuccess: () => setEditing(false) });
        }}
      >
        <TextField label="Your name" value={name} onChange={setName} autoComplete="name" maxLength={100} error={problem(rename.error)} autoFocus />
        <div className="flex gap-3">
          <button className="btn btn-primary" disabled={!name.trim() || rename.isPending}>
            Save name
          </button>
          <button type="button" className="btn btn-quiet" onClick={() => setEditing(false)}>
            Cancel
          </button>
        </div>
      </form>
    );
  }
  return (
    <dl className="grid max-w-xl gap-x-8 gap-y-3 sm:grid-cols-[10rem_1fr]">
      <dt className="text-muted">Name</dt>
      <dd>
        {me.name}{" "}
        <button className="link ml-2 text-sm" onClick={() => setEditing(true)}>
          Change
        </button>
      </dd>
      <dt className="text-muted">Email</dt>
      <dd>
        {me.email} <span className={me.email_verified ? "text-muted" : "font-semibold text-alert"}>{me.email_verified ? "(confirmed)" : "(not confirmed yet)"}</span>
      </dd>
      <dt className="text-muted">Account</dt>
      <dd>
        {me.is_admin ? "Admin" : "Standard"}, since {dateTime(me.created_at)}
      </dd>
    </dl>
  );
}

function UsageLine({ me }: { me: Me }) {
  const s = me.usage.simulations;
  const i = me.usage.impressions;
  const part = (u: typeof s, what: string) => (u.limit === null ? `${u.used} ${what} (no limit)` : `${u.used} of ${u.limit} ${what}`);
  return (
    <p className="max-w-2xl">
      In the last 24 hours you've started {part(s, "simulations")} and {part(i, "first-impressions runs")}.
      {(s.limit !== null || i.limit !== null) && " Each one becomes available again 24 hours after you started it."}
    </p>
  );
}

function ChangePassword({ me }: { me: Me }) {
  const change = useChangePassword();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const m: Record<string, string> = {};
    if (!current) m.current = "Enter your current password.";
    const rules = passwordRules(next, me.email, me.name);
    if (rules.length) m.next = rules[0];
    setErrors(m);
    if (Object.keys(m).length) return;
    change.mutate(
      { current_password: current, new_password: next },
      {
        onSuccess: () => {
          setCurrent("");
          setNext("");
        },
      },
    );
  };
  const server = change.error instanceof ApiError ? change.error : null;
  return (
    <form onSubmit={submit} noValidate className="max-w-md space-y-5">
      {change.isSuccess && <Notice>{change.data.detail}</Notice>}
      {server && !["invalid", "weak_password"].includes(server.code) && <ErrorNote error={server} />}
      <PasswordField label="Current password" value={current} onChange={setCurrent} autoComplete="current-password" error={errors.current ?? (server?.code === "invalid" ? server.problems[0] : undefined)} />
      <PasswordField label="New password" value={next} onChange={setNext} autoComplete="new-password" error={errors.next ?? (server?.code === "weak_password" ? server.problems[0] : undefined)} strengthFor={{ email: me.email, name: me.name }} />
      <button className="btn btn-quiet" disabled={change.isPending}>
        {change.isPending ? "Saving" : "Change password"}
      </button>
    </form>
  );
}

function TwoFactor({ me }: { me: Me }) {
  const [mode, setMode] = useState<"view" | "setup" | "codes" | "off">("view");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const codes = useNewRecoveryCodes();
  const disable = useTwoFactorDisable();

  // While setting up, stay on the set-up steps even after it turns on, so the recovery codes are shown.
  if (mode === "setup") return <TwoFactorSetup onDone={() => setMode("view")} onCancel={() => setMode("view")} />;
  if (!me.two_factor_enabled) {
    return (
      <div className="max-w-2xl space-y-4">
        <p>
          Off. With two-factor sign-in, logging in also needs a code from an app on your phone, so a stolen password alone isn't enough.
        </p>
        <button className="btn btn-quiet" onClick={() => setMode("setup")}>
          Turn on two-factor sign-in
        </button>
      </div>
    );
  }
  if (codes.isSuccess && mode === "codes") return <RecoveryCodes codes={codes.data.recovery_codes} onDone={() => (codes.reset(), setMode("view"))} />;
  return (
    <div className="max-w-2xl space-y-4">
      <p>
        On. You have {me.recovery_codes_left} unused recovery code{me.recovery_codes_left === 1 ? "" : "s"}.
        {me.recovery_codes_left <= 3 && " Make new ones soon."}
      </p>
      {mode === "view" && (
        <div className="flex flex-wrap gap-3">
          <button className="btn btn-quiet" onClick={() => setMode("codes")}>
            Make new recovery codes
          </button>
          {!me.is_admin && (
            <button className="btn btn-quiet" onClick={() => setMode("off")}>
              Turn off
            </button>
          )}
        </div>
      )}
      {me.is_admin && mode === "view" && <p className="hint">Admins must keep two-factor sign-in on.</p>}
      {(mode === "codes" || mode === "off") && (
        <form
          className="max-w-md space-y-4"
          onSubmit={(e) => {
            e.preventDefault();
            if (mode === "codes") codes.mutate(password);
            else disable.mutate({ password, code }, { onSuccess: () => setMode("view") });
          }}
        >
          <PasswordField label="Your password" value={password} onChange={setPassword} autoComplete="current-password" />
          {mode === "off" && (
            <TextField label="A code from your app" value={code} onChange={(v) => setCode(v.replace(/\D/g, "").slice(0, 6))} inputMode="numeric" autoComplete="one-time-code" />
          )}
          {(codes.isError || disable.isError) && <ErrorNote error={codes.error ?? disable.error} />}
          <div className="flex gap-3">
            <button className="btn btn-primary" disabled={!password || codes.isPending || disable.isPending}>
              {mode === "codes" ? "Make new codes" : "Turn off two-factor"}
            </button>
            <button type="button" className="btn btn-quiet" onClick={() => setMode("view")}>
              Cancel
            </button>
          </div>
          {mode === "codes" && <p className="hint">Your old recovery codes stop working.</p>}
        </form>
      )}
    </div>
  );
}

function Danger() {
  const navigate = useNavigate();
  const everywhere = useLogout(true);
  const del = useDeleteAccount();
  const [confirming, setConfirming] = useState(false);
  const [password, setPassword] = useState("");
  return (
    <div className="max-w-2xl space-y-6">
      <div>
        <p>Lost a device, or used a shared computer? Log out on every browser and device, including this one.</p>
        <button className="btn btn-quiet mt-3" disabled={everywhere.isPending} onClick={() => everywhere.mutate(undefined, { onSettled: () => navigate("/login") })}>
          Log out everywhere
        </button>
      </div>
      <div>
        <p>Deleting your account removes it and all your businesses and results. This can't be undone.</p>
        {!confirming ? (
          <button className="btn mt-3 text-alert shadow-[inset_0_0_0_1.5px_var(--color-alert)] hover:bg-alert-tint" onClick={() => setConfirming(true)}>
            Delete my account
          </button>
        ) : (
          <form
            className="mt-4 max-w-md space-y-4"
            onSubmit={(e) => {
              e.preventDefault();
              del.mutate(password, { onSuccess: () => navigate("/", { replace: true }) });
            }}
          >
            <PasswordField label="Your password, to confirm" value={password} onChange={setPassword} autoComplete="current-password" error={problem(del.error)} />
            <div className="flex gap-3">
              <button className="btn btn-danger" disabled={!password || del.isPending}>
                Delete my account and businesses
              </button>
              <button type="button" className="btn btn-quiet" onClick={() => setConfirming(false)}>
                Keep my account
              </button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}

export function AccountPage() {
  const me = useMe();
  if (me.isPending) return <Loading />;
  if (!me.data) return null;
  return (
    <div className="max-w-3xl space-y-10">
      <h1 className="wide text-[clamp(1.9rem,4vw,2.5rem)] font-bold">Your account</h1>
      <Section id="details" title="Details">
        <Details me={me.data} />
      </Section>
      <Section id="usage" title="Usage">
        <UsageLine me={me.data} />
      </Section>
      <Section id="password" title="Password">
        <ChangePassword me={me.data} />
      </Section>
      <Section id="two-factor" title="Two-factor sign-in">
        <TwoFactor me={me.data} />
      </Section>
      <Section id="danger" title="Sessions and deleting your account">
        <Danger />
      </Section>
    </div>
  );
}

/** Admins land here until two-factor is on. */
export function TwoFactorRequiredPage() {
  const navigate = useNavigate();
  const me = useMe();
  // Whether it was already on when the page opened; once set-up starts, the recovery codes must still show.
  const [alreadyOn] = useState(() => !!me.data?.two_factor_enabled);
  if (alreadyOn) {
    return (
      <div className="max-w-xl">
        <h1 className="wide text-3xl font-bold">Two-factor sign-in is on</h1>
        <button className="btn btn-primary mt-6" onClick={() => navigate("/admin")}>
          Go to admin
        </button>
      </div>
    );
  }
  return (
    <div className="max-w-xl">
      <h1 className="wide text-[clamp(1.9rem,4vw,2.5rem)] font-bold leading-tight">Turn on two-factor sign-in</h1>
      <p className="mt-3 text-muted">
        Your account is an admin account, so it can see and change everyone's data. Admins must use two-factor sign-in before doing anything else.
      </p>
      <div className="mt-8">
        <TwoFactorSetup onDone={() => navigate("/admin")} />
      </div>
    </div>
  );
}
