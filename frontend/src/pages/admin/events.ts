/** Audit events in plain words. */
export const EVENT_WORDS: Record<string, string> = {
  signup: "Signed up",
  signup_existing_email: "Tried to sign up with an existing email",
  email_verified: "Confirmed their email",
  login: "Logged in",
  login_password_ok: "Password right, waiting for two-factor code",
  login_failed: "Wrong password",
  login_locked: "Paused after too many wrong passwords",
  login_inactive: "Tried to log in while turned off",
  two_factor_failed: "Wrong two-factor code",
  two_factor_too_many: "Too many wrong two-factor codes",
  two_factor_locked: "Two-factor paused after too many codes",
  logout: "Logged out",
  logout_everywhere: "Logged out everywhere",
  password_reset_requested: "Asked for a password reset",
  password_reset: "Reset their password",
  password_changed: "Changed their password",
  password_change_failed: "Wrong current password when changing it",
  two_factor_enabled: "Turned on two-factor",
  two_factor_disabled: "Turned off two-factor",
  recovery_codes_replaced: "Made new recovery codes",
  account_deleted: "Deleted their account",
  admin_updated_user: "Admin changed the account",
  admin_logged_out_user: "Admin logged them out everywhere",
  admin_reset_two_factor: "Admin turned off their two-factor",
  admin_sent_password_reset: "Admin sent a password reset",
  admin_deleted_user: "Admin deleted the account",
  admin_created_from_command_line: "Made an admin from the command line",
  two_factor_reset_from_command_line: "Two-factor turned off from the command line",
};

export const WARNING_EVENTS = new Set(["login_failed", "login_locked", "login_inactive", "two_factor_failed", "two_factor_too_many", "two_factor_locked", "password_change_failed"]);

export function eventWords(e: string): string {
  return EVENT_WORDS[e] ?? e.replace(/_/g, " ");
}

export function changeWords(detail: Record<string, unknown> | null | undefined): string {
  const changes = (detail?.changes ?? null) as Record<string, unknown> | null;
  if (!changes) return "";
  const words: Record<string, (v: unknown) => string> = {
    is_active: (v) => (v ? "turned on" : "turned off"),
    is_admin: (v) => (v ? "made an admin" : "no longer an admin"),
    email_verified: (v) => (v ? "email marked confirmed" : "email marked unconfirmed"),
    daily_simulations: (v) => `simulation limit ${v ?? "default"}`,
    daily_impressions: (v) => `first-impressions limit ${v ?? "default"}`,
    name: (v) => `name changed to ${v}`,
  };
  return Object.entries(changes)
    .map(([k, v]) => words[k]?.(v) ?? k)
    .join(", ");
}
