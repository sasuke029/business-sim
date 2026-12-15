import { describe, expect, it } from "vitest";
import { areaPicture, BLANK, checkForm, fieldOf, fromSpec, priceLevel, toSpec } from "../lib/businessForm";
import { article, describeBusiness, listWords, money, moneyShort, pct } from "../lib/format";
import { clock, fromWeek, plateRows, toWeek } from "../lib/hours";
import { niceTicks } from "../results/Charts";
import { groupLabel, orderedSegments } from "../results/labels";
import type { Options } from "../api/types";

describe("hours", () => {
  it("reads a single range as every day", () => {
    const w = toWeek("16:00-22:00");
    expect(w.mon).toEqual({ closed: false, open: "16:00", close: "22:00" });
    expect(w.sun.closed).toBe(false);
  });
  it("reads per-day hours with a default and closed days", () => {
    const w = toWeek({ default: "17:00-21:30", mon: "closed", fri: "12:00-22:00" });
    expect(w.mon.closed).toBe(true);
    expect(w.tue.open).toBe("17:00");
    expect(w.fri.open).toBe("12:00");
  });
  it("writes back the shortest shape the API accepts", () => {
    expect(fromWeek(toWeek("16:00-22:00"))).toBe("16:00-22:00");
    expect(fromWeek(toWeek({ default: "17:00-21:30", mon: "closed", fri: "12:00-22:00" }))).toEqual({
      default: "17:00-21:30",
      mon: "closed",
      fri: "12:00-22:00",
    });
  });
  it("groups days for the door plate", () => {
    expect(plateRows(toWeek({ default: "06:00-14:30", sat: "07:00-13:00", sun: "closed" }))).toEqual([
      ["Mon–Fri", "6am–2:30pm"],
      ["Sat", "7am–1pm"],
      ["Sun", "Closed"],
    ]);
  });
  it("speaks clock times", () => {
    expect(clock("00:00")).toBe("midnight");
    expect(clock("12:00")).toBe("noon");
    expect(clock("17:30")).toBe("5:30pm");
  });
});

describe("business form", () => {
  const pizza = {
    name: "Slice of Heaven",
    category: "takeaway",
    cuisine: "pizza",
    location: "greater_sydney",
    average_spend_per_person: 18,
    opening_hours: "16:00-22:00",
    features: ["halal"],
    channels: ["walk_in", "phone"],
    menu: { "large pizza": 22 },
    description: "Wood-fired pizza.",
    quality: "good",
    marketing: { launch_weeks: 4, flyers: 5000, social_media_weekly: 150, opening_discount_pct: 15, signage: true },
    fixed_costs_weekly: { rent: 1500, wages: 5500 },
    cost_of_goods_pct: 0.3,
  };
  it("round-trips a business through the form", () => {
    expect(toSpec(fromSpec(pizza))).toEqual(pizza);
  });
  it("leaves out empty optional parts", () => {
    const spec = toSpec(fromSpec({ ...BLANK, name: "Test" }));
    expect(spec.menu).toBeUndefined();
    expect(spec.fixed_costs_weekly).toBeUndefined();
    expect(spec.description).toBeUndefined();
    expect(spec.cost_of_goods_pct).toBeUndefined();
  });
  it("lists every problem it can find before saving", () => {
    const f = fromSpec({ ...BLANK, name: " ", channels: [] });
    f.spend = "0";
    f.week = toWeek("closed");
    f.foodCostPct = "120";
    expect(Object.keys(checkForm(f)).sort()).toEqual(["channels", "foodCostPct", "hours", "name", "spend"]);
    expect(checkForm(fromSpec(pizza))).toEqual({});
  });
  it("places server problems next to the right field", () => {
    expect(fieldOf("average_spend_per_person should be between $1 and $500")).toBe("spend");
    expect(fieldOf("opening hours '9-5' should look like 16:00-22:00")).toBe("hours");
    expect(fieldOf("'name' is required")).toBe("name");
    expect(fieldOf("something else")).toBeUndefined();
  });
  it("works out the price level like the API", () => {
    const options = {
      categories: { takeaway: { reference_spend_per_person: 17 } },
      price_levels: { budget: [0, 0.85], mid: [0.85, 1.2], premium: [1.2, 99] },
    } as unknown as Options;
    expect(priceLevel(options, "takeaway", 18)?.level).toBe("mid");
    expect(priceLevel(options, "takeaway", 12)?.level).toBe("budget");
    expect(priceLevel(options, "takeaway", 0)).toBeNull();
  });
});

