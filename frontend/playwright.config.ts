import { defineConfig } from "@playwright/test";

// End-to-end tests against a running stack: `docker compose up` (default http://localhost:8080),
// or set E2E_BASE_URL. They read emails from Mailpit and use `docker compose exec` to create the
// test admin. First time only: npx playwright install chromium
export default defineConfig({
  testDir: "e2e",
  globalSetup: "./e2e/global-setup.ts",
  timeout: 180_000,
  retries: 0,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8080",
    trace: "retain-on-failure",
    launchOptions: process.env.E2E_CHROME ? { executablePath: process.env.E2E_CHROME } : {},
  },
});
