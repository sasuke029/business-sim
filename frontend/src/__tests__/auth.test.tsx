import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { PasswordField } from "../components/Fields";
import { changeWords, eventWords } from "../pages/admin/events";
import { safeNext } from "../pages/auth/LoginPage";
import { loadStrength, passwordRules } from "../lib/strength";

describe("password rules", () => {
  it("asks for length, not symbols", () => {
    expect(passwordRules("short", "a@b.com", "A")).toEqual(["Use at least 12 characters. A few unrelated words work well."]);
    expect(passwordRules("copper kettle midnight", "a@b.com", "A")).toEqual([]);
  });
  it("rejects passwords built from the email or name", () => {
    expect(passwordRules("kangaroo-blue-9183", "kangaroo@example.com", "A")[0]).toMatch(/email/);
    expect(passwordRules("matilda-orange-lamp", "m@example.com", "Matilda Jones")[0]).toMatch(/name/);
  });
  it("scores guessable passwords low and phrases high", async () => {
    const check = await loadStrength();
    expect(check("password1234", []).score).toBeLessThan(3);
    expect(check("copper kettle midnight lantern", []).score).toBeGreaterThanOrEqual(3);
  }, 20_000);
});

describe("password field", () => {
  it("shows and hides the password", async () => {
    render(<PasswordField label="Password" value="secret words" onChange={() => {}} autoComplete="current-password" />);
    const input = screen.getByLabelText("Password");
    expect(input).toHaveAttribute("type", "password");
    await userEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(input).toHaveAttribute("type", "text");
    expect(input).toHaveAttribute("autocomplete", "current-password");
  });
});

describe("log-in redirect", () => {
  it("only goes back to pages of this app", () => {
    expect(safeNext("/businesses/1")).toBe("/businesses/1");
    expect(safeNext("https://evil.example")).toBe("/");
    expect(safeNext("//evil.example")).toBe("/");
    expect(safeNext(null)).toBe("/");
  });
});

describe("audit wording", () => {
  it("says what happened in plain words", () => {
    expect(eventWords("login_failed")).toBe("Wrong password");
    expect(eventWords("something_new")).toBe("something new");
    expect(changeWords({ changes: { is_active: false, daily_simulations: 50 } })).toBe("turned off, simulation limit 50");
  });
});
