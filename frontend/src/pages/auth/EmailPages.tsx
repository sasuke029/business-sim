import { useState, type FormEvent } from "react";
import { Link, useLocation, useSearchParams } from "react-router";
import { useForgotPassword, useMe, useResendVerification, useResetPassword, useVerifyEmail } from "../../api/auth";
import { ApiError } from "../../api/client";
import { ErrorNote } from "../../components/Feedback";
import { Notice, PasswordField, TextField } from "../../components/Fields";
import { passwordRules } from "../../lib/strength";
import { AuthPage } from "./AuthPage";

export function CheckEmailPage() {
  const location = useLocation();
  const email = (location.state as { email?: string } | null)?.email ?? "";
  const resend = useResendVerification();
  return (
    <AuthPage
      title="Check your email"
      intro={
        <>
          We've sent a link to {email ? <strong className="font-semibold text-ink">{email}</strong> : "your email address"}. Open it to confirm your address, then log in. The link
          expires in 24 hours.
        </>
      }
    >
      <div className="space-y-5">
        <p>Nothing there after a few minutes? Check your spam folder, or send it again.</p>
        {resend.isSuccess ? (
          <Notice>{resend.data.detail}</Notice>
        ) : (
          email && (
            <button className="btn btn-quiet" disabled={resend.isPending} onClick={() => resend.mutate(email)}>
              Send the link again
            </button>
          )
        )}
        {resend.isError && <ErrorNote error={resend.error} />}
        <p>
          <Link to="/login" className="link">
            Go to log in
          </Link>
        </p>
      </div>
    </AuthPage>
  );
}

/** Confirming takes a click, so email scanners that open links can't use the token up. */
export function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const verify = useVerifyEmail();
  const me = useMe();
  if (verify.isSuccess) {
    return (
      <AuthPage title="Your email is confirmed">
        <Notice>You can now create businesses and run simulations.</Notice>
        <Link to={me.data ? "/" : "/login"} className="btn btn-primary mt-6">
          {me.data ? "Go to your businesses" : "Log in"}
        </Link>
      </AuthPage>
    );
  }
  return (
    <AuthPage title="Confirm your email address" intro="One click and your account is ready.">
      <div className="space-y-5">
        {!token && <ErrorNote error={new ApiError(400, "This link is missing its code. Open the link from the email again.")} />}
        {verify.isError && <ErrorNote error={verify.error} />}
        {verify.isError && (
          <p>
            <Link to="/login" className="link">
              Log in
            </Link>{" "}
            and use "Send it again" at the top of the page for a new link.
          </p>
        )}
        <button className="btn btn-primary w-full" disabled={!token || verify.isPending} onClick={() => verify.mutate(token)}>
          {verify.isPending ? "Confirming" : "Confirm my email"}
        </button>
      </div>
    </AuthPage>
  );
}

export function ForgotPasswordPage() {
  const forgot = useForgotPassword();
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim())) {
      setError("Enter a valid email address, like name@example.com.");
      return;
    }
    setError("");
    forgot.mutate(email.trim());
  };
  return (
    <AuthPage title="Reset your password" intro="Enter the email you signed up with and we'll send a link to choose a new password.">
      {forgot.isSuccess ? (
        <div className="space-y-5">
          <Notice>{forgot.data.detail}</Notice>
          <Link to="/login" className="link">
            Back to log in
          </Link>
        </div>
      ) : (
        <form onSubmit={submit} noValidate className="space-y-5">
          {forgot.isError && <ErrorNote error={forgot.error} />}
          <TextField label="Email address" type="email" value={email} onChange={setEmail} autoComplete="email" autoFocus error={error} />
          <button className="btn btn-primary w-full" disabled={forgot.isPending}>
            {forgot.isPending ? "Sending" : "Send reset link"}
          </button>
          <Link to="/login" className="link text-sm">
            Back to log in
          </Link>
        </form>
      )}
    </AuthPage>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const reset = useResetPassword();
  const [password, setPassword] = useState("");
  const [again, setAgain] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});
  const submit = (e: FormEvent) => {
    e.preventDefault();
    const m: Record<string, string> = {};
    const rules = passwordRules(password, "", "");
    if (rules.length) m.password = rules[0];
    if (again !== password) m.again = "The two passwords are different.";
    setErrors(m);
    if (!Object.keys(m).length) reset.mutate({ token, password });
  };
  if (reset.isSuccess) {
    return (
      <AuthPage title="Your password is changed">
        <Notice>{reset.data.detail} You've been logged out on every device.</Notice>
        <Link to="/login" className="btn btn-primary mt-6">
          Log in
        </Link>
      </AuthPage>
    );
  }
  const server = reset.error instanceof ApiError ? reset.error : null;
  return (
    <AuthPage title="Choose a new password">
      <form onSubmit={submit} noValidate className="space-y-5">
        {!token && <ErrorNote error={new ApiError(400, "This link is missing its code. Open the link from the email again.")} />}
        {server && server.code !== "weak_password" && <ErrorNote error={server} />}
        {server?.code === "invalid_token" && (
          <Link to="/forgot-password" className="link">
            Ask for a new link
          </Link>
        )}
        <PasswordField
          label="New password"
          value={password}
          onChange={setPassword}
          autoComplete="new-password"
          error={errors.password ?? (server?.code === "weak_password" ? server.problems[0] : undefined)}
          strengthFor={{ email: "", name: "" }}
        />
        <PasswordField label="New password again" value={again} onChange={setAgain} autoComplete="new-password" error={errors.again} />
        <button className="btn btn-primary w-full" disabled={!token || reset.isPending}>
          {reset.isPending ? "Saving" : "Save new password"}
        </button>
      </form>
    </AuthPage>
  );
}
