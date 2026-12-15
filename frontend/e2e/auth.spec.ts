import { expect, test } from "@playwright/test";
import { ADMIN, emailLink, logIn, PASSWORD, signUp, totp } from "./helpers";

test("visitors see the welcome page and are sent to log in", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Test a food business/ })).toBeVisible();
  await page.goto("/new");
  await expect(page).toHaveURL(/\/login\?next=%2Fnew/);
});

test("sign-up checks the password and needs the email confirmed", async ({ page }) => {
  const email = `signup.${Date.now()}@example.com`;
  await page.goto("/signup");
  await page.getByLabel("Your name").fill("Sam Signup");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("password1234");
  await expect(page.getByText(/easy to guess/i).first()).toBeVisible();
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByText(/too easy to guess/)).toBeVisible();

  await page.getByLabel("Password", { exact: true }).fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();

  // Logged in but unconfirmed: the banner says so and saving a business is refused.
  await logIn(page, email);
  await expect(page.getByText("Confirm your email to create businesses")).toBeVisible();
  await page.goto(await emailLink(email, "/verify-email"));
  await page.getByRole("button", { name: "Confirm my email" }).click();
  await expect(page.getByRole("heading", { name: "Your email is confirmed" })).toBeVisible();
  await page.goto("/");
  await expect(page.getByText("Confirm your email to create businesses")).toBeHidden();
});

test("wrong passwords get one message, then a pause", async ({ page }) => {
  const email = `wrong.${Date.now()}@example.com`;
  await signUp(page, email);
  await page.getByRole("button", { name: "Log out" }).click();
  for (let i = 0; i < 5; i++) {
    await logIn(page, email, "not the right password");
    await expect(page.getByText("That email and password don't match an account.")).toBeVisible();
  }
  await logIn(page, email);
  await expect(page.getByText(/Too many wrong passwords for this email/)).toBeVisible();
});

test("forgotten password", async ({ page }) => {
  const email = `forgot.${Date.now()}@example.com`;
  await signUp(page, email);
  await page.getByRole("button", { name: "Log out" }).click();
  await page.goto("/forgot-password");
  await page.getByLabel("Email address").fill(email);
  await page.getByRole("button", { name: "Send reset link" }).click();
  await expect(page.getByText(/we've sent a link/)).toBeVisible();
  await page.goto(await emailLink(email, "/reset-password"));
  await page.getByLabel("New password", { exact: true }).fill("harbour violet tram scaffold");
  await page.getByLabel("New password again").fill("harbour violet tram scaffold");
  await page.getByRole("button", { name: "Save new password" }).click();
  await expect(page.getByRole("heading", { name: "Your password is changed" })).toBeVisible();
  await logIn(page, email, "harbour violet tram scaffold");
  await expect(page.getByRole("heading", { name: "Your businesses" })).toBeVisible();
});

test("the admin sets up two-factor, then manages a user", async ({ page, browser }) => {
  // A user to manage, in their own browser.
  const userEmail = `managed.${Date.now()}@example.com`;
  const userPage = await (await browser.newContext()).newPage();
  await signUp(userPage, userEmail, "Managed Person");

  // The admin is sent to set up two-factor before anything else.
  await logIn(page, ADMIN.email);
  await expect(page.getByRole("heading", { name: "Turn on two-factor sign-in" })).toBeVisible();
  await page.goto("/admin");
  await expect(page).toHaveURL(/\/account\/two-factor/);
  await page.getByRole("button", { name: "Set up two-factor sign-in" }).click();
  await expect(page.getByRole("img", { name: /QR code/ })).toBeVisible();
  await page.getByRole("button", { name: /Type a key instead/ }).click();
  const secret = ((await page.getByText(/^Key:/).textContent()) ?? "").replace("Key:", "").replace(/Choose.*/, "").replace(/\s/g, "");
  await page.getByLabel("Type the 6-digit code the app shows.").fill(await totp(secret));
  await page.getByRole("button", { name: "Turn on two-factor sign-in" }).click();
  await expect(page.getByRole("list", { name: "Recovery codes" }).getByRole("listitem")).toHaveCount(10);
  await page.getByLabel(/I've saved my recovery codes/).check();
  await page.getByRole("button", { name: "Done" }).click();

  // Logging in again now needs a code.
  await page.getByRole("button", { name: "Log out" }).click();
  await logIn(page, ADMIN.email);
  await expect(page.getByRole("heading", { name: "Enter your sign-in code" })).toBeVisible();
  await page.getByLabel("Code").fill(await totp(secret));
  await page.getByRole("button", { name: "Log in" }).click();
  await expect(page.getByRole("heading", { name: "Your businesses" })).toBeVisible();

  // Find the user, lower their limit, turn them off.
  await page.getByRole("link", { name: "Admin", exact: true }).click();
  await page.getByLabel("Search by name or email").fill(userEmail);
  await page.getByRole("button", { name: "Search" }).click();
  await expect(page.getByText("1 person", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Managed Person" }).click();
  await page.getByLabel("Simulations per 24 hours").fill("3");
  await page.getByRole("button", { name: "Save limits" }).click();
  await expect(page.getByText("Limits saved.")).toBeVisible();
  await page.getByRole("button", { name: "Turn account off" }).click();
  await page.getByRole("button", { name: "Yes, turn account off" }).click();
  await expect(page.getByText(/turned off/).first()).toBeVisible();

  // Their browser is logged out at once.
  await userPage.goto("/account");
  await expect(userPage).toHaveURL(/\/login/);
  await logIn(userPage, userEmail);
  await expect(userPage.getByText("This account has been turned off.")).toBeVisible();

  // And it's all in the audit log.
  await page.getByRole("link", { name: "Admin", exact: true }).click();
  await page.getByRole("link", { name: "Audit log" }).click();
  const log = page.getByRole("table");
  await expect(log.getByRole("cell", { name: /Admin changed the account/ }).first()).toBeVisible();
  await expect(log.getByRole("cell", { name: "Tried to log in while turned off" }).first()).toBeVisible();
});
