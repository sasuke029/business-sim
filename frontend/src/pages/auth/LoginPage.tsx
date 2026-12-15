import { useRef, useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { useLogin, useLoginTwoFactor } from "../../api/auth";
import { ErrorNote } from "../../components/Feedback";
import { PasswordField, TextField } from "../../components/Fields";
import { AuthPage } from "./AuthPage";

/** Only go back to pages of this app after logging in, never to another site. */
export function safeNext(next: string | null): string {
  return next && next.startsWith("/") && !next.startsWith("//") ? next : "/";
}

export function LoginPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const login = useLogin();
  const second = useLoginTwoFactor();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [useRecovery, setUseRecovery] = useState(false);
  const [step, setStep] = useState<"password" | "code">("password");
  const [missing, setMissing] = useState<Record<string, string>>({});
  const codeRef = useRef<HTMLInputElement>(null);

  const done = (needsTwoFactorSetup: boolean) => navigate(needsTwoFactorSetup ? "/account/two-factor" : safeNext(params.get("next")), { replace: true });

  const submitPassword = (e: FormEvent) => {
    e.preventDefault();
    const m: Record<string, string> = {};
    if (!email.trim()) m.email = "Enter your email address.";
    if (!password) m.password = "Enter your password.";
    setMissing(m);
    if (Object.keys(m).length) return;
    login.mutate(
      { email: email.trim(), password },
      {
        onSuccess: (r) => {
          if (r.two_factor_required) {
            setStep("code");
            setTimeout(() => codeRef.current?.focus(), 0);
          } else done(!!r.user?.two_factor_required);
        },
      },
    );
  };

  const submitCode = (e: FormEvent) => {
    e.preventDefault();
    if (!code.trim()) {
      setMissing({ code: useRecovery ? "Enter one of your recovery codes." : "Enter the 6-digit code from your app." });
      return;
    }
    setMissing({});
    second.mutate(code.trim(), {
      onSuccess: () => done(false),
      onError: (err) => {
        if ((err as { code?: string }).code === "login_expired") {
          setStep("password");
          setPassword("");
          setCode("");
        }
      },
    });
  };

  if (step === "code") {
    return (
      <AuthPage
        title="Enter your sign-in code"
        intro={useRecovery ? "Type one of the recovery codes you saved when you turned on two-factor sign-in. Each one works once." : "Open your authenticator app and type the 6-digit code it shows for business-sim."}
      >
        <form onSubmit={submitCode} noValidate className="space-y-5">
          {second.isError && <ErrorNote error={second.error} />}
          <div>
            <label htmlFor="code" className="label">
              {useRecovery ? "Recovery code" : "Code"}
            </label>
            <input
              ref={codeRef}
              id="code"
              className={`field ${useRecovery ? "" : "max-w-48 text-xl tracking-[0.3em]"}`}
              value={code}
              onChange={(e) => setCode(useRecovery ? e.target.value : e.target.value.replace(/\D/g, "").slice(0, 6))}
              inputMode={useRecovery ? "text" : "numeric"}
              autoComplete="one-time-code"
              placeholder={useRecovery ? "abcd-2345" : ""}
              aria-invalid={!!missing.code || undefined}
              aria-describedby={missing.code ? "code-error" : undefined}
            />
            {missing.code && (
              <p id="code-error" className="mt-1.5 text-sm font-medium text-alert">
                {missing.code}
              </p>
            )}
          </div>
          <button className="btn btn-primary w-full" disabled={second.isPending}>
            {second.isPending ? "Checking" : "Log in"}
          </button>
          <button
            type="button"
            className="link text-sm"
            onClick={() => {
              setUseRecovery((r) => !r);
              setCode("");
              setTimeout(() => codeRef.current?.focus(), 0);
            }}
          >
            {useRecovery ? "Use a code from your app instead" : "I don't have my phone: use a recovery code"}
          </button>
        </form>
      </AuthPage>
    );
  }

  return (
    <AuthPage
      title="Log in"
      intro={
        <>
          New here?{" "}
          <Link to="/signup" className="link">
            Create an account
          </Link>
          .
        </>
      }
    >
      <form onSubmit={submitPassword} noValidate className="space-y-5">
        {login.isError && <ErrorNote error={login.error} />}
        <TextField label="Email address" type="email" value={email} onChange={setEmail} autoComplete="username" autoFocus error={missing.email} />
        <PasswordField label="Password" value={password} onChange={setPassword} autoComplete="current-password" error={missing.password} />
        <button className="btn btn-primary w-full" disabled={login.isPending}>
          {login.isPending ? "Logging in" : "Log in"}
        </button>
        <p>
          <Link to="/forgot-password" className="link text-sm">
            Forgotten your password?
          </Link>
        </p>
      </form>
    </AuthPage>
  );
}
