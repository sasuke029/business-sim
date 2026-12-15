import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type ReactNode,
} from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { ApiError } from "../api/client";
import {
  useBusiness,
  useCreateBusiness,
  useOptions,
  useSuburbsByCode,
} from "../api/hooks";
import type { BusinessSpec, Options } from "../api/types";
import { ErrorNote, Loading } from "../components/Feedback";
import { HoursPlate, ShopSign } from "../components/Shopfront";
import { SuburbPicker } from "../components/SuburbPicker";
import {
  areaPicture,
  BLANK,
  checkForm,
  fieldOf,
  fromSpec,
  priceLevel,
  toSpec,
  type AreaPicture,
  type FormState,
  type Row,
} from "../lib/businessForm";
import {
  capitalise,
  count,
  describeBusiness,
  listWords,
  money,
  words,
} from "../lib/format";
import {
  DAYS,
  DAY_NAMES,
  fromWeek,
  type Day,
  type DayHours,
} from "../lib/hours";

export function NewBusinessPage() {
  const [params] = useSearchParams();
  const example = params.get("example");
  const fromId = params.get("from") ?? undefined;
  const options = useOptions();
  const source = useBusiness(fromId);

  if (options.isPending || (fromId && source.isPending))
    return <Loading label="Loading the form" />;
  if (options.isError)
    return (
      <ErrorNote error={options.error} title="The form could not be loaded" />
    );
  if (source.isError)
    return (
      <ErrorNote
        error={source.error}
        title="That business could not be copied"
      />
    );

  let initial: BusinessSpec = BLANK;
  let heading = "Describe your business";
  if (fromId && source.data) {
    initial = {
      ...(source.data.spec as unknown as BusinessSpec),
      name: `${source.data.name} (changed)`,
    };
    heading = `Change a copy of ${source.data.name}`;
  } else if (example && options.data.examples[example]) {
    initial = options.data.examples[example];
    heading = "Describe your business";
  }
  return (
    <BusinessForm
      key={fromId ?? example ?? "blank"}
      options={options.data}
      initial={initial}
      heading={heading}
      fromExample={!!example}
    />
  );
}

function Section({
  title,
  hint,
  children,
}: {
  title: string;
  hint?: string;
  children: ReactNode;
}) {
  return (
    <section className="border-t border-rule pt-7">
      <h2 className="wide text-xl font-bold">{title}</h2>
      {hint && <p className="hint mt-1 max-w-xl text-base">{hint}</p>}
      <div className="mt-5 space-y-5">{children}</div>
    </section>
  );
}

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} className="mt-1.5 text-sm font-medium text-alert">
      {message}
    </p>
  );
}

function Choice({
  name,
  value,
  checked,
  onChange,
  children,
  type = "radio",
}: {
  name: string;
  value: string;
  checked: boolean;
  onChange: () => void;
  children: ReactNode;
  type?: "radio" | "checkbox";
}) {
  return (
    <label
      className={`inline-flex min-h-10 cursor-pointer items-center gap-2 rounded-md border-[1.5px] px-3 py-1.5 has-[:focus-visible]:outline has-[:focus-visible]:outline-3 has-[:focus-visible]:outline-eucalypt ${
        checked
          ? "border-eucalypt bg-eucalypt-tint font-semibold"
          : "border-rule bg-surface hover:border-muted"
      }`}
    >
      <input
        type={type}
        name={name}
        value={value}
        checked={checked}
        onChange={onChange}
        className="sr-only"
      />
      {type === "checkbox" && (
        <span
          aria-hidden="true"
          className={`grid h-4 w-4 place-items-center rounded-sm border-[1.5px] ${checked ? "border-eucalypt bg-eucalypt" : "border-muted"}`}
        >
          {checked && (
            <svg
              viewBox="0 0 12 12"
              className="h-3 w-3"
              fill="none"
              stroke="white"
              strokeWidth="2"
            >
              <path d="M2.5 6.2 5 8.5l4.5-5" />
            </svg>
          )}
        </span>
      )}
      {children}
    </label>
  );
}

