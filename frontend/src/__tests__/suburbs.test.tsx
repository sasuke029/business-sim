import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import type { Suburb } from "../api/client";
import { SuburbPicker } from "../components/SuburbPicker";

const SYD = "greater_sydney";
const ALL: Suburb[] = [
  {
    code: "SAL11971",
    name: "Hurstville",
    adults: 27099,
    people: 31162,
    region: SYD,
  },
  {
    code: "SAL13603",
    name: "South Hurstville",
    adults: 6000,
    people: 7000,
    region: SYD,
  },
  {
    code: "SAL11972",
    name: "Hurstville Grove",
    adults: 2000,
    people: 2400,
    region: SYD,
  },
  {
    code: "SAL14376",
    name: "Wollongong",
    adults: 18672,
    people: 20446,
    region: "rest_of_nsw",
  },
];
// like the API: text narrows by name; a region alone (browse) gives its biggest suburbs
vi.mock("../api/hooks", () => ({
  useSuburbSearch: (text: string, region?: string, browse = false) => {
    const q = text.trim().toLowerCase();
    const pool = ALL.filter((s) => !region || s.region === region);
    if (q.length >= 2)
      return {
        data: pool.filter((s) => s.name.toLowerCase().includes(q)),
        isFetching: false,
      };
    if (browse && region)
      return {
        data: [...pool].sort((a, b) => b.adults - a.adults),
        isFetching: false,
      };
    return { data: undefined, isFetching: false };
  },
}));

function Harness() {
  const [value, setValue] = useState<Suburb[]>([]);
  return (
    <>
      <label htmlFor="suburb-search">Suburbs</label>
      <SuburbPicker value={value} onChange={setValue} region={SYD} />
      <output>{value.map((s) => s.code).join(",")}</output>
    </>
  );
}

describe("suburb picker", () => {
  it("finds suburbs as you type and picks with the keyboard", async () => {
    render(<Harness />);
    const box = screen.getByRole("combobox", { name: "Suburbs" });
    await userEvent.type(box, "hurst");
    await screen.findByRole("listbox");
    expect(screen.getAllByRole("option")).toHaveLength(3);
    await userEvent.keyboard("{ArrowDown}{Enter}"); // the second: South Hurstville
    expect(document.querySelector("output")).toHaveTextContent("SAL13603");
    expect(
      screen.getByRole("list", { name: "Chosen suburbs" }),
    ).toHaveTextContent("South Hurstville");
  });

  it("lists the location's biggest suburbs when you click into the box", async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole("combobox", { name: "Suburbs" }));
    const list = await screen.findByRole("listbox", {
      name: "Suburbs in Greater Sydney",
    });
    expect(list).toBeVisible();
    expect(
      screen.getAllByRole("option").map((o) => o.getAttribute("aria-label")),
    ).toEqual([
      "Hurstville, 27,099 adults",
      "South Hurstville, 6,000 adults",
      "Hurstville Grove, 2,000 adults",
    ]); // Wollongong is regional NSW
    expect(
      screen.getByText(
        "Biggest suburbs in Greater Sydney. Type to find others.",
      ),
    ).toBeVisible();
  });

  it("says when a suburb is in the other location", async () => {
    render(<Harness />);
    await userEvent.type(
      screen.getByRole("combobox", { name: "Suburbs" }),
      "wollon",
    );
    expect(
      await screen.findByText(
        "Wollongong is in regional NSW. Change “Where” above to choose it.",
        { selector: "p.hint" },
      ),
    ).toBeVisible();
    expect(screen.queryByRole("option")).toBeNull();
  });

  it("doesn't offer a suburb twice, and removes with the button or Backspace", async () => {
    render(<Harness />);
    const box = screen.getByRole("combobox", { name: "Suburbs" });
    await userEvent.type(box, "hurst");
    await userEvent.click(
      await screen.findByRole("option", { name: "Hurstville, 27,099 adults" }),
    );
    await userEvent.type(box, "hurst");
    expect(
      screen.queryByRole("option", { name: "Hurstville, 27,099 adults" }),
    ).toBeNull();
    await userEvent.click(screen.getByRole("option", { name: /Grove/ }));
    expect(document.querySelector("output")).toHaveTextContent(
      "SAL11971,SAL11972",
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Remove Hurstville" }),
    );
    expect(document.querySelector("output")).toHaveTextContent("SAL11972");
    await userEvent.keyboard("{Backspace}");
    expect(document.querySelector("output")).toHaveTextContent("");
  });
});
