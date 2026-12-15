import { useEffect, useState } from "react";

type Theme = "light" | "dark";

const media = () => (typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null);

/** The theme in use now: the saved choice on <html>, otherwise the system setting. */
function currentTheme(): Theme {
  const set = document.documentElement.getAttribute("data-theme");
  if (set === "light" || set === "dark") return set;
  return media()?.matches ? "dark" : "light";
}

/**
 * Switches between light and dark and remembers the choice in this browser.
 * A word, not an icon: "Lights off" / "Lights on", like the switch by a shop door.
 */
export function ThemeToggle({ className = "" }: { className?: string }) {
  const [theme, setTheme] = useState<Theme>(() => (typeof document === "undefined" ? "light" : currentTheme()));

  // Follow the system while the visitor hasn't chosen.
  useEffect(() => {
    const m = media();
    if (!m) return;
    const onChange = () => setTheme(currentTheme());
    m.addEventListener("change", onChange);
    return () => m.removeEventListener("change", onChange);
  }, []);

  const next: Theme = theme === "dark" ? "light" : "dark";

  function toggle() {
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("theme", next);
    } catch {
      // Storage can be blocked; the switch still works for this visit.
    }
    setTheme(next);
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-pressed={theme === "dark"}
      className={`min-h-11 whitespace-nowrap rounded-[4px] px-2 text-sm font-semibold text-muted underline decoration-dotted decoration-1 underline-offset-4 transition-colors duration-150 hover:text-ink ${className}`}
    >
      {theme === "dark" ? "Lights on" : "Lights off"}
    </button>
  );
}