describe("format", () => {
  it("formats money and shares", () => {
    expect(money(10732.5)).toBe("$10,733");
    expect(money(5.2, true)).toBe("$5.20");
    expect(money(null)).toBe("–");
    expect(moneyShort(9600)).toBe("$9.6k");
    expect(moneyShort(10000)).toBe("$10k");
    expect(pct(0.348)).toBe("35%");
  });
  it("writes plain sentences", () => {
    expect(listWords(["a", "b", "c"])).toBe("a, b and c");
    expect(article("Indian")).toBe("an");
    expect(describeBusiness({ cuisine: "pizza", category: "takeaway", location: "greater_sydney" }, "mid")).toBe(
      "A mid-priced pizza takeaway in Greater Sydney",
    );
    expect(describeBusiness({ cuisine: "cafe", category: "cafe", location: "rest_of_nsw" })).toBe("A cafe in regional NSW");
  });
});

describe("charts", () => {
  it("picks round ticks that cover the data", () => {
    expect(niceTicks(14800)).toEqual([0, 5000, 10000, 15000]);
    expect(niceTicks(9200)).toEqual([0, 2500, 5000, 7500, 10000]);
  });
  it("orders segments for reading", () => {
    const rows = ["65-74", "15-19", "85+"].map((group) => ({ segment: "age", group, population_share: 0.1, customer_share: 0.1, index: 100 }));
    expect(orderedSegments(rows)[0][1].map((r) => r.group)).toEqual(["15-19", "65-74", "85+"]);
    expect(groupLabel("age", "85+")).toBe("85 and over");
    expect(groupLabel("income", "third")).toBe("Middle fifth");
  });
});

describe("your area", () => {
  const options = {
    typical_area: { rest_of_nsw: { takeaway: { competitors: 5, adults_per_outlet: 825, adults: 4950 } } },
  } as unknown as Options;
  const base = { location: "rest_of_nsw", category: "takeaway", adults: "", competitors: "" };

  it("uses the typical area when nothing is given", () => {
    expect(areaPicture(options, base)).toMatchObject({ adults: 4950, competitors: 5, adultsFromOwner: false, unusual: null });
  });
  it("works the population out from the competitors, like the API", () => {
    expect(areaPicture(options, { ...base, competitors: "0" })).toMatchObject({ adults: 825, competitors: 0 });
    expect(areaPicture(options, { ...base, competitors: "2", adults: "12,000" })).toMatchObject({ adults: 12000, perOutlet: 4000 });
  });
  it("warns when the two numbers are far from usual", () => {
    expect(areaPicture(options, { ...base, competitors: "2", adults: "120000" })?.unusual).toBe("sparse");
    expect(areaPicture(options, { ...base, competitors: "40", adults: "1000" })?.unusual).toBe("crowded");
  });
  it("round-trips through the form and checks the ranges", () => {
    const spec = { ...BLANK, name: "Area Test", catchment_adults: 12000, competitors_nearby: 0 };
    expect(toSpec(fromSpec(spec))).toMatchObject({ catchment_adults: 12000, competitors_nearby: 0 });
    expect(toSpec(fromSpec({ ...BLANK, name: "No area" })).catchment_adults).toBeUndefined();
    const f = fromSpec({ ...BLANK, name: "Bad area" });
    f.adults = "50";
    f.competitors = "2.5";
    expect(Object.keys(checkForm(f)).sort()).toEqual(["adults", "competitors"]);
    expect(fieldOf("catchment_adults should be a whole number from 100 to 1,000,000")).toBe("adults");
  });
});

describe("suburbs in the area", () => {
  const options = {
    typical_area: { greater_sydney: { takeaway: { competitors: 10, adults_per_outlet: 825, adults: 9075 } } },
  } as unknown as Options;
  const base = { location: "greater_sydney", category: "takeaway", adults: "", competitors: "" };
  const hurstville = { code: "SAL11971", name: "Hurstville", adults: 27099, people: 31162, region: "greater_sydney" };
  const penshurst = { code: "SAL13197", name: "Penshurst", adults: 10665, people: 12592, region: "greater_sydney" };

  it("uses the Census population and estimates competitors, like the API", () => {
    const a = areaPicture(options, { ...base, suburbs: [hurstville, penshurst] })!;
    expect(a).toMatchObject({ adults: 37764, censusAdults: 37764, competitorsEstimated: true, competitors: Math.round(37764 / 825) - 1 });
    expect(a.unusual).toBeNull();
  });
  it("lets the owner's numbers win", () => {
    const a = areaPicture(options, { ...base, suburbs: [hurstville], competitors: "12", adults: "30000" })!;
    expect(a).toMatchObject({ adults: 30000, competitors: 12, competitorsEstimated: false });
  });
  it("sends only the codes", () => {
    const f = fromSpec({ ...BLANK, name: "Suburb test", suburbs: ["SAL11971"] });
    expect(f.suburbs[0]).toMatchObject({ code: "SAL11971", name: "" });
    f.suburbs = [hurstville, penshurst];
    expect(toSpec(f).suburbs).toEqual(["SAL11971", "SAL13197"]);
    expect(toSpec(fromSpec({ ...BLANK, name: "None" })).suburbs).toBeUndefined();
  });
});
