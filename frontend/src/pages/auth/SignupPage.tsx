import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router";
import { ApiError } from "../../api/client";
import { useSignup } from "../../api/auth";
import { ErrorNote } from "../../components/Feedback";
import { PasswordField, TextField } from "../../components/Fields";
import { loadStrength, passwordRules } from "../../lib/strength";
import { AuthPage } from "./AuthPage";

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function SignupPage() {
  const navigate = useNavigate();
  const signup = useSignup();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<Record<string, string>>({});

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const m: Record<string, string> = {};
    if (!name.trim()) m.name = "Enter your name.";
    if (!EMAIL.test(email.trim())) m.email = "Enter a valid email address, like name@example.com.";
    const rules = passwordRules(password, email.trim(), name.trim());
    if (rules.length) m.password = rules[0];
    else {
      const check = await loadStrength();
      if (check(password, [email, name]).score < 3) m.password = "This password is too easy to guess. Try a longer phrase of unrelated words.";
    }
    setErrors(m);
    if (Object.keys(m).length) {
      document.getElementById(Object.keys(m)[0])?.focus();
      return;
    }
    signup.mutate(
      { name: name.trim(), email: email.trim(), password },
      { onSuccess: () => navigate("/check-email", { state: { email: email.trim() } }) },
    );
  };

  const server = signup.error instanceof ApiError ? signup.error : null;
  const passwordError = errors.password ?? (server?.code === "weak_password" ? server.problems[0] : undefined);
  const emailError = errors.email ?? (server?.problems.find((p) => p.includes("email")) || undefined);

  return (
    <AuthPage
      title="Create your account"
      intro={
        <>
          Already have one?{" "}
          <Link to="/login" className="link">
            Log in
          </Link>
          .
        </>
      }
    >
      <form onSubmit={submit} noValidate className="space-y-5">
        {server && server.code !== "weak_password" && !emailError && <ErrorNote error={server} />}
        <TextField id="name" label="Your name" value={name} onChange={setName} autoComplete="name" maxLength={100} error={errors.name} autoFocus />
        <TextField
          id="email"
          label="Email address"
          type="email"
          value={email}
          onChange={setEmail}
          autoComplete="email"
          maxLength={254}
          error={emailError}
          hint="We'll send a link to confirm it. We don't share it or send newsletters."
        />
        <PasswordField id="password" label="Password" value={password} onChange={setPassword} autoComplete="new-password" error={passwordError} strengthFor={{ email, name }} />
        <button className="btn btn-primary w-full" disabled={signup.isPending}>
          {signup.isPending ? "Creating your account" : "Create account"}
        </button>
        <p className="hint">We also check that your password hasn't appeared in a data breach. Only a short, scrambled fragment of it is used for that check, never the password itself.</p>
      </form>
    </AuthPage>
  );
}
