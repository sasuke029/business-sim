import { execSync } from "node:child_process";
import { createHmac } from "node:crypto";
import { expect, type Page } from "@playwright/test";

export const MAILPIT = process.env.E2E_MAILPIT_URL ?? "http://localhost:8025";
export const PASSWORD = "copper kettle midnight lantern";
export const ADMIN = { email: "admin.e2e@example.com", name: "Admin Person" };

/** Run a command in the Docker stack (the tests need it for the admin and to clear counters). */
export function compose(command: string, input?: string): string {
  return execSync(`docker compose ${command}`, { cwd: "..", input, encoding: "utf8", stdio: ["pipe", "pipe", "pipe"] });
}

/** The newest link to `path` in an email to `to`, read from Mailpit. */
export async function emailLink(to: string, path: string): Promise<string> {
  for (let i = 0; i < 40; i++) {
    const search = await fetch(`${MAILPIT}/api/v1/search?query=${encodeURIComponent(`to:"${to}"`)}`).then((r) => r.json());
    for (const m of search.messages ?? []) {
      const full = await fetch(`${MAILPIT}/api/v1/message/${m.ID}`).then((r) => r.json());
      const found = String(full.Text).match(new RegExp(`https?://[^\\s]+${path.replace("/", "\\/")}\\?token=[\\w-]+`));
      if (found) return found[0];
    }
    await new Promise((r) => setTimeout(r, 500));
  }
  throw new Error(`no email to ${to} with a ${path} link`);
}

function base32(secret: string): Buffer {
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const c of secret.replace(/[\s=]/g, "").toUpperCase()) bits += alphabet.indexOf(c).toString(2).padStart(5, "0");
  return Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2)));
}

const used = new Map<string, number>();

/** A 6-digit code like an authenticator app shows (RFC 6238), never reusing a time step. */
export async function totp(secret: string): Promise<string> {
  let step = Math.floor(Date.now() / 30_000);
  if (used.get(secret) === step) {
    await new Promise((r) => setTimeout(r, 30_000 - (Date.now() % 30_000) + 200));
    step = Math.floor(Date.now() / 30_000);
  }
  used.set(secret, step);
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(step));
  const h = createHmac("sha1", base32(secret)).update(counter).digest();
  const o = h[h.length - 1] & 0xf;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

/** Sign up through the pages, confirm from the email, and log in. */
export async function signUp(page: Page, email: string, name = "Test Person") {
  await page.goto("/signup");
  await page.getByLabel("Your name").fill(name);
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
  await page.goto(await emailLink(email, "/verify-email"));
  await page.getByRole("button", { name: "Confirm my email" }).click();
  await expect(page.getByRole("heading", { name: "Your email is confirmed" })).toBeVisible();
  await logIn(page, email);
}

/** Log in and wait for the server's answer (whatever it is) before going on. */
export async function logIn(page: Page, email: string, password = PASSWORD) {
  await page.goto("/login");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  const answered = page.waitForResponse((r) => r.url().endsWith("/api/v1/auth/login"));
  await page.getByRole("button", { name: "Log in" }).click();
  if ((await answered).ok()) {
    // either into the app, or on to the two-factor step (which stays on /login)
    await Promise.race([
      page.waitForURL((url) => url.pathname !== "/login"),
      page.getByRole("heading", { name: "Enter your sign-in code" }).waitFor(),
    ]);
  }
}
