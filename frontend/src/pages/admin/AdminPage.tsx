import { useState } from "react";
import { Link, NavLink, useSearchParams } from "react-router";
import { useAdminUsers, useAudit, type UserFilter } from "../../api/admin";
import type { AdminUser } from "../../api/client";
import { ErrorNote, Loading } from "../../components/Feedback";
import { count, dateTime } from "../../lib/format";
import { changeWords, eventWords, EVENT_WORDS, WARNING_EVENTS } from "./events";

const FILTERS: [UserFilter, string][] = [
  ["all", "Everyone"],
  ["active", "Active"],
  ["inactive", "Turned off"],
  ["unverified", "Unconfirmed email"],
  ["admins", "Admins"],
];

function Tabs() {
  const tab = ({ isActive }: { isActive: boolean }) =>
    `border-b-[3px] px-1 pb-2 ${isActive ? "border-eucalypt font-semibold" : "border-transparent text-muted hover:text-ink"}`;
  return (
    <nav className="mt-6 flex gap-6 border-b border-rule" aria-label="Admin">
      <NavLink to="/admin" end className={tab}>
        Users
      </NavLink>
      <NavLink to="/admin/audit" className={tab}>
        Audit log
      </NavLink>
    </nav>
  );
}

export function AdminHeader() {
  return (
    <>
      <h1 className="wide text-[clamp(1.9rem,4vw,2.5rem)] font-bold">Admin</h1>
      <Tabs />
    </>
  );
}

function Badges({ u }: { u: AdminUser }) {
  const items = [
    u.is_admin && ["Admin", "bg-eucalypt-tint text-eucalypt-dark"],
    !u.is_active && ["Turned off", "bg-alert-tint text-alert"],
    !u.email_verified && ["Unconfirmed", "bg-warn-tint text-warn-ink"],
    u.two_factor_enabled && ["Two-factor", "bg-canvas text-muted"],
  ].filter(Boolean) as [string, string][];
  return (
    <span className="flex flex-wrap gap-1.5">
      {items.map(([t, c]) => (
        <span key={t} className={`rounded px-1.5 py-0.5 text-xs font-semibold ${c}`}>
          {t}
        </span>
      ))}
    </span>
  );
}

function Pager({ total, offset, limit, onChange }: { total: number; offset: number; limit: number; onChange: (o: number) => void }) {
  if (total <= limit) return null;
  return (
    <div className="mt-4 flex items-center gap-4">
      <button className="btn btn-quiet min-h-9" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - limit))}>
        Newer
      </button>
      <span className="text-muted">
        {offset + 1}–{Math.min(total, offset + limit)} of {count(total)}
      </span>
      <button className="btn btn-quiet min-h-9" disabled={offset + limit >= total} onClick={() => onChange(offset + limit)}>
        Older
      </button>
    </div>
  );
}

