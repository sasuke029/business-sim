// Password strength, estimated in the browser with zxcvbn (the API checks again with the same
// method and has the final say). The dictionaries are large, so they load only on the pages
// where someone chooses a password.

export interface Strength {
  score: 0 | 1 | 2 | 3 | 4;
  warning: string;
  suggestion: string;
}

type Check = (password: string, inputs: string[]) => Strength;
let loading: Promise<Check> | null = null;

export function loadStrength(): Promise<Check> {
  loading ??= (async () => {
    const [{ ZxcvbnFactory }, common, en] = await Promise.all([
      import("@zxcvbn-ts/core"),
      import("@zxcvbn-ts/language-common"),
      import("@zxcvbn-ts/language-en"),
    ]);
    const factory = new ZxcvbnFactory({
      translations: en.translations,
      graphs: common.adjacencyGraphs,
      dictionary: { ...common.dictionary, ...en.dictionary },
    });
    return (password: string, inputs: string[]) => {
      const r = factory.check(password.slice(0, 100), ["business-sim", "bizsim", "business", "simulation", ...inputs]);
      return { score: r.score as Strength["score"], warning: r.feedback.warning ?? "", suggestion: r.feedback.suggestions[0] ?? "" };
    };
  })();
  return loading;
}

export const STRENGTH_WORDS = ["Very easy to guess", "Easy to guess", "Could be guessed", "Strong", "Very strong"];

/** The rules the API enforces that the browser can check exactly. */
export function passwordRules(password: string, email: string, name: string, minLength = 12): string[] {
  const out: string[] = [];
  const lower = password.toLowerCase();
  if (password.length < minLength) out.push(`Use at least ${minLength} characters. A few unrelated words work well.`);
  if (password.length > 128) out.push("Use at most 128 characters.");
  const local = email.split("@")[0].toLowerCase();
  if (local.length >= 4 && lower.includes(local)) out.push("Don't use your email address in your password.");
  if (name.toLowerCase().split(/\s+/).some((p) => p.length >= 4 && lower.includes(p))) out.push("Don't use your name in your password.");
  return out;
}