function MoneyInput({
  id,
  value,
  onChange,
  invalid,
  describedBy,
  step = "0.5",
  suffix,
}: {
  id: string;
  value: string;
  onChange: (v: string) => void;
  invalid?: boolean;
  describedBy?: string;
  step?: string;
  suffix?: string;
}) {
  return (
    <div className="relative">
      {!suffix && (
        <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-muted">
          $
        </span>
      )}
      <input
        id={id}
        type="number"
        inputMode="decimal"
        min="0"
        step={step}
        className={`field ${suffix ? "pr-9" : "pl-7"}`}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={invalid || undefined}
        aria-describedby={describedBy}
      />
      {suffix && (
        <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 text-muted">
          {suffix}
        </span>
      )}
    </div>
  );
}

function Rows({
  label,
  rows,
  onChange,
  namePlaceholder,
  addLabel,
  idPrefix,
}: {
  label: string;
  rows: Row[];
  onChange: (rows: Row[]) => void;
  namePlaceholder: string;
  addLabel: string;
  idPrefix: string;
}) {
  const set = (i: number, patch: Partial<Row>) =>
    onChange(rows.map((r, j) => (j === i ? { ...r, ...patch } : r)));
  return (
    <div>
      <ul className="space-y-2">
        {rows.map((r, i) => (
          <li
            key={i}
            className="grid grid-cols-[1fr_8rem_auto] items-center gap-2"
          >
            <input
              aria-label={`${label} ${i + 1} name`}
              id={`${idPrefix}-${i}`}
              className="field"
              placeholder={namePlaceholder}
              value={r.name}
              onChange={(e) => set(i, { name: e.target.value })}
            />
            <MoneyInput
              id={`${idPrefix}-${i}-amount`}
              value={r.amount}
              onChange={(v) => set(i, { amount: v })}
            />
            <button
              type="button"
              className="btn px-2 text-muted hover:text-alert"
              onClick={() => onChange(rows.filter((_, j) => j !== i))}
              aria-label={`Remove ${r.name || `row ${i + 1}`}`}
            >
              <svg
                viewBox="0 0 16 16"
                className="h-4 w-4"
                aria-hidden="true"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
              >
                <path d="M4 4l8 8M12 4l-8 8" />
              </svg>
            </button>
          </li>
        ))}
      </ul>
      <button
        type="button"
        className="link mt-3 text-sm font-semibold"
        onClick={() => onChange([...rows, { name: "", amount: "" }])}
      >
        {addLabel}
      </button>
    </div>
  );
}

function HoursEditor({
  form,
  set,
}: {
  form: FormState;
  set: (p: Partial<FormState>) => void;
}) {
  const days: (Day | "all")[] = form.sameHours ? ["all"] : [...DAYS];
  const get = (d: Day | "all") => form.week[d === "all" ? "mon" : d];
  const update = (d: Day | "all", patch: Partial<DayHours>) => {
    const next = { ...form.week };
    for (const day of d === "all" ? DAYS : [d])
      next[day] = { ...next[day], ...patch };
    set({ week: next });
  };
  return (
    <div>
      <label className="inline-flex items-center gap-2">
        <input
          type="checkbox"
          className="h-4 w-4 accent-eucalypt"
          checked={form.sameHours}
          onChange={(e) => {
            const same = e.target.checked;
            set({
              sameHours: same,
              week: same
                ? (Object.fromEntries(
                    DAYS.map((d) => [d, form.week.mon]),
                  ) as FormState["week"])
                : form.week,
            });
          }}
        />
        Same hours every day
      </label>
      <ul className="mt-4 space-y-2">
        {days.map((d) => {
          const h = get(d);
          const label = d === "all" ? "Every day" : DAY_NAMES[d];
          return (
            <li
              key={d}
              className="grid grid-cols-[4.5rem_1fr] items-center gap-3 sm:grid-cols-[5.5rem_9rem_9rem_auto]"
            >
              <span className="font-medium">{label}</span>
              {!h.closed ? (
                <>
                  <input
                    type="time"
                    aria-label={`${label} opens`}
                    className="field"
                    value={h.open}
                    onChange={(e) => update(d, { open: e.target.value })}
                  />
                  <input
                    type="time"
                    aria-label={`${label} closes`}
                    className="field col-start-2 sm:col-start-auto"
                    value={h.close}
                    onChange={(e) => update(d, { close: e.target.value })}
                  />
                </>
              ) : (
                <span className="text-muted sm:col-span-2">Closed</span>
              )}
              <label className="col-start-2 inline-flex items-center gap-2 text-sm sm:col-start-auto">
                <input
                  type="checkbox"
                  className="h-4 w-4 accent-eucalypt"
                  checked={h.closed}
                  onChange={(e) => update(d, { closed: e.target.checked })}
                />
                Closed
              </label>
            </li>
          );
        })}
      </ul>
      <p className="hint mt-3">
        A closing time earlier than the opening time means after midnight.
      </p>
    </div>
  );
}

