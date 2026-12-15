import { useEffect, useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { useAdminUser, useDeleteUser, useUpdateUser, useUserAction } from "../../api/admin";
import { useMe } from "../../api/auth";
import { ApiError, type AdminUserDetail } from "../../api/client";
import { ErrorNote, Loading } from "../../components/Feedback";
import { Notice } from "../../components/Fields";
import { count, dateTime } from "../../lib/format";
import { NotFoundPage } from "../NotFoundPage";
import { AuditTable } from "./AdminPage";

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="border-t border-rule pt-7">
      <h2 className="wide text-xl font-bold">{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

/** A button that asks "are you sure?" in place before doing something that matters. */
function ConfirmButton({ label, confirm, onConfirm, danger = false, disabled = false }: {
  label: string;
  confirm: string;
  onConfirm: () => void;
  danger?: boolean;
  disabled?: boolean;
}) {
  const [asking, setAsking] = useState(false);
  const tone = danger ? "text-alert shadow-[inset_0_0_0_1.5px_var(--color-alert)] hover:bg-alert-tint" : "btn-quiet";
  if (!asking) {
    return (
      <button className={`btn ${tone}`} disabled={disabled} onClick={() => setAsking(true)}>
        {label}
      </button>
    );
  }
  return (
    <span className="inline-flex flex-wrap items-center gap-2 rounded-md bg-surface px-3 py-2 shadow-[inset_0_0_0_1.5px_var(--color-rule)]">
      <span className="mr-1">{confirm}</span>
      <button
        className={`btn min-h-9 ${danger ? "btn-danger" : "btn-primary"}`}
        onClick={() => {
          setAsking(false);
          onConfirm();
        }}
      >
        Yes, {label.charAt(0).toLowerCase() + label.slice(1)}
      </button>
      <button className="btn min-h-9 px-2 text-muted" onClick={() => setAsking(false)}>
        Cancel
      </button>
    </span>
  );
}

function Limits({ u }: { u: AdminUserDetail }) {
  const update = useUpdateUser(u.id);
  const [sims, setSims] = useState(u.daily_simulations?.toString() ?? "");
  const [imps, setImps] = useState(u.daily_impressions?.toString() ?? "");
  useEffect(() => {
    setSims(u.daily_simulations?.toString() ?? "");
    setImps(u.daily_impressions?.toString() ?? "");
  }, [u.daily_simulations, u.daily_impressions]);
  if (u.is_admin) return <p>Admins have no limits.</p>;
  const toValue = (s: string) => (s.trim() === "" ? null : Math.max(0, Math.round(Number(s))));
  const usageLine = (x: { used: number; limit: number | null }, what: string) => `${x.used} of ${x.limit ?? "no limit"} ${what}`;
  return (
    <form
      className="max-w-xl space-y-4"
      onSubmit={(e) => {
        e.preventDefault();
        update.mutate({ daily_simulations: toValue(sims), daily_impressions: toValue(imps) });
      }}
    >
      <p>
        In the last 24 hours: {usageLine(u.usage.simulations, "simulations")} and {usageLine(u.usage.impressions, "first-impressions runs")}.
      </p>
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label htmlFor="lim-sims" className="label">
            Simulations per 24 hours
          </label>
          <input id="lim-sims" type="number" min={0} max={10000} className="field" value={sims} onChange={(e) => setSims(e.target.value)} placeholder="Default" />
        </div>
        <div>
          <label htmlFor="lim-imps" className="label">
            First-impressions runs per 24 hours
          </label>
          <input id="lim-imps" type="number" min={0} max={1000} className="field" value={imps} onChange={(e) => setImps(e.target.value)} placeholder="Default" />
        </div>
      </div>
      <p className="hint">Leave a box empty to use the server's default. 0 stops them starting any.</p>
      {update.isError && <ErrorNote error={update.error} />}
      {update.isSuccess && <Notice>Limits saved.</Notice>}
      <button className="btn btn-quiet" disabled={update.isPending}>
        Save limits
      </button>
    </form>
  );
}

export function AdminUserPage() {
  const { userId } = useParams();
  const navigate = useNavigate();
  const me = useMe();
  const user = useAdminUser(userId);
  const update = useUpdateUser(userId ?? "");
  const action = useUserAction(userId ?? "");
  const del = useDeleteUser(userId ?? "");
  const [typed, setTyped] = useState("");

  if (user.isPending) return <Loading label="Loading the account" />;
  if (user.isError) {
    if (user.error instanceof ApiError && (user.error.status === 404 || user.error.status === 422)) return <NotFoundPage what="user" />;
    return <ErrorNote error={user.error} title="The account could not be loaded" />;
  }
  const u = user.data;
  const self = me.data?.id === u.id;
  const result = update.error ?? action.error ?? del.error;
  const done = action.data?.detail;

  return (
    <div className="max-w-4xl space-y-10">
      <div>
        <Link to="/admin" className="link text-sm">
          All users
        </Link>
        <h1 className="wide mt-2 text-[clamp(1.9rem,4vw,2.5rem)] font-bold leading-tight">{u.name}</h1>
        <p className="mt-1 text-lg text-muted">{u.email}</p>
        <p className="mt-3">
          {u.is_admin ? "Admin" : "Standard account"}, {u.is_active ? "active" : <strong className="text-alert">turned off</strong>},{" "}
          {u.email_verified ? "email confirmed" : "email not confirmed"}, two-factor {u.two_factor_enabled ? "on" : "off"}. Joined {dateTime(u.created_at)}
          {u.last_login_at ? `, last logged in ${dateTime(u.last_login_at)}` : ", never logged in"}. {count(u.sessions)} active session{u.sessions === 1 ? "" : "s"}.
        </p>
        {self && <p className="hint mt-2">This is you. Change your own account from your account page.</p>}
      </div>

      {(result || done) && (
        <div aria-live="polite">{result ? <ErrorNote error={result} /> : <Notice>{done}</Notice>}</div>
      )}

      <Section title="Access">
        <div className="flex flex-wrap gap-3">
          {u.is_active ? (
            <ConfirmButton label="Turn account off" confirm="They'll be logged out and can't log in." danger disabled={self} onConfirm={() => update.mutate({ is_active: false })} />
          ) : (
            <button className="btn btn-quiet" onClick={() => update.mutate({ is_active: true })}>
              Turn account on
            </button>
          )}
          {u.is_admin ? (
            <ConfirmButton label="Remove admin" confirm="They'll lose access to this page." disabled={self} onConfirm={() => update.mutate({ is_admin: false })} />
          ) : (
            <ConfirmButton label="Make admin" confirm="They'll be able to see and change every account." onConfirm={() => update.mutate({ is_admin: true })} />
          )}
          {!u.email_verified && (
            <button className="btn btn-quiet" onClick={() => update.mutate({ email_verified: true })}>
              Mark email as confirmed
            </button>
          )}
        </div>
        <p className="hint mt-3">New admins must turn on two-factor sign-in the next time they use the app.</p>
      </Section>

      <Section title="Daily limits">
        <Limits u={u} />
      </Section>

      <Section title="Security">
        <div className="flex flex-wrap gap-3">
          <ConfirmButton label="Log out everywhere" confirm="Every device they're logged in on." disabled={self} onConfirm={() => action.mutate("log-out")} />
          <ConfirmButton label="Send password reset email" confirm={`A link goes to ${u.email}.`} disabled={!u.is_active} onConfirm={() => action.mutate("send-password-reset")} />
          {u.two_factor_enabled && (
            <ConfirmButton label="Turn off two-factor" confirm="For a lost phone. They'll be logged out." disabled={self} onConfirm={() => action.mutate("reset-two-factor")} />
          )}
        </div>
        <p className="hint mt-3">Admins never see or set passwords. A reset email lets the person choose a new one.</p>
      </Section>

      <Section title={`Businesses (${u.business_list.length})`}>
        {u.business_list.length ? (
          <ul className="divide-y divide-rule border-y border-rule">
            {u.business_list.map((b) => (
              <li key={String(b.id)} className="flex justify-between gap-4 py-2.5">
                <Link to={`/businesses/${b.id}`} className="font-semibold hover:underline">
                  {String(b.name)}
                </Link>
                <span className="text-sm text-muted">{dateTime(String(b.created_at))}</span>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-muted">None yet.</p>
        )}
      </Section>

      <Section title="Activity">
        <AuditTable userId={u.id} limit={15} showUser={false} />
      </Section>

      {!self && (
        <Section title="Delete account">
          <p className="max-w-2xl">This deletes the account and all its businesses and results. It can't be undone. To confirm, type their email address.</p>
          <form
            className="mt-4 flex max-w-xl flex-wrap gap-3"
            onSubmit={(e) => {
              e.preventDefault();
              del.mutate(undefined, { onSuccess: () => navigate("/admin", { replace: true }) });
            }}
          >
            <label htmlFor="confirm-email" className="sr-only">
              Their email address
            </label>
            <input id="confirm-email" className="field max-w-xs" value={typed} onChange={(e) => setTyped(e.target.value)} placeholder={u.email} autoComplete="off" />
            <button className="btn btn-danger" disabled={typed.trim().toLowerCase() !== u.email || del.isPending}>
              Delete account
            </button>
          </form>
        </Section>
      )}
    </div>
  );
}
