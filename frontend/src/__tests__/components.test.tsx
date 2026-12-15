import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { PeopleOut } from "../api/client";
import { HoursPlate, ShopSign } from "../components/Shopfront";
import { BarRows } from "../results/Charts";
import { PeopleField } from "../results/PeopleField";

class FakeResizeObserver {
  cb: ResizeObserverCallback;
  constructor(cb: ResizeObserverCallback) {
    this.cb = cb;
  }
  observe() {
    this.cb([{ contentRect: { width: 600 } } as ResizeObserverEntry], this as unknown as ResizeObserver);
  }
  disconnect() {}
  unobserve() {}
}
vi.stubGlobal("ResizeObserver", FakeResizeObserver);

describe("shopfront", () => {
  it("shows the name as a heading and the hours as a door plate", () => {
    render(
      <>
        <ShopSign name="Baan Noodle" />
        <HoursPlate hours={{ default: "17:00-21:30", mon: "closed" }} />
      </>,
    );
    expect(screen.getByRole("heading", { level: 1, name: "Baan Noodle" })).toBeInTheDocument();
    expect(screen.getByText("Mon")).toBeInTheDocument();
    expect(screen.getByText("Closed")).toBeInTheDocument();
    expect(screen.getByText("Tue–Sun")).toBeInTheDocument();
    expect(screen.getByText("5pm–9:30pm")).toBeInTheDocument();
  });
});

describe("bar rows", () => {
  it("is a table, so every value can be read without the bar", () => {
    render(<BarRows caption="Reasons" max={1} rows={[{ key: "a", label: "Had not heard of it", value: 0.33, display: "33%" }]} />);
    const table = screen.getByRole("table", { name: "Reasons" });
    expect(table).toHaveTextContent("Had not heard of it");
    expect(table).toHaveTextContent("33%");
  });
});

describe("people field", () => {
  const data: PeopleOut = {
    version: "rules only",
    counts: { bought: 2, went_elsewhere: 1, never_heard: 1, no_need: 0 },
    real_people: { bought: 20, went_elsewhere: 10, never_heard: 10, no_need: 0 },
    people: [
      { agent_id: 3, first_name: "Pieter", age: "20-24", sex: "male", status: "never_heard", visits: 0, weight: 1 },
      { agent_id: 1, first_name: "Jade", age: "25-34", sex: "female", status: "bought", visits: 1, weight: 1 },
      { agent_id: 2, first_name: "Omar", age: "35-44", sex: "male", status: "bought", visits: 3, weight: 1 },
      { agent_id: 4, first_name: "Trang", age: "45-54", sex: "female", status: "went_elsewhere", visits: 0, weight: 1 },
    ],
  };
  it("draws one dot per resident with a legend that counts them", () => {
    const { container } = render(<PeopleField data={data} onOpen={() => {}} />);
    expect(container.querySelectorAll("circle[r]").length).toBeGreaterThanOrEqual(4);
    expect(screen.getByText(/Bought/)).toHaveTextContent("Bought 2");
  });
  it("opens a person from the keyboard, buyers first", async () => {
    const onOpen = vi.fn();
    render(<PeopleField data={data} onOpen={onOpen} />);
    const grid = screen.getByRole("application", { name: /residents/ });
    grid.focus();
    await userEvent.keyboard("{ArrowRight}{Enter}");
    expect(onOpen).toHaveBeenCalledWith(expect.objectContaining({ first_name: "Omar" }));
    expect(screen.getByRole("status")).toHaveTextContent("Omar, 35 to 44, bought 3 times");
  });
});
