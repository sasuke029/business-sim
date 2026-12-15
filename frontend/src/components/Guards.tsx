import { useQueryClient } from "@tanstack/react-query";
import { useEffect, type ReactNode } from "react";
import { Navigate, useLocation, useNavigate } from "react-router";
import { ApiError } from "../api/client";
import { useMe } from "../api/auth";
import { ErrorNote, Loading } from "./Feedback";

/** Pages for logged-in people. Others go to the log-in page and come back afterwards. */
export function RequireAuth({ children, admin = false }: { children: ReactNode; admin?: boolean }) {
  const me = useMe();
  const location = useLocation();
  if (me.isPending) return <Loading label="Checking who you are" />;
  if (me.isError) return <ErrorNote error={me.error} title="Your account could not be checked" />;
  if (!me.data) return <Navigate to={`/login?next=${encodeURIComponent(location.pathname + location.search)}`} replace />;
  if (me.data.two_factor_required && location.pathname !== "/account/two-factor") return <Navigate to="/account/two-factor" replace />;
  if (admin && !me.data.is_admin) return <Navigate to="/" replace />;
  return <>{children}</>;
}

/** Pages for people who are not logged in (log in, sign up): logged-in people go home. */
export function GuestOnly({ children }: { children: ReactNode }) {
  const me = useMe();
  if (me.isPending) return <Loading label="Checking who you are" />;
  if (me.data) return <Navigate to="/" replace />;
  return <>{children}</>;
}

/** When any request finds the session has ended, or an admin still needs two-factor, act on it. */
export function AuthWatcher() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  useEffect(() => {
    const check = (err: unknown, key?: readonly unknown[]) => {
      if (!(err instanceof ApiError)) return;
      if (err.code === "not_logged_in" && key?.[0] !== "me") qc.setQueryData(["me"], null);
      if (err.code === "two_factor_required") navigate("/account/two-factor");
      if (err.code === "email_not_verified") qc.invalidateQueries({ queryKey: ["me"] });
    };
    const q = qc.getQueryCache().subscribe((e) => e.type === "updated" && check(e.query.state.error, e.query.queryKey));
    const m = qc.getMutationCache().subscribe((e) => e.type === "updated" && check(e.mutation?.state.error));
    return () => {
      q();
      m();
    };
  }, [qc, navigate]);
  return null;
}
