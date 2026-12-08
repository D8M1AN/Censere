// Port of app.py (Censere Streamlit MVP): derived features, scenarios, demo model.
// Amounts in $M, shares in millions, rates as fractions.

export type ModelInput = {
  revenue: number;
  revenue_prev: number;
  cost_of_sales: number;
  opex: number;
  rnd: number;
  cash: number;
  debt: number;
  equity: number;
  capex: number;
  shares_outstanding: number;
  interest_rate: number;
  non_cash_items: number;
  other_liabilities: number;
  industry: string;
  /** SIC code (the model's industry feature). */
  sic?: number;
  inventory?: number;
  ppe?: number;
  goodwill?: number;
  leases?: number;
  retained_earnings?: number;
  cfi?: number;
  cff?: number;
  dividends?: number;
  buybacks?: number;
  /** Company profile, null = unknown (the model takes its typical value). */
  employees?: number | null;
  customer_count?: number | null;
  /** Optional line items the trained model uses; null = unknown (the model takes its typical value). */
  sbc?: number | null;
  intangibles?: number | null;
  /** Prior-year values for the model's year-on-year changes; null when the prior column is incomplete. */
  equity_prev?: number | null;
  total_assets_prev?: number | null;
  net_income_prev?: number | null;
};

export type Completed = Required<ModelInput> & {
  operating_income: number;
  interest: number;
  taxes: number;
  net_income: number;
  cfo: number;
  total_liabilities: number;
  total_assets: number;
};

export const TYPICAL_RATIO = {
  inventory: 0.05,
  ppe: 0.25,
  goodwill: 0.1,
  leases: 0.04,
  retained_earnings: 0.2,
  cfi: -0.08,
  cff: -0.02,
  dividends: 0.01,
  buybacks: 0.01,
} as const;
export type RatioKey = keyof typeof TYPICAL_RATIO;
export const TAX_RATE = 0.21;

export function complete(input: ModelInput): Completed {
  const x = { ...input } as Record<string, number | string | undefined>;
  for (const [k, r] of Object.entries(TYPICAL_RATIO)) {
    if (x[k] === undefined || x[k] === null) x[k] = r * input.revenue;
  }
  const operating_income = input.revenue - input.cost_of_sales - input.opex - input.rnd;
  const interest = input.debt * input.interest_rate;
  const taxes = Math.max(0, (operating_income - interest) * TAX_RATE);
  const net_income = operating_income - interest - taxes;
  const cfo = net_income + input.non_cash_items;
  const total_liabilities = input.debt + input.other_liabilities;
  const total_assets = input.equity + total_liabilities;
  return {
    ...(x as unknown as Required<ModelInput>),
    operating_income,
    interest,
    taxes,
    net_income,
    cfo,
    total_liabilities,
    total_assets,
  };
}

export const LEVERS = {
  revenue: { label: "Revenue", min: -50, max: 50 },
  cost_of_sales: { label: "Cost of sales", min: -30, max: 30 },
  opex: { label: "Opex & R&D", min: -30, max: 50 },
  debt: { label: "Debt", min: -50, max: 100 },
  cash: { label: "Cash", min: -50, max: 100 },
  capex: { label: "Capex", min: -50, max: 100 },
  shares: { label: "New shares", min: 0, max: 30 },
} as const;
export type LeverKey = keyof typeof LEVERS;
export type Levers = Partial<Record<LeverKey, number>>;
export const LEVER_KEYS = Object.keys(LEVERS) as LeverKey[];

export const PRESETS: Record<string, Levers> = {
  Recession: { revenue: -20, cost_of_sales: 5, cash: -20 },
  "Growth push": { revenue: 30, opex: 25, shares: 10, cash: 20 },
  "Cost cutting": { opex: -20, cost_of_sales: -10, revenue: -5 },
  "Debt-funded expansion": { debt: 60, capex: 80, revenue: 15 },
};

export function applyScenario(x: Completed, lv: Levers): Completed {
  const g = (k: LeverKey) => 1 + (lv[k] ?? 0) / 100;
  const s: ModelInput = {
    ...x,
    revenue: x.revenue * g("revenue"),
    cost_of_sales: x.cost_of_sales * g("revenue") * g("cost_of_sales"),
    opex: x.opex * g("opex"),
    rnd: x.rnd * g("opex"),
    debt: x.debt * g("debt"),
    cash: x.cash * g("cash"),
    capex: x.capex * g("capex"),
    shares_outstanding: x.shares_outstanding * g("shares"),
  };
  const c = complete(s);
  const equity =
    x.equity + (c.net_income - x.net_income) + (c.cash - x.cash) - (c.debt - x.debt);
  return { ...c, equity, total_assets: equity + c.total_liabilities };
}

// ---- Model interface: the real sklearn model can later sit behind an API with this shape ----
export interface ValuationModel {
  id: string;
  isDemo: boolean;
  /** Typical error factor: the real value is usually within estimate ÷ f … estimate × f. */
  baseErrorFactor: number;
  /** Valuation in $M. */
  predict(x: Completed): number;
}

const SECTOR_MULTIPLE: Record<string, number> = {
  software: 6.0,
  pharma_biotech: 4.5,
  healthcare: 4.0,
  tech_hardware: 3.5,
  consumer: 1.8,
  industrials: 1.5,
};

export const demoModel: ValuationModel = {
  id: "demo",
  isDemo: true,
  baseErrorFactor: 2.0,
  predict(x) {
    const mult = SECTOR_MULTIPLE[x.industry] ?? 2.5;
    const growth = Math.min(1, Math.max(-0.5, x.revenue / x.revenue_prev - 1));
    const fcf = x.cfo - x.capex;
    const v =
      x.revenue * mult * (1 + 1.5 * growth) + 8 * x.operating_income + 4 * fcf + x.cash - 0.8 * x.debt;
    return Math.max(v, 0.3 * x.revenue);
  },
};

/** Fair value band widens with every input the model had to assume. */
export function errorFactor(model: ValuationModel, assumedCount: number): number {
  return Math.max(1.4, model.baseErrorFactor - 0.4 + 0.05 * assumedCount);
}

export function sensitivity(model: ValuationModel, base: Completed, lv: Levers, lever: LeverKey) {
  const { min, max } = LEVERS[lever];
  return Array.from({ length: 41 }, (_, i) => {
    const x = min + ((max - min) * i) / 40;
    return { x, v: model.predict(applyScenario(base, { ...lv, [lever]: x })) };
  });
}

export function tornado(model: ValuationModel, base: Completed) {
  const v0 = model.predict(base);
  return LEVER_KEYS.map((k) => {
    const { label, min, max } = LEVERS[k];
    const down = Math.max(min, -20);
    const up = Math.min(max, 20);
    const low = (model.predict(applyScenario(base, { [k]: down })) / v0 - 1) * 100;
    const high = (model.predict(applyScenario(base, { [k]: up })) / v0 - 1) * 100;
    return { key: k, label, down, up, low, high, span: Math.abs(high - low) };
  }).sort((a, b) => b.span - a.span);
}