const PLURAL: Record<string, string> = {
  cafe: "cafes",
  takeaway: "takeaways",
  restaurant: "restaurants",
};

/** What the simulation will use for the area, in one sentence, and a warning if the numbers look unusual. */
function AreaLine({
  area,
  category,
  location,
  places,
}: {
  area: AreaPicture;
  category: string;
  location: string;
  places: string[];
}) {
  const kind = PLURAL[category] ?? `${category}s`;
  const t = area.typical;
  let text: string;
  if (places.length && !area.adultsFromOwner) {
    const rivals = area.competitorsFromOwner
      ? `your ${area.competitors} other ${kind}`
      : `about ${area.competitors} other ${kind}, estimated from the population (one per ${count(t.adults_per_outlet)} adults, the NSW average). Enter the real number below if you know it`;
    text = `The simulation will use the 2021 Census for ${listWords(places)}: ${count(area.censusAdults)} adults aged 15 and over, with their real mix of ages, incomes, jobs, households and birthplaces; and ${rivals}.`;
  } else if (places.length && area.adultsFromOwner) {
    text = `The simulation will use your ${count(area.adults)} adults, with the mix of people in ${listWords(places)} from the 2021 Census.`;
  } else if (area.adultsFromOwner && area.competitorsFromOwner)
    text = `The simulation will use your numbers: ${count(area.adults)} adults and ${area.competitors} other ${kind}.`;
  else if (area.adultsFromOwner)
    text = `The simulation will use your ${count(area.adults)} adults, and the typical ${t.competitors} other ${kind} for ${words(location)}.`;
  else if (area.competitorsFromOwner)
    text = `The simulation will use your ${area.competitors} other ${kind}. Without a population it assumes the NSW average of ${count(t.adults_per_outlet)} adults per ${category}, so about ${count(area.adults)} adults.`;
  else
    text = `Left empty, the simulation uses a typical ${category} in ${words(location)}: ${t.competitors} others nearby and about ${count(t.adults)} adults (${t.competitors + 1} ${kind} × ${count(t.adults_per_outlet)}, the NSW average). That's an average, not your real area.`;
  return (
    <div className="space-y-3">
      <p className="text-muted">{text}</p>
      {area.unusual && (
        <p
          className="note-warn"
          role="status"
        >
          That's about {count(Math.round(area.perOutlet))} adults for each{" "}
          {category}, {area.unusual === "sparse" ? "far more" : "far fewer"}{" "}
          than the NSW average of {count(t.adults_per_outlet)}. Check both
          numbers: "within reach" usually means within about 10 minutes. You can
          still save it; the results will follow these numbers
          {area.unusual === "sparse"
            ? ", and nothing stops sales growing beyond what one kitchen could really make"
            : ""}
          .
        </p>
      )}
    </div>
  );
}

