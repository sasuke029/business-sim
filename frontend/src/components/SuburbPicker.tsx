import { useEffect, useId, useRef, useState, type KeyboardEvent } from "react";
import type { Suburb } from "../api/client";
import { useSuburbSearch } from "../api/hooks";
import { count, words } from "../lib/format";

const MAX = 20;

/** Suburbs in one region (Greater Sydney or regional NSW). Clicking into the box lists the region's
 * biggest suburbs; typing narrows the list. Chosen suburbs show as removable chips. */
export function SuburbPicker({
  value,
  onChange,
  region,
  describedBy,
}: {
  value: Suburb[];
  onChange: (s: Suburb[]) => void;
  region: string;
  describedBy?: string;
}) {
  const id = useId();
  const [text, setText] = useState("");
  const [debounced, setDebounced] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const closing = useRef<ReturnType<typeof setTimeout>>(undefined);
  const openList = () => {
    clearTimeout(closing.current); // coming back before a pending close: stay open
    setOpen(true);
  };
  useEffect(() => () => clearTimeout(closing.current), []);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(text), 180);
    return () => clearTimeout(t);
  }, [text]);

  const typed = text.trim().length >= 2;
  const browsing = !typed;
  const search = useSuburbSearch(debounced, region, true);
  const chosen = new Set(value.map((s) => s.code));
  const options = (search.data ?? []).filter((s) => !chosen.has(s.code));
  const full = value.length >= MAX;
  const showList = open && !full;
  const place = words(region);
  // nothing in this region: is it a suburb in the other one?
  const none =
    typed && !search.isFetching && !!search.data && options.length === 0;
  const elsewhere = useSuburbSearch(
    none ? debounced : "",
    undefined,
  ).data?.find((s) => s.region !== region);

  // keep the highlighted suburb in view when moving through a long list with the keyboard
  const activeCode = showList ? options[active]?.code : undefined;
  useEffect(() => {
    if (activeCode)
      document
        .getElementById(`${id}-${activeCode}`)
        ?.scrollIntoView?.({ block: "nearest" });
  }, [activeCode, id]);

  const pick = (s: Suburb) => {
    onChange([...value, s]);
    setText("");
    setActive(0);
    input.current?.focus();
  };

  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setOpen(true);
      setActive((a) => Math.min(options.length - 1, a + 1));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((a) => Math.max(0, a - 1));
    } else if (e.key === "Enter" && showList && options[active]) {
      e.preventDefault();
      pick(options[active]);
    } else if (e.key === "Escape") {
      setOpen(false);
    } else if (e.key === "Backspace" && !text && value.length) {
      onChange(value.slice(0, -1));
    }
  };

  const noMatch = elsewhere
    ? `${elsewhere.name} is in ${words(elsewhere.region)}. Change “Where” above to choose it.`
    : `No suburb in ${place} matches that.`;
  const status = !showList
    ? ""
    : search.isFetching && !search.data
      ? "Searching"
      : options.length
        ? browsing
          ? `${options.length} biggest suburbs in ${place}. Use the arrow keys and Enter to choose, or type to find others.`
          : `${options.length} suburb${options.length === 1 ? "" : "s"} found. Use the arrow keys and Enter to choose.`
        : typed
          ? noMatch
          : "";

  return (
    <div>
      {value.length > 0 && (
        <ul className="mb-3 flex flex-wrap gap-2" aria-label="Chosen suburbs">
          {value.map((s) => (
            <li
              key={s.code}
              className="inline-flex items-center gap-1 rounded-md border-[1.5px] border-eucalypt bg-eucalypt-tint py-1 pl-3 pr-1"
            >
              <span className="font-semibold">{s.name || s.code}</span>
              {s.adults > 0 && (
                <span className="text-sm text-muted">
                  {count(s.adults)} adults
                </span>
              )}
              <button
                type="button"
                className="ml-1 grid h-7 w-7 place-items-center rounded text-muted hover:bg-surface hover:text-alert"
                onClick={() => {
                  onChange(value.filter((x) => x.code !== s.code));
                  input.current?.focus(); // the button disappears; keep keyboard users in the box
                }}
                aria-label={`Remove ${s.name || s.code}`}
              >
                <svg
                  viewBox="0 0 16 16"
                  className="h-3.5 w-3.5"
                  aria-hidden="true"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                >
                  <path d="M4 4l8 8M12 4l-8 8" />
                </svg>
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="relative">
        <input
          ref={input}
          id="suburb-search"
          className="field"
          role="combobox"
          aria-expanded={showList}
          aria-controls={`${id}-list`}
          aria-autocomplete="list"
          aria-activedescendant={
            showList && options[active]
              ? `${id}-${options[active].code}`
              : undefined
          }
          aria-describedby={describedBy}
          placeholder={
            full
              ? `That's the most (${MAX})`
              : value.length
                ? "Add a neighbouring suburb"
                : `Choose or type a suburb in ${place}`
          }
          value={text}
          disabled={full}
          autoComplete="off"
          onChange={(e) => {
            setText(e.target.value);
            setOpen(true);
            setActive(0);
          }}
          onFocus={openList}
          onClick={openList}
          onBlur={() => {
            closing.current = setTimeout(() => setOpen(false), 120);
          }}
          onKeyDown={onKey}
        />
        {showList && options.length > 0 && (
          <div className="absolute z-20 mt-1 w-full overflow-hidden rounded-md border border-rule bg-surface shadow-lg">
            {browsing && (
              <p
                className="border-b border-rule px-3 py-2 text-sm text-muted"
                aria-hidden="true"
              >
                Biggest suburbs in {place}. Type to find others.
              </p>
            )}
            <ul
              id={`${id}-list`}
              role="listbox"
              aria-label={`Suburbs in ${place}`}
              className="max-h-72 overflow-y-auto py-1"
            >
              {options.map((s, i) => (
                <li
                  key={s.code}
                  id={`${id}-${s.code}`}
                  role="option"
                  aria-selected={i === active}
                  aria-label={`${s.name}, ${count(s.adults)} adults`}
                  className={`flex cursor-pointer justify-between gap-4 px-3 py-2 ${i === active ? "bg-eucalypt-tint" : ""}`}
                  onMouseDown={(e) => e.preventDefault()}
                  onMouseEnter={() => setActive(i)}
                  onClick={() => pick(s)}
                >
                  <span className="font-medium">{s.name}</span>
                  <span className="text-sm text-muted">
                    {count(s.adults)} adults
                  </span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
      <p className="sr-only" role="status" aria-live="polite">
        {status}
      </p>
      {showList && none && <p className="hint mt-1.5">{noMatch}</p>}
    </div>
  );
}
