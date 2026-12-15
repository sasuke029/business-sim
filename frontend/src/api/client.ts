import createClient, { type Middleware } from "openapi-fetch";
import type { components, paths } from "./schema";

export type Schemas = components["schemas"];
export type BusinessOut = Schemas["BusinessOut"];
export type SimulationOut = Schemas["SimulationOut"];
export type ImpressionsOut = Schemas["ImpressionsOut"];
export type Person = Schemas["Person"];
export type PeopleOut = Schemas["PeopleOut"];
export type AgentOut = Schemas["AgentOut"];
export type SimulationIn = Schemas["SimulationIn"];
export type Me = Schemas["MeOut"];
export type AdminUser = Schemas["AdminUserOut"];
export type AdminUserDetail = Schemas["AdminUserDetail"];
export type AuditEntry = Schemas["AuditOut"];
export type Suburb = Schemas["SuburbOut"];

/** An error from the API: `code` says what kind (not_logged_in, csrf, weak_password ...),
 * `problems` lists what to fix when the server sent a list. */
export class ApiError extends Error {
  status: number;
  code: string;
  problems: string[];
  constructor(status: number, message: string, problems: string[] = [], code = "") {
    super(message);
    this.status = status;
    this.problems = problems;
    this.code = code;
  }
}

const CSRF_COOKIE = "bizsim_csrf";
const UNSAFE = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function readCookie(name: string): string {
  if (typeof document === "undefined") return "";
  const found = document.cookie.split("; ").find((c) => c.startsWith(`${name}=`));
  return found ? decodeURIComponent(found.slice(name.length + 1)) : "";
}

/** Ask the server for a CSRF cookie (it is tied to the current session). */
export async function refreshCsrf(): Promise<void> {
  await fetch("/api/v1/auth/csrf", { credentials: "same-origin" });
}

// Requests that change something carry the CSRF token from its cookie, which only this site can read.
const csrf: Middleware = {
  async onRequest({ request }) {
    if (!UNSAFE.has(request.method)) return request;
    if (!readCookie(CSRF_COOKIE)) await refreshCsrf();
    request.headers.set("X-CSRF-Token", readCookie(CSRF_COOKIE));
    return request;
  },
};

// Same origin: nginx (production) or Vite (development) passes /api to the API. Cookies go along.
export const api = createClient<paths>({
  baseUrl: typeof window === "undefined" ? "http://localhost" : window.location.origin,
  credentials: "same-origin",
});
api.use(csrf);

type Result<T> = { data?: T; error?: unknown; response: Response };

/** Return the data or throw an ApiError that says what went wrong. */
export async function unwrap<T>(call: Promise<Result<T>>): Promise<T> {
  let result: Result<T>;
  try {
    result = await call;
  } catch {
    throw new ApiError(0, "The server could not be reached. Check your connection, then try again.", [], "offline");
  }
  const { data, error, response } = result;
  if (response.ok && data !== undefined) return data;
  const body = (error ?? {}) as { detail?: unknown; problems?: string[]; code?: string };
  let message = `The server answered ${response.status}.`;
  let problems = body.problems ?? [];
  if (typeof body.detail === "string") message = body.detail;
  else if (Array.isArray(body.detail)) {
    message = "Some values are not valid.";
    problems = body.detail.map((d: { loc?: string[]; msg?: string }) => `${(d.loc ?? []).slice(1).join(".")}: ${d.msg ?? ""}`);
  }
  throw new ApiError(response.status, message, problems, body.code ?? "");
}

/** For requests that change something: like unwrap, but if the CSRF token was out of date
 * (for example after logging in from another tab) it gets a fresh one and tries once more. */
export async function send<T>(make: () => Promise<Result<T>>): Promise<T> {
  try {
    return await unwrap(make());
  } catch (e) {
    if (e instanceof ApiError && e.code === "csrf") {
      await refreshCsrf();
      return unwrap(make());
    }
    throw e;
  }
}
