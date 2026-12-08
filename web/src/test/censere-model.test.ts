import { describe, expect, it } from "vitest";
import { applyScenario, complete, demoModel, errorFactor, tornado } from "@/lib/censere/model";
import { buildInput, DEFAULT_VALUES } from "@/lib/censere/fields";
import { parsePaste } from "@/lib/censere/paste";
import { FIELDS } from "@/lib/censere/fields";

const base = () => {
  const b = buildInput(DEFAULT_VALUES, "software");
  if (!b.ok) throw new Error("defaults should value");
  return { b, x: complete(b.input) };
};

describe("Censere valuation rules (ported from app.py)", () => {
  it("derives operating income, 21% tax, net income and CFO", () => {
    const { x } = base();
    expect(x.operating_income).toBe(70);
    expect(x.interest).toBeCloseTo(15);
    expect(x.taxes).toBeCloseTo(55 * 0.21);
    expect(x.net_income).toBeCloseTo(55 - 11.55);
    expect(x.cfo).toBeCloseTo(43.45 + 40);
  });
  it("cost of sales moves with revenue in a scenario", () => {
    const { x } = base();
    const s = applyScenario(x, { revenue: 10 });
    expect(s.cost_of_sales).toBeCloseTo(330 * 1.1);
  });
  it("demo model matches the FakeModel formula", () => {
    const { x } = base();
    const growth = 820 / 640 - 1;
    const expected = 820 * 6 * (1 + 1.5 * growth) + 8 * 70 + 4 * (x.cfo - 40) + 210 - 0.8 * 300;
    expect(demoModel.predict(x)).toBeCloseTo(expected);
  });
  it("band is ×2.0 with 8 assumed inputs and widens with more", () => {
    const { b } = base();
    expect(b.assumed.length).toBe(8);
    expect([b.enteredCount, b.total]).toEqual([18, 26]); // incl. employees, customers, SBC and intangibles
    expect(errorFactor(demoModel, 8)).toBeCloseTo(2.0);
    expect(errorFactor(demoModel, 9)).toBeGreaterThan(2.0);
  });
  it("needs prior-year revenue to value", () => {
    const b = buildInput({ ...DEFAULT_VALUES, revenue: { latest: 820, prior: null, source: "entered" } }, "software");
    expect(b.ok).toBe(false);
  });
  it("tornado is sorted by span", () => {
    const { x } = base();
    const t = tornado(demoModel, x);
    expect(t[0]!.span).toBeGreaterThanOrEqual(t[t.length - 1]!.span);
  });
  it("paste maps label, latest, prior", () => {
    const r = parsePaste("Revenue\t1,000\t800\nFoo\t1", FIELDS.industrial, "M");
    expect(r.matches[0]).toMatchObject({ latest: 1000, prior: 800 });
    expect(r.unmatched).toEqual(["Foo"]);
  });
});

describe("prior-year values for the trained model", () => {
  it("are sent when the Prior column is complete, null otherwise", () => {
    const b = buildInput(DEFAULT_VALUES, "software");
    if (!b.ok) throw new Error("default company should value");
    expect(b.input.equity_prev).toBe(470);
    expect(b.input.total_assets_prev).toBe(470 + 280 + 220);
    expect(b.input.net_income_prev).not.toBeNull();
    const noPrior = buildInput({ ...DEFAULT_VALUES, debt: { latest: 300, prior: null, source: "entered" } }, "software");
    if (!noPrior.ok) throw new Error("should still value");
    expect(noPrior.input.total_assets_prev).toBeNull();
    expect(noPrior.input.sbc).toBe(35);
  });
});
