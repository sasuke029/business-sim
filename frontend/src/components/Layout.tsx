import { createContext, useContext, useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, ScrollRestoration, useLocation, useNavigate } from "react-router";
import { useLogout, useMe, useResendVerification } from "../api/auth";
import { AuthWatcher } from "./Guards";
import { ThemeToggle } from "./ThemeToggle";

/*
  The welcome page draws its own full-width sections and needs links to them in the header,
  so it asks the layout to drop the page container and show the section links.
*/
type Chrome = { landing: boolean; setLanding: (on: boolean) => void };
const ChromeContext = createContext<Chrome>({ landing: false, setLanding: () => {} });

/** Call from the welcome page: full-width main, section links in the header, the long footer. */
export function useLandingChrome() {
  const { setLanding } = useContext(ChromeContext);
  useLayoutEffect(() => {
    setLanding(true);
    return () => setLanding(false);
  }, [setLanding]);
}

/** Sections of the welcome page, in order, for the header and footer. */
export const LANDING_SECTIONS = [
  ["#how", "How it works"],
  ["#demo", "12-week demo"],
  ["#pricing", "Pricing"],
  ["#faq", "Questions"],
] as const;

function Mark() {
  // Nine residents; two of them bought.
  const dots = [0, 1, 2, 3, 4, 5, 6, 7, 8];
  return (
    <svg viewBox="0 0 22 22" className="h-5 w-5" aria-hidden="true">
      {dots.map((i) => (
        <circle key={i} cx={4 + (i % 3) * 7} cy={4 + Math.floor(i / 3) * 7} r={2.6} fill={i === 4 || i === 6 ? "var(--color-bought)" : "var(--color-eucalypt)"} />
      ))}
    </svg>
  );
}

export function Layout({ crashed = false }: { crashed?: boolean }) {
  const [landing, setLanding] = useState(false);
  const wide = landing && !crashed;
  return (
    <ChromeContext.Provider value={{ landing, setLanding }}>
      <div className="flex min-h-screen flex-col">
        <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-50 focus:rounded focus:bg-surface focus:px-3 focus:py-2">
          Skip to content
        </a>
        <header className={`bg-surface ${wide ? "sticky top-0 z-40 border-b-2 border-ink" : "border-b border-rule"}`}>
          <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-5">
            <Link to="/" className="wide flex shrink-0 items-center gap-2 whitespace-nowrap text-base font-semibold tracking-tight sm:text-lg">
              <Mark />
              business-sim
            </Link>
            <Nav landing={wide} />
          </div>
        </header>
        <VerifyBanner />
        <main id="main" className={wide ? "w-full flex-1" : "mx-auto w-full max-w-6xl flex-1 px-5 pb-20 pt-8 sm:pt-12"}>
          {crashed ? (
            <div className="max-w-xl">
              <h1 className="wide text-3xl font-bold">This page stopped working</h1>
              <p className="mt-3 text-muted">Something in the page broke while showing your data. Reload to try again, or go back to your businesses.</p>
              <Link to="/" className="btn btn-quiet mt-6">
                Back to your businesses
              </Link>
            </div>
          ) : (
            <Outlet />
          )}
        </main>
        {wide ? (
          <LandingFooter />
        ) : (
          <footer className="border-t border-rule">
            <p className="mx-auto max-w-6xl px-5 py-6 text-sm text-muted">
              2,000 synthetic NSW residents built from the 2021 Census and ABS spending data. Results are estimates to test ideas with, not forecasts.
            </p>
          </footer>
        )}
        <AuthWatcher />
        <ScrollRestoration />
      </div>
    </ChromeContext.Provider>
  );
}