function BusinessForm({
  options,
  initial,
  heading,
  fromExample,
}: {
  options: Options;
  initial: BusinessSpec;
  heading: string;
  fromExample: boolean;
}) {
  const navigate = useNavigate();
  const create = useCreateBusiness();
  const [form, setForm] = useState<FormState>(() => fromSpec(initial));
  const [checked, setChecked] = useState(false);
  const summaryRef = useRef<HTMLDivElement>(null);
  const set = (patch: Partial<FormState>) =>
    setForm((f) => ({ ...f, ...patch }));
  const [movedNote, setMovedNote] = useState("");
  // suburbs belong to one location: switching location drops the ones from the other
  const setLocation = (location: string) => {
    const other = form.suburbs.filter((s) => s.region && s.region !== location);
    set({ location, suburbs: form.suburbs.filter((s) => !other.includes(s)) });
    setMovedNote(
      other.length
        ? `Removed ${listWords(other.map((s) => s.name))}: ${other.length === 1 ? "it's" : "they're"} in ${words(other[0].region)}, not ${words(location)}.`
        : "",
    );
  };

  // a copied business only has suburb codes: fill in their names and populations
  const missing = form.suburbs.filter((s) => !s.name).map((s) => s.code);
  const lookup = useSuburbsByCode(missing.length ? missing : null);
  useEffect(() => {
    if (!lookup.data) return;
    const byCode = new Map(lookup.data.map((s) => [s.code, s]));
    setForm((f) => ({
      ...f,
      suburbs: f.suburbs.map((s) => byCode.get(s.code) ?? s),
    }));
  }, [lookup.data]);

  const local = checked ? checkForm(form) : {};
  const serverProblems =
    create.error instanceof ApiError ? create.error.problems : [];
  const fieldProblems: Record<string, string> = { ...local };
  for (const p of serverProblems) {
    const f = fieldOf(p);
    if (f && !fieldProblems[f])
      fieldProblems[f] = capitalise(p.replace(/_/g, " "));
  }
  const err = (k: string) => fieldProblems[k];
  const describe = (k: string) => (fieldProblems[k] ? `${k}-error` : undefined);

  const spend = Number(form.spend);
  const price = priceLevel(options, form.category, spend);
  const area = areaPicture(options, form);
  const totalCosts = form.costs.reduce(
    (s, r) => s + (Number(r.amount) || 0),
    0,
  );
  const hours = useMemo(
    () =>
      fromWeek(
        form.sameHours
          ? (Object.fromEntries(
              DAYS.map((d) => [d, form.week.mon]),
            ) as FormState["week"])
          : form.week,
      ),
    [form.week, form.sameHours],
  );

  useEffect(() => {
    if (create.isError) summaryRef.current?.focus();
  }, [create.isError, create.error]);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    setChecked(true);
    const problems = checkForm(form);
    if (Object.keys(problems).length) {
      const first = Object.keys(problems)[0];
      document.getElementById(first === "hours" ? "hours" : first)?.focus();
      return;
    }
    create.mutate(toSpec(form), {
      onSuccess: (b) => navigate(`/businesses/${b.id}`),
    });
  };

  const toggle = (list: string[], value: string) =>
    list.includes(value) ? list.filter((v) => v !== value) : [...list, value];

  return (
    <form
      onSubmit={submit}
      noValidate
      className="grid gap-12 lg:grid-cols-[minmax(0,1fr)_20rem]"
    >
      <div className="min-w-0 max-w-2xl space-y-10">
        <div>
          <Link to="/" className="link text-sm">
            Your businesses
          </Link>
          <h1 className="wide mt-2 text-[clamp(1.9rem,4vw,2.6rem)] font-bold leading-tight">
            {heading}
          </h1>
          <p className="mt-3 text-muted">
            {fromExample
              ? "This is filled in from an example. Change anything that's different about yours."
              : "The more it matches what you'd really open, the more useful the results are."}
          </p>
        </div>

        {(create.isError || Object.keys(local).length > 0) && (
          <div ref={summaryRef} tabIndex={-1}>
            {create.isError ? (
              <ErrorNote
                error={create.error}
                title="The business could not be saved"
              />
            ) : (
              <ErrorNote
                error={
                  new ApiError(
                    0,
                    "Fix these before saving:",
                    Object.values(local),
                  )
                }
              />
            )}
          </div>
        )}

        <Section title="The basics">
          <div>
            <label htmlFor="name" className="label">
              Business name
            </label>
            <input
              id="name"
              className="field"
              value={form.name}
              onChange={(e) => set({ name: e.target.value })}
              aria-invalid={!!err("name") || undefined}
              aria-describedby={describe("name")}
              autoComplete="off"
            />
            <FieldError id="name-error" message={err("name")} />
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label htmlFor="category" className="label">
                Kind of place
              </label>
              <select
                id="category"
                className="field"
                value={form.category}
                onChange={(e) => set({ category: e.target.value })}
              >
                {Object.keys(options.categories).map((c) => (
                  <option key={c} value={c}>
                    {capitalise(c)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="cuisine" className="label">
                Food
              </label>
              <select
                id="cuisine"
                className="field"
                value={form.cuisine}
                onChange={(e) => set({ cuisine: e.target.value })}
              >
                {options.cuisines.map((c) => (
                  <option key={c} value={c}>
                    {capitalise(words(c))}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <fieldset>
            <legend className="label">Where</legend>
            <div className="flex flex-wrap gap-2">
              {options.locations.map((l) => (
                <Choice
                  key={l}
                  name="location"
                  value={l}
                  checked={form.location === l}
                  onChange={() => setLocation(l)}
                >
                  {capitalise(words(l))}
                </Choice>
              ))}
            </div>
            <p className="hint mt-1.5">
              The suburbs you can choose below follow this. Greater Sydney is
              the ABS area, so it includes the Central Coast and the Blue
              Mountains; Newcastle and Wollongong are regional NSW.
            </p>
          </fieldset>
          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label htmlFor="spend" className="label">
                Average spend per customer
              </label>
              <MoneyInput
                id="spend"
                value={form.spend}
                onChange={(v) => set({ spend: v })}
                invalid={!!err("spend")}
                describedBy={describe("spend") ?? "spend-hint"}
              />
              <FieldError id="spend-error" message={err("spend")} />
              {!err("spend") && (
                <p id="spend-hint" className="hint mt-1.5">
                  {price
                    ? `A typical ${form.category} customer spends ${money(price.reference, true)}, so this is ${price.level}-priced.`
                    : "What one person spends on a typical visit."}
                </p>
              )}
            </div>
            <fieldset>
              <legend className="label">
                How good is the food and service?
              </legend>
              <div className="flex flex-wrap gap-2">
                {options.quality.map((q) => (
                  <Choice
                    key={q}
                    name="quality"
                    value={q}
                    checked={form.quality === q}
                    onChange={() => set({ quality: q })}
                  >
                    {capitalise(q)}
                  </Choice>
                ))}
              </div>
              <p className="hint mt-1.5">
                Your honest expectation. Results depend on this more than
                anything else.
              </p>
            </fieldset>
          </div>
          <div>
            <label htmlFor="description" className="label">
              Description
            </label>
            <textarea
              id="description"
              rows={3}
              className="field py-2"
              value={form.description}
              onChange={(e) => set({ description: e.target.value })}
              maxLength={500}
              aria-describedby="description-hint"
            />
            <p id="description-hint" className="hint mt-1.5">
              One or two sentences, as you'd say it to a passer-by. Only used
              when you ask residents for first impressions.
            </p>
          </div>
        </Section>

        <Section
          title="Your area"
          hint="Where your customers live and how many competitors are around you. These change the results more than almost anything else."
        >
          <div>
            <label htmlFor="suburb-search" className="label">
              Suburbs your customers come from
            </label>
            <SuburbPicker
              value={form.suburbs}
              onChange={(suburbs) => {
                set({ suburbs });
                setMovedNote("");
              }}
              region={form.location}
              describedBy="suburbs-hint"
            />
            <p
              className="mt-1.5 text-sm font-medium text-ink empty:mt-0"
              role="status"
              aria-live="polite"
            >
              {movedNote}
            </p>
            <p id="suburbs-hint" className="hint mt-1.5">
              Add your own suburb and the neighbouring ones within about 10
              minutes. Each uses its 2021 Census population and mix of people.
              Leave it empty to use a typical area instead.
            </p>
          </div>
          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label htmlFor="adults" className="label">
                Adults living within reach
              </label>
              <input
                id="adults"
                type="number"
                inputMode="numeric"
                min="100"
                max="1000000"
                step="100"
                className="field"
                value={form.adults}
                onChange={(e) => set({ adults: e.target.value })}
                placeholder={
                  area
                    ? area.censusAdults
                      ? `Census: ${count(area.censusAdults)}`
                      : `Typical: ${count(area.typical.adults)}`
                    : ""
                }
                aria-invalid={!!err("adults") || undefined}
                aria-describedby={describe("adults") ?? "adults-hint"}
              />
              <FieldError id="adults-error" message={err("adults")} />
              {!err("adults") && (
                <p id="adults-hint" className="hint mt-1.5">
                  {form.suburbs.length
                    ? "Leave empty to use the Census figure for your suburbs. Fill it in only if you know better."
                    : "People aged 15 and over within about 10 minutes. The ABS Census QuickStats page for your suburb or town gives this."}
                </p>
              )}
            </div>
            <div>
              <label htmlFor="competitors" className="label">
                Other {PLURAL[form.category] ?? "places"} nearby
              </label>
              <input
                id="competitors"
                type="number"
                inputMode="numeric"
                min="0"
                max="60"
                step="1"
                className="field"
                value={form.competitors}
                onChange={(e) => set({ competitors: e.target.value })}
                placeholder={
                  area
                    ? area.competitorsEstimated
                      ? `Estimate: ${area.competitors}`
                      : `Typical: ${area.typical.competitors}`
                    : ""
                }
                aria-invalid={!!err("competitors") || undefined}
                aria-describedby={describe("competitors") ?? "competitors-hint"}
              />
              <FieldError id="competitors-error" message={err("competitors")} />
              {!err("competitors") && (
                <p id="competitors-hint" className="hint mt-1.5">
                  Places selling the same kind of food within the same 10
                  minutes. Count them on a map.
                </p>
              )}
            </div>
          </div>
          {area && (
            <AreaLine
              area={area}
              category={form.category}
              location={form.location}
              places={form.suburbs.map((s) => s.name || s.code)}
            />
          )}
        </Section>

        <Section title="Opening hours">
          <div id="hours" tabIndex={-1}>
            <HoursEditor form={form} set={set} />
            <FieldError id="hours-error" message={err("hours")} />
          </div>
        </Section>

        <Section
          title="What you offer"
          hint="Residents who look for these (halal, vegetarian, delivery apps and so on) are more likely to choose you."
        >
          <fieldset>
            <legend className="label">Features</legend>
            <div className="flex flex-wrap gap-2">
              {options.features.map((f) => (
                <Choice
                  key={f}
                  type="checkbox"
                  name="features"
                  value={f}
                  checked={form.features.includes(f)}
                  onChange={() => set({ features: toggle(form.features, f) })}
                >
                  {capitalise(words(f))}
                </Choice>
              ))}
            </div>
          </fieldset>
          <fieldset
            id="channels"
            tabIndex={-1}
            aria-describedby={describe("channels")}
          >
            <legend className="label">Ways to buy</legend>
            <div className="flex flex-wrap gap-2">
              {options.channels.map((c) => (
                <Choice
                  key={c}
                  type="checkbox"
                  name="channels"
                  value={c}
                  checked={form.channels.includes(c)}
                  onChange={() => set({ channels: toggle(form.channels, c) })}
                >
                  {capitalise(words(c))}
                </Choice>
              ))}
            </div>
            <FieldError id="channels-error" message={err("channels")} />
          </fieldset>
          <div id="menu" tabIndex={-1}>
            <p className="label">Sample menu (optional)</p>
            <p className="hint mb-3">
              A few items and prices residents would see. Shown to residents
              when you ask for first impressions.
            </p>
            <Rows
              label="Menu item"
              idPrefix="menu"
              rows={form.menu}
              onChange={(menu) => set({ menu })}
              namePlaceholder="Large pizza"
              addLabel="Add a menu item"
            />
            <FieldError id="menu-error" message={err("menu")} />
          </div>
        </Section>

        <Section
          title="Launch marketing"
          hint="How people first hear about you. Word of mouth starts from your first customers."
        >
          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label htmlFor="launchWeeks" className="label">
                Weeks of launch marketing
              </label>
              <input
                id="launchWeeks"
                type="number"
                min="0"
                max="26"
                className="field"
                value={form.launchWeeks}
                onChange={(e) => set({ launchWeeks: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="flyers" className="label">
                Letterbox flyers, in total
              </label>
              <input
                id="flyers"
                type="number"
                min="0"
                step="500"
                className="field"
                value={form.flyers}
                onChange={(e) => set({ flyers: e.target.value })}
              />
            </div>
            <div>
              <label htmlFor="social" className="label">
                Social media ads per week
              </label>
              <MoneyInput
                id="social"
                step="10"
                value={form.social}
                onChange={(v) => set({ social: v })}
              />
            </div>
            <div>
              <label htmlFor="discount" className="label">
                Opening discount
              </label>
              <MoneyInput
                id="discount"
                step="5"
                suffix="%"
                value={form.discount}
                onChange={(v) => set({ discount: v })}
                invalid={!!err("discount")}
                describedBy={describe("discount")}
              />
              <FieldError id="discount-error" message={err("discount")} />
            </div>
          </div>
          <label className="inline-flex items-center gap-2">
            <input
              type="checkbox"
              className="h-4 w-4 accent-eucalypt"
              checked={form.signage}
              onChange={(e) => set({ signage: e.target.checked })}
            />
            Visible shopfront that people walk past
          </label>
        </Section>

        <Section
          title="Weekly costs (optional)"
          hint="Fixed costs set the break-even line, so you can see whether sales would cover them."
        >
          <div id="costs" tabIndex={-1}>
            <Rows
              label="Cost"
              idPrefix="costs"
              rows={form.costs}
              onChange={(costs) => set({ costs })}
              namePlaceholder="rent"
              addLabel="Add a cost"
            />
            <FieldError id="costs-error" message={err("costs")} />
          </div>
          <div className="max-w-xs">
            <label htmlFor="foodCostPct" className="label">
              Food and packaging cost
            </label>
            <MoneyInput
              id="foodCostPct"
              step="1"
              suffix="% of sales"
              value={form.foodCostPct}
              onChange={(v) => set({ foodCostPct: v })}
              invalid={!!err("foodCostPct")}
              describedBy={describe("foodCostPct") ?? "food-hint"}
            />
            <FieldError id="foodCostPct-error" message={err("foodCostPct")} />
            {!err("foodCostPct") && (
              <p id="food-hint" className="hint mt-1.5">
                Leave empty to use the usual share for this kind of place.
              </p>
            )}
          </div>
        </Section>
      </div>

      <aside className="lg:sticky lg:top-6 lg:self-start" aria-label="Preview">
        <div className="space-y-4">
          <ShopSign name={form.name.trim() || "Your business"} size="medium" />
          <p className="text-muted">
            {describeBusiness(
              form,
              price?.level,
              form.suburbs.map((s) => s.name).filter(Boolean),
            )}
            .
          </p>
          <HoursPlate hours={hours} />
          {totalCosts > 0 && (
            <p>
              Fixed costs{" "}
              <strong className="font-semibold">{money(totalCosts)}</strong> a
              week.
            </p>
          )}
          <button
            type="submit"
            className="btn btn-primary w-full"
            disabled={create.isPending}
          >
            {create.isPending ? "Saving" : "Save business"}
          </button>
          <p className="hint">
            Saving checks everything and shows the local market. You start
            simulations from the next page.
          </p>
        </div>
      </aside>
    </form>
  );
}
