import { expect, test } from "@playwright/test";
import { signUp } from "./helpers";

test("a business goes from example to results", async ({ page }) => {
  await signUp(page, `owner.${Date.now()}@example.com`, "Olive Owner");
  const name = `Test Pizza ${Date.now()}`;
  await page.goto("/");
  await page.getByRole("link", { name: /Slice of Heaven.*Start from this example/ }).click();

  await expect(page.getByRole("heading", { name: "Describe your business" })).toBeVisible();
  await page.getByLabel("Business name").fill(name);
  await page.getByRole("button", { name: "Save business" }).click();

  // The business page: the sign, the local market, and the run form.
  await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
  await expect(page.getByText(/adults/).first()).toBeVisible();
  await page.getByLabel("Runs").fill("2");
  await page.getByLabel("Weeks").fill("3");
  await page.getByLabel(/Also try prices/).uncheck();
  await page.getByRole("button", { name: "Run simulation" }).click();

  // The worker picks it up; the page polls until the results are ready.
  await expect(page).toHaveURL(/\/simulations\//);
  await expect(page.getByRole("heading", { name: "Who bought" })).toBeVisible({ timeout: 150_000 });
  await expect(page.getByText(/By its last month it sells about \$/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "Sales week by week" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "What these results rest on" })).toBeVisible();

  // Meet a resident.
  const grid = page.getByRole("application", { name: /residents/ });
  await grid.click({ position: { x: 6, y: 6 } });
  const panel = page.getByRole("dialog");
  await expect(panel).toBeVisible();
  await expect(panel.getByText(/in the first run/)).toBeVisible();
  await expect(panel.getByRole("heading", { name: "Their story" })).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(panel).toBeHidden();

  // The simulation is listed on the business page.
  await page.getByRole("link", { name }).click();
  await expect(page.getByRole("heading", { name: "Past simulations" })).toBeVisible();
  await expect(page.getByText("Finished").first()).toBeVisible();
});

test("the form says what to fix", async ({ page }) => {
  await signUp(page, `form.${Date.now()}@example.com`);
  await page.goto("/new");
  await page.getByLabel("Business name").fill("");
  await page.getByRole("button", { name: "Save business" }).click();
  await expect(page.getByText("Give the business a name.").first()).toBeVisible();
  await expect(page.getByLabel("Business name")).toBeFocused();
});

test("unknown links explain themselves", async ({ page }) => {
  await signUp(page, `links.${Date.now()}@example.com`);
  await page.goto("/simulations/00000000-0000-0000-0000-000000000000");
  await expect(page.getByRole("heading", { name: "There is no simulation here" })).toBeVisible();
  await page.goto("/no-such-page");
  await expect(page.getByRole("heading", { name: "There is no page here" })).toBeVisible();
});

test("the area is the owner's when given, and labelled typical when not", async ({ page }) => {
  await signUp(page, `area.${Date.now()}@example.com`);
  await page.goto("/new?example=takeaway_pizza");
  await page.getByLabel("Business name").fill(`Regional ${Date.now()}`);
  await page.locator("label", { hasText: "Regional NSW" }).click();
  await expect(page.getByRole("radio", { name: "Regional NSW" })).toBeChecked();
  await expect(page.getByText(/Left empty, the simulation uses a typical takeaway in regional NSW: 5 others nearby and about 4,950 adults/)).toBeVisible();

  await page.getByLabel("Adults living within reach").fill("120000");
  await page.getByLabel("Other takeaways nearby").fill("2");
  await expect(page.getByText(/That's about 40,000 adults for each takeaway, far more than the NSW average/)).toBeVisible();
  await page.getByLabel("Adults living within reach").fill("12000");
  await expect(page.getByText(/far more than the NSW average/)).toBeHidden();
  await page.getByRole("button", { name: "Save business" }).click();

  await expect(page.getByText(/You said about 12,000 adults live within reach, with 2 other takeaways nearby/)).toBeVisible();
  await expect(page.getByText("12,000 adults, 2 competitors")).toBeVisible();
});

test("a business can draw on real suburbs", async ({ page }) => {
  await signUp(page, `suburbs.${Date.now()}@example.com`);
  await page.goto("/new?example=takeaway_pizza");
  const name = `Hurstville Slice ${Date.now()}`;
  await page.getByLabel("Business name").fill(name);
  const box = page.getByRole("combobox", { name: "Suburbs your customers come from" });
  await box.fill("hurstv");
  await page.getByRole("option", { name: "Hurstville, 27,099 adults" }).click();

  // suburbs follow the location: regional NSW offers Wollongong, not Hurstville
  await page.getByText("Regional NSW", { exact: true }).click();
  await expect(page.getByText("Removed Hurstville: it's in Greater Sydney, not regional NSW.")).toBeVisible();
  await box.click();
  await expect(page.getByRole("listbox", { name: "Suburbs in regional NSW" }).getByRole("option").first()).toBeVisible();
  await box.fill("hurstv");
  await expect(page.getByText("Hurstville is in Greater Sydney. Change “Where” above to choose it.", { exact: true }).last()).toBeVisible();
  await page.getByText("Greater Sydney", { exact: true }).click();
  await box.fill("hurstv");
  await page.getByRole("option", { name: "Hurstville, 27,099 adults" }).click();

  await box.fill("pensh");
  await page.getByRole("option", { name: /^Penshurst, / }).click();
  await expect(page.getByRole("list", { name: "Chosen suburbs" }).getByRole("listitem")).toHaveCount(2);
  await expect(page.getByText(/The simulation will use the 2021 Census for Hurstville and Penshurst: 37,764 adults/)).toBeVisible();
  await page.getByRole("button", { name: "Save business" }).click();

  await expect(page.getByRole("heading", { level: 1, name })).toBeVisible();
  await expect(page.getByText(/Your customers come from Hurstville and Penshurst: 37,764 adults aged 15 and over in the 2021 Census/)).toBeVisible();
  await expect(page.getByText(/estimated from the population/)).toBeVisible();
  await page.getByLabel("Runs").fill("2");
  await page.getByLabel("Weeks").fill("2");
  await page.getByLabel(/Also try prices/).uncheck();
  await page.getByRole("button", { name: "Run simulation" }).click();
  await expect(page.getByRole("heading", { name: "Who bought" })).toBeVisible({ timeout: 150_000 });
  await expect(page.getByText(/reweighted so that together they match Hurstville and Penshurst in the 2021 Census/)).toBeVisible();
  await expect(page.getByRole("cell", { name: "Residents matched to your suburbs" })).toBeVisible();
});
