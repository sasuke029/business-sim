import { useEffect, useRef } from "react";
import type { Person } from "../api/client";
import { useAgent } from "../api/hooks";
import { ErrorNote, Loading } from "../components/Feedback";
import { ageWords, capitalise, money, words } from "../lib/format";
import { groupLabel, STATUS, type Status } from "./labels";

interface Card {
  first_name?: string;
  occupation?: string;
  backstory?: string;
  daily_routine?: string;
  food_and_money?: string;
  voice?: string;
}

/** A side panel with one resident's persona card and what they did. */
export function PersonPanel({ person, businessName, onClose }: { person: Person; businessName: string; onClose: () => void }) {
  const agent = useAgent(person.agent_id);
  const closeRef = useRef<HTMLButtonElement>(null);
  const opener = useRef<Element | null>(null);

  useEffect(() => {
    opener.current = document.activeElement;
    closeRef.current?.focus();
    const key = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("keydown", key);
      (opener.current as HTMLElement | null)?.focus?.();
    };
  }, [onClose]);

  const card = (agent.data?.persona ?? {}) as Card;
  const a = (agent.data?.attributes ?? {}) as Record<string, unknown>;
  const did =
    person.status === "bought"
      ? `Bought from ${businessName} ${person.visits === 1 ? "once" : `${person.visits} times`} in the first run.`
      : `${capitalise(STATUS[person.status as Status].sentence)} in the first run.`;
  const facts: [string, string][] = agent.data
    ? [
        ["Household", groupLabel("household", String(a.household_type ?? ""))],
        ["Household income", a.household_income_weekly ? `${money(Number(a.household_income_weekly))} a week` : "–"],
        ["Background", groupLabel("background", String(a.cultural_background ?? "")) || capitalise(words(String(a.cultural_background ?? "")))],
        ["Born in", capitalise(words(String(a.country_of_birth ?? "")))],
        ["Uses delivery apps", a.uses_delivery_apps ? "Yes" : "No"],
        ["Diet", [a.diet_vegetarian ? "vegetarian" : "", a.diet_halal ? "halal" : ""].filter(Boolean).join(", ") || "No restrictions"],
      ]
    : [];

  return (
    <div className="fixed inset-0 z-30 flex justify-end bg-ink/30" onClick={onClose}>
      <aside
        role="dialog"
        aria-modal="true"
        aria-labelledby="person-name"
        className="h-full w-full max-w-md overflow-y-auto bg-surface px-6 py-6 shadow-2xl sm:px-8"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="person-name" className="wide text-3xl font-bold">
              {person.first_name || card.first_name || "Resident"}
            </h2>
            <p className="mt-1 text-muted">
              {capitalise(ageWords(person.age))}, {person.sex}
              {card.occupation ? `, ${card.occupation}` : ""}
            </p>
          </div>
          <button ref={closeRef} className="btn -mr-2 px-2" onClick={onClose} aria-label="Close">
            <svg viewBox="0 0 16 16" className="h-5 w-5" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.8">
              <path d="M3.5 3.5l9 9M12.5 3.5l-9 9" />
            </svg>
          </button>
        </div>
        <p className="mt-5 flex items-center gap-2 rounded-md bg-canvas px-3 py-2 font-medium">
          <svg width="12" height="12" aria-hidden="true">
            <circle cx="6" cy="6" r="5" fill={STATUS[person.status as Status].colour} stroke="var(--color-dot-edge)" strokeWidth={person.status === "no_need" ? 1 : 0} />
          </svg>
          {did}
        </p>
        {agent.isPending && <Loading label="Loading their story" />}
        {agent.isError && (
          <div className="mt-4">
            <ErrorNote error={agent.error} title="Their persona card could not be loaded" />
          </div>
        )}
        {agent.data && (
          <>
            {(
              [
                ["Their story", card.backstory],
                ["A usual day", card.daily_routine],
                ["Food and money", card.food_and_money],
                ["How they talk", card.voice],
              ] as const
            )
              .filter(([, t]) => t)
              .map(([title, text]) => (
                <section key={title} className="mt-6">
                  <h3 className="font-semibold">{title}</h3>
                  <p className="mt-1">{text}</p>
                </section>
              ))}
            <dl className="mt-6 grid grid-cols-2 gap-x-4 gap-y-3 border-t border-rule pt-5">
              {facts.map(([k, v]) => (
                <div key={k}>
                  <dt className="text-sm text-muted">{k}</dt>
                  <dd>{v}</dd>
                </div>
              ))}
            </dl>
            <p className="hint mt-6">Written by a small language model from this resident's Census-based details, then checked against them.</p>
          </>
        )}
      </aside>
    </div>
  );
}