function LandingFooter() {
  return (
    <footer className="border-t-2 border-ink bg-surface">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 py-12 sm:grid-cols-2 lg:grid-cols-[2fr_1fr_1fr_1.5fr]">
        <div className="max-w-sm">
          <Link to="/" className="wide inline-flex items-center gap-2 text-lg font-semibold tracking-tight">
            <Mark />
            business-sim
          </Link>
          <p className="mt-3 text-sm text-muted">
            Test a food business on 2,000 synthetic NSW residents before you open. Results are estimates to compare ideas with, not forecasts.
          </p>
        </div>
        <nav aria-label="This page">
          <h2 className="text-sm font-semibold">On this page</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {LANDING_SECTIONS.map(([href, text]) => (
              <li key={href}>
                <a href={href} className="text-muted hover:text-ink">
                  {text}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <nav aria-label="Account">
          <h2 className="text-sm font-semibold">Account</h2>
          <ul className="mt-3 space-y-2 text-sm">
            <li>
              <Link to="/signup" className="text-muted hover:text-ink">
                Create a free account
              </Link>
            </li>
            <li>
              <Link to="/login" className="text-muted hover:text-ink">
                Log in
              </Link>
            </li>
            <li>
              <Link to="/forgot-password" className="text-muted hover:text-ink">
                Reset your password
              </Link>
            </li>
          </ul>
        </nav>
        <div>
          <h2 className="text-sm font-semibold">Data</h2>
          <p className="mt-3 text-sm text-muted">
            Australian Bureau of Statistics: 2021 Census, Household Expenditure Survey 2015-16 and Consumer Price Index, used under CC BY 4.0. Cuisine
            preferences from Roy Morgan.
          </p>
        </div>
      </div>
    </footer>
  );
}

const navLink = ({ isActive }: { isActive: boolean }) => `px-1 ${isActive ? "font-semibold" : "text-muted hover:text-ink"}`;

function Nav({ landing }: { landing: boolean }) {
  const me = useMe();
  const logout = useLogout();
  const navigate = useNavigate();
  if (me.isPending) return <ThemeToggle />;
  if (!me.data) {
    return (
      <nav className="flex items-center gap-1 sm:gap-4" aria-label="Main">
        {landing && (
          <ul className="hidden items-center gap-5 lg:flex">
            {LANDING_SECTIONS.map(([href, text]) => (
              <li key={href}>
                <a href={href} className="text-muted transition-colors duration-150 hover:text-ink">
                  {text}
                </a>
              </li>
            ))}
          </ul>
        )}
        <NavLink to="/login" className={(a) => `${landing ? "hidden sm:block" : ""} ${navLink(a)}`}>
          Log in
        </NavLink>
        <Link to="/signup" className="btn btn-primary min-h-10 whitespace-nowrap px-4">
          Sign up
        </Link>
        <span className="hidden sm:inline-flex">
          <ThemeToggle />
        </span>
        {landing && <LandingMenu />}
      </nav>
    );
  }
  return (
    <nav className="flex items-center gap-2.5 sm:gap-5" aria-label="Main">
      <NavLink to="/" end className={(a) => `hidden md:block ${navLink(a)}`}>
        Your businesses
      </NavLink>
      {me.data.is_admin && (
        <NavLink to="/admin" className={navLink}>
          Admin
        </NavLink>
      )}
      <NavLink to="/account" className={(a) => `max-w-36 truncate ${navLink(a)}`} aria-label={`Your account (${me.data.name})`}>
        {me.data.name.split(" ")[0]}
      </NavLink>
      <button className="whitespace-nowrap px-1 text-muted hover:text-ink" onClick={() => logout.mutate(undefined, { onSettled: () => navigate("/login") })}>
        Log out
      </button>
      <Link to="/new" className="btn btn-primary hidden min-h-10 px-4 sm:inline-flex">
        New business
      </Link>
      <span className="hidden sm:inline-flex">
        <ThemeToggle />
      </span>
    </nav>
  );
}

/** On narrow screens the welcome page's section links (and Log in) collapse into this menu. */
function LandingMenu() {
  const [open, setOpen] = useState(false);
  const id = useId();
  const button = useRef<HTMLButtonElement>(null);
  const panel = useRef<HTMLDivElement>(null);
  const location = useLocation();

  useEffect(() => setOpen(false), [location.hash]);
  useEffect(() => {
    if (!open) return;
    panel.current?.querySelector<HTMLElement>("a")?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setOpen(false);
        button.current?.focus();
      }
    };
    const onClick = (e: MouseEvent) => {
      if (!panel.current?.contains(e.target as Node) && !button.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [open]);

  return (
    <div className="lg:hidden">
      <button
        ref={button}
        type="button"
        className="min-h-11 rounded-[4px] px-2 font-semibold text-ink underline decoration-1 underline-offset-4 transition-colors duration-150 hover:decoration-2"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => setOpen((o) => !o)}
      >
        {open ? "Close" : "Menu"}
      </button>
      <div
        ref={panel}
        id={id}
        hidden={!open}
        className="rise absolute inset-x-0 top-full border-b-2 border-ink bg-surface"
        style={{ ["--d" as string]: "0ms", animationDuration: "var(--dur-base)" }}
      >
        <ul className="mx-auto max-w-6xl px-5 py-2">
          {LANDING_SECTIONS.map(([href, text]) => (
            <li key={href}>
              <a href={href} className="flex min-h-12 items-center border-b border-rule text-lg" onClick={() => setOpen(false)}>
                {text}
              </a>
            </li>
          ))}
          <li className="sm:hidden">
            <Link to="/login" className="flex min-h-12 items-center border-b border-rule text-lg">
              Log in
            </Link>
          </li>
          <li className="flex min-h-12 items-center justify-between sm:hidden">
            <span className="text-lg">Appearance</span>
            <ThemeToggle />
          </li>
        </ul>
      </div>
    </div>
  );
}

function VerifyBanner() {
  const me = useMe();
  const resend = useResendVerification();
  const [sent, setSent] = useState(false);
  if (!me.data || me.data.email_verified) return null;
  return (
    <div className="border-b border-warn-rule bg-warn-tint">
      <p className="mx-auto max-w-6xl px-5 py-3">
        Confirm your email to create businesses and run simulations. We sent a link to <strong className="font-semibold">{me.data.email}</strong>.{" "}
        {sent ? (
          <span className="font-semibold">A new link is on its way.</span>
        ) : (
          <button className="link font-semibold" disabled={resend.isPending} onClick={() => resend.mutate(me.data!.email, { onSuccess: () => setSent(true) })}>
            Send it again
          </button>
        )}
      </p>
    </div>
  );
}