export function AdminUsersPage() {
  const [params, setParams] = useSearchParams();
  const show = (params.get("show") as UserFilter) || "all";
  const [q, setQ] = useState(params.get("q") ?? "");
  const offset = Number(params.get("offset") ?? 0);
  const users = useAdminUsers(params.get("q") ?? "", show, offset);
  const set = (patch: Record<string, string>) => setParams({ ...Object.fromEntries(params), offset: "0", ...patch });

  return (
    <div>
      <AdminHeader />
      <div className="mt-6 flex flex-wrap items-end gap-4">
        <form
          role="search"
          className="flex w-full max-w-md gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            set({ q: q.trim() });
          }}
        >
          <label htmlFor="user-search" className="sr-only">
            Search by name or email
          </label>
          <input id="user-search" className="field" placeholder="Search by name or email" value={q} onChange={(e) => setQ(e.target.value)} />
          <button className="btn btn-quiet">Search</button>
        </form>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Show">
          {FILTERS.map(([value, label]) => (
            <button
              key={value}
              className={`rounded-md border-[1.5px] px-3 py-1.5 text-sm ${show === value ? "border-eucalypt bg-eucalypt-tint font-semibold" : "border-rule bg-surface hover:border-muted"}`}
              aria-pressed={show === value}
              onClick={() => set({ show: value })}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {users.isPending && <Loading label="Loading users" />}
      {users.isError && (
        <div className="mt-6">
          <ErrorNote error={users.error} title="Users could not be loaded" />
        </div>
      )}
      {users.data && (
        <>
          <p className="mt-6 text-muted">
            {count(users.data.total)} {users.data.total === 1 ? "person" : "people"}
          </p>
          <div className="mt-2 overflow-x-auto">
            <table className="w-full min-w-[46rem] text-left">
              <thead className="text-sm text-muted">
                <tr className="border-b border-rule">
                  <th className="py-2 pr-4 font-medium">Person</th>
                  <th className="py-2 pr-4 font-medium">Status</th>
                  <th className="py-2 pr-4 text-right font-medium">Businesses</th>
                  <th className="py-2 pr-4 text-right font-medium">Simulations</th>
                  <th className="py-2 font-medium">Last log-in</th>
                </tr>
              </thead>
              <tbody>
                {users.data.items.map((u) => (
                  <tr key={u.id} className="border-b border-rule align-top last:border-0 hover:bg-surface">
                    <td className="py-3 pr-4">
                      <Link to={`/admin/users/${u.id}`} className="font-semibold hover:underline">
                        {u.name}
                      </Link>
                      <span className="block text-sm text-muted">{u.email}</span>
                    </td>
                    <td className="py-3 pr-4">
                      <Badges u={u} />
                    </td>
                    <td className="py-3 pr-4 text-right">{count(u.businesses)}</td>
                    <td className="py-3 pr-4 text-right">{count(u.simulations)}</td>
                    <td className="py-3 text-sm">{u.last_login_at ? dateTime(u.last_login_at) : <span className="text-muted">Never</span>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {users.data.items.length === 0 && <p className="py-8 text-muted">No one matches. Try another search or filter.</p>}
          </div>
          <Pager total={users.data.total} offset={offset} limit={50} onChange={(o) => set({ offset: String(o) })} />
        </>
      )}
    </div>
  );
}

export function AuditTable({ userId, limit = 50, showUser = true }: { userId?: string; limit?: number; showUser?: boolean }) {
  const [event, setEvent] = useState("");
  const [offset, setOffset] = useState(0);
  const audit = useAudit(userId, event, offset, limit);
  return (
    <div>
      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label htmlFor={`event-${userId ?? "all"}`} className="label">
            Event
          </label>
          <select
            id={`event-${userId ?? "all"}`}
            className="field w-72"
            value={event}
            onChange={(e) => {
              setEvent(e.target.value);
              setOffset(0);
            }}
          >
            <option value="">All events</option>
            {Object.entries(EVENT_WORDS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
        </div>
      </div>
      {audit.isPending && <Loading label="Loading the audit log" />}
      {audit.isError && <ErrorNote error={audit.error} title="The audit log could not be loaded" />}
      {audit.data && (
        <>
          <div className="mt-4 overflow-x-auto">
            <table className="w-full min-w-[44rem] text-left text-sm">
              <thead className="text-muted">
                <tr className="border-b border-rule">
                  <th className="py-2 pr-4 font-medium">When</th>
                  <th className="py-2 pr-4 font-medium">What happened</th>
                  {showUser && <th className="py-2 pr-4 font-medium">Account</th>}
                  <th className="py-2 pr-4 font-medium">By</th>
                  <th className="py-2 font-medium">From</th>
                </tr>
              </thead>
              <tbody>
                {audit.data.items.map((e) => (
                  <tr key={e.id} className="border-b border-rule align-top last:border-0">
                    <td className="whitespace-nowrap py-2 pr-4">{dateTime(e.at)}</td>
                    <td className={`py-2 pr-4 ${WARNING_EVENTS.has(e.event) ? "font-semibold text-alert" : ""}`}>
                      {eventWords(e.event)}
                      {changeWords(e.detail) && <span className="block font-normal text-muted">{changeWords(e.detail)}</span>}
                    </td>
                    {showUser && (
                      <td className="py-2 pr-4">
                        {e.user_id ? (
                          <Link to={`/admin/users/${e.user_id}`} className="hover:underline">
                            {e.email}
                          </Link>
                        ) : (
                          e.email || <span className="text-muted">–</span>
                        )}
                      </td>
                    )}
                    <td className="py-2 pr-4">{e.actor_email ?? <span className="text-muted">Themselves</span>}</td>
                    <td className="py-2 text-muted">{e.ip || "–"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {audit.data.items.length === 0 && <p className="py-6 text-muted">Nothing recorded yet.</p>}
          </div>
          <Pager total={audit.data.total} offset={offset} limit={limit} onChange={setOffset} />
        </>
      )}
    </div>
  );
}

export function AdminAuditPage() {
  return (
    <div>
      <AdminHeader />
      <p className="mt-6 max-w-2xl text-muted">
        Every sign-up, log-in, failed attempt, account change and admin action, newest first. Failed attempts are in red.
      </p>
      <div className="mt-6">
        <AuditTable />
      </div>
    </div>
  );
}
