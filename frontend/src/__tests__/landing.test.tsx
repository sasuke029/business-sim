import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { ThemeToggle } from "../components/ThemeToggle";
import { RESIDENTS, WEEKS } from "../landing/exampleRun";
import { Street } from "../landing/Street";

describe("welcome page", () => {
  it("the street can be paused and played again", async () => {
    render(<Street />);
    expect(screen.getByRole("img", { name: /shopping strip over one day/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Pause the street" }));
    expect(screen.getByRole("button", { name: "Play the street" })).toBeInTheDocument();
  });

  it("the light switch flips the theme and says what it will do next", async () => {
    document.documentElement.setAttribute("data-theme", "light");
    render(<ThemeToggle />);
    await userEvent.click(screen.getByRole("button", { name: "Lights off" }));
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");
    expect(screen.getByRole("button", { name: "Lights on" })).toBeInTheDocument();
  });

  it("the demo data covers 12 weeks and three weeks per resident", () => {
    expect(WEEKS).toHaveLength(12);
    expect(RESIDENTS.length % 3).toBe(0);
    expect(RESIDENTS).toMatch(/^[1-9abcz]+$/);
  });
});
