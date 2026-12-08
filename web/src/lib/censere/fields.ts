import { TAX_RATE, TYPICAL_RATIO, type ModelInput } from "./model";

// Industry groups, labels and SIC ranges as in preproc/parameters/parameters.py INDUSTRIES
// (first match wins; "other" takes every code not listed). `sic` is the typical code used
// when the analyst picks the industry but doesn't type a SIC code (same as api/website.py).
type Industry = { key: string; label: string; sic: number; ranges: [number, number][] };
export const INDUSTRIES: Industry[] = [
  { key: "software", label: "Software and IT services", sic: 7372, ranges: [[7370, 7379]] },
  { key: "tech_hardware", label: "Computers, chips and electronics", sic: 3674, ranges: [[3570, 3579], [3660, 3679]] },
  { key: "pharma_biotech", label: "Pharma and biotech", sic: 2834, ranges: [[2830, 2836], [8731, 8731]] },
  { key: "healthcare", label: "Medical devices and health services", sic: 3841, ranges: [[3840, 3851], [8000, 8099]] },
  { key: "banks", label: "Banks and credit", sic: 6022, ranges: [[6000, 6199]] },
  { key: "insurance", label: "Insurance", sic: 6331, ranges: [[6300, 6411]] },
  { key: "real_estate", label: "Real estate and REITs", sic: 6798, ranges: [[6500, 6553], [6798, 6798]] },
  { key: "other_finance", label: "Brokers, asset managers and holdings", sic: 6211, ranges: [[6200, 6299], [6700, 6799]] },
  { key: "energy", label: "Oil, gas and mining", sic: 1311, ranges: [[1000, 1499], [2900, 2999]] },
  { key: "utilities", label: "Utilities", sic: 4911, ranges: [[4900, 4999]] },
  { key: "telecom_media", label: "Telecom and media", sic: 4813, ranges: [[2700, 2799], [4800, 4899], [7800, 7899]] },
  { key: "consumer", label: "Retail, food and consumer", sic: 5331, ranges: [[2000, 2399], [5000, 5999], [7000, 7099]] },
  { key: "industrials", label: "Manufacturing, construction and transport", sic: 3559, ranges: [[1500, 1799], [2400, 3999], [4000, 4799]] },
  { key: "other", label: "Other services", sic: 8742, ranges: [] },
];
/** Industry group of a SIC code. */
export const industryOfSic = (sic: number) =>
  INDUSTRIES.find((i) => i.ranges.some(([a, b]) => sic >= a && sic <= b))?.key ?? "other";
/** The SIC code the model sees: the one typed, or the industry's typical code. */
export const sicOf = (industry: string, sic: number | null) =>
  sic ?? INDUSTRIES.find((i) => i.key === industry)?.sic ?? 8742;
export const industryLabel = (k: string) => INDUSTRIES.find((i) => i.key === k)?.label ?? k;

export type Sector = "industrial" | "bank" | "insurance";
export const sectorOf = (industry: string): Sector =>
  industry === "banks" ? "bank" : industry === "insurance" ? "insurance" : "industrial";

export type Section = "company" | "income" | "balance" | "cashflow";
export const SECTION_LABEL: Record<Section, string> = {
  company: "Company",
  income: "Income statement",
  balance: "Balance sheet",
  cashflow: "Cash flow & shares",
};

export type Unit = "money" | "shares" | "pct" | "count";
export type FieldDef = {
  key: string;
  label: string;
  section: Section;
  unit: Unit;
  /** Needed to value the company. */
  required?: boolean;
  /** Prior year needed too (revenue only). */
  priorRequired?: boolean;
  /** When set, the model can assume a value (sector typical) if the analyst leaves it out. */
  typical?: (revenue: number) => number;
  typicalNote?: string;
  /** Shown for context; the demo model does not use it. */
  contextOnly?: boolean;
  aliases?: string[];
};

const ratio = (k: keyof typeof TYPICAL_RATIO) => (rev: number) => TYPICAL_RATIO[k] * rev;
const median = "sector median";

const SHARED_TAIL: FieldDef[] = [
  { key: "cash", label: "Cash", section: "balance", unit: "money", aliases: ["cash and equivalents", "cash & equivalents"] },
  { key: "debt", label: "Debt", section: "balance", unit: "money", aliases: ["total debt", "borrowings"] },
  { key: "equity", label: "Equity", section: "balance", unit: "money", aliases: ["shareholders equity", "stockholders equity", "total equity"] },
];
const SHARES: FieldDef = { key: "shares_outstanding", label: "Shares", section: "cashflow", unit: "shares", required: true, aliases: ["shares outstanding", "share count"] };
const INTEREST: FieldDef = { key: "interest_rate", label: "Interest rate", section: "cashflow", unit: "pct", typical: () => 0.05, typicalNote: "typical", aliases: ["interest rate on debt", "cost of debt"] };
const NON_CASH: FieldDef = { key: "non_cash_items", label: "Non-cash items", section: "cashflow", unit: "money", typical: (r) => 0.05 * r, typicalNote: "typical", aliases: ["d&a", "depreciation", "depreciation and amortization", "non cash items"] };

const ASSUMABLE_COMMON: FieldDef[] = [
  { key: "ppe", label: "PP&E", section: "balance", unit: "money", typical: ratio("ppe"), typicalNote: median, aliases: ["property plant and equipment", "ppe net"] },
  { key: "goodwill", label: "Goodwill", section: "balance", unit: "money", typical: ratio("goodwill"), typicalNote: median },
  { key: "leases", label: "Leases", section: "balance", unit: "money", typical: ratio("leases"), typicalNote: median, aliases: ["lease liability", "lease liabilities"] },
  { key: "retained_earnings", label: "Retained earnings", section: "balance", unit: "money", typical: ratio("retained_earnings"), typicalNote: median },
  { key: "cfi", label: "Cash from investing", section: "cashflow", unit: "money", typical: ratio("cfi"), typicalNote: median, aliases: ["cfi", "investing cash flow"] },
  { key: "cff", label: "Cash from financing", section: "cashflow", unit: "money", typical: ratio("cff"), typicalNote: median, aliases: ["cff", "financing cash flow"] },
  { key: "dividends", label: "Dividends", section: "cashflow", unit: "money", typical: ratio("dividends"), typicalNote: median, aliases: ["dividends paid"] },
  { key: "buybacks", label: "Buybacks", section: "cashflow", unit: "money", typical: ratio("buybacks"), typicalNote: median, aliases: ["share buybacks", "repurchases"] },
];

// Company profile: optional. Left empty, the model takes the typical value of its training companies.
const COMPANY: FieldDef[] = [
  { key: "employees", label: "Employees", section: "company", unit: "count", aliases: ["employee count", "headcount", "number of employees"] },
  { key: "customer_count", label: "Customers", section: "company", unit: "count", aliases: ["customer count", "number of customers", "clients"] },
];
// Line items the trained model uses. Optional too: left empty, the model takes its typical value.
const MODEL_EXTRAS: FieldDef[] = [
  { key: "sbc", label: "Stock comp", section: "income", unit: "money", aliases: ["stock based compensation", "share based compensation", "sbc"] },
  { key: "intangibles", label: "Intangibles", section: "balance", unit: "money", aliases: ["intangible assets", "intangibles excluding goodwill"] },
];
/** Fields that may stay empty without being counted as 0. */
const COMPANY_KEYS = new Set([...COMPANY, ...MODEL_EXTRAS].map((f) => f.key));

/** Headquarters countries. The model is trained on US companies only, so only the US for now. */
export const COUNTRIES: { key: string; label: string }[] = [{ key: "US", label: "United States" }];

export const FIELDS: Record<Sector, FieldDef[]> = {
  industrial: [
    { key: "revenue", label: "Revenue", section: "income", unit: "money", required: true, priorRequired: true, aliases: ["revenues", "sales", "net sales", "total revenue"] },
    { key: "cost_of_sales", label: "Cost of sales", section: "income", unit: "money", aliases: ["cost of revenue", "cogs", "cost of goods sold"] },
    { key: "opex", label: "Opex", section: "income", unit: "money", aliases: ["operating expenses", "sg&a", "sga"] },
    { key: "rnd", label: "R&D", section: "income", unit: "money", aliases: ["research and development", "r&d"] },
    ...SHARED_TAIL,
    { key: "other_liabilities", label: "Other liabilities", section: "balance", unit: "money", typical: (r) => 0.3 * r, typicalNote: "typical", aliases: ["other liabilities excl debt"] },
    { key: "capex", label: "Capex", section: "cashflow", unit: "money", aliases: ["capital expenditure", "capital expenditures"] },
    SHARES,
    INTEREST,
    NON_CASH,
    { key: "inventory", label: "Inventory", section: "balance", unit: "money", typical: ratio("inventory"), typicalNote: median },
    ...ASSUMABLE_COMMON,
    ...MODEL_EXTRAS,
    ...COMPANY,
  ],
  bank: [
    { key: "net_interest_income", label: "Net interest income", section: "income", unit: "money", required: true, priorRequired: true, aliases: ["nii"] },
    { key: "noninterest_income", label: "Fee income", section: "income", unit: "money", aliases: ["noninterest income", "non-interest income", "fees and commissions"] },
    { key: "noninterest_expense", label: "Operating costs", section: "income", unit: "money", aliases: ["noninterest expense", "non-interest expense"] },
    { key: "credit_loss_provision", label: "Credit loss provision", section: "income", unit: "money", aliases: ["provision for credit losses", "loan loss provision"] },
    { key: "loans_net", label: "Loans, net", section: "balance", unit: "money", contextOnly: true, aliases: ["loans", "net loans"] },
    { key: "deposits", label: "Deposits", section: "balance", unit: "money", aliases: ["customer deposits"] },
    ...SHARED_TAIL,
    SHARES,
    INTEREST,
    NON_CASH,
    ...ASSUMABLE_COMMON,
    ...MODEL_EXTRAS,
    ...COMPANY,
  ],
  insurance: [
    { key: "premiums_earned", label: "Premiums earned", section: "income", unit: "money", required: true, priorRequired: true, aliases: ["premiums", "net premiums earned"] },
    { key: "net_investment_income", label: "Investment income", section: "income", unit: "money", aliases: ["net investment income"] },
    { key: "benefits_and_claims", label: "Benefits & claims", section: "income", unit: "money", aliases: ["claims", "benefits and claims", "losses and benefits"] },
    { key: "ins_opex", label: "Operating costs", section: "income", unit: "money", aliases: ["operating expenses", "underwriting expenses"] },
    { key: "total_investments", label: "Investments", section: "balance", unit: "money", contextOnly: true, aliases: ["total investments"] },
    { key: "reserves_unpaid_claims", label: "Unpaid claims reserve", section: "balance", unit: "money", aliases: ["reserves for unpaid claims", "claims reserves", "loss reserves"] },
    { key: "reserves_future_benefits", label: "Future benefits reserve", section: "balance", unit: "money", aliases: ["reserves for future benefits"] },
    ...SHARED_TAIL,
    SHARES,
    INTEREST,
    NON_CASH,
    ...ASSUMABLE_COMMON,
    ...MODEL_EXTRAS,
    ...COMPANY,
  ],
};

export type Source = "entered" | "assumed";
export type Cell = { latest: number | null; prior: number | null; source: Source };
export type Values = Record<string, Cell>;

const e = (latest: number | null, prior: number | null = null): Cell => ({ latest, prior, source: "entered" });
const a = (): Cell => ({ latest: null, prior: null, source: "assumed" });

export const DEFAULT_VALUES: Values = {
  revenue: e(820, 640),
  cost_of_sales: e(330, 270),
  opex: e(300, 260),
  rnd: e(120, 100),
  sbc: e(35, 30),
  cash: e(210),
  debt: e(300, 280),
  equity: e(520, 470),
  other_liabilities: e(250, 220),
  intangibles: e(60, 55),
  capex: e(40),
  shares_outstanding: e(150),
  interest_rate: a(),
  non_cash_items: e(40),
  inventory: a(),
  ppe: a(),
  goodwill: a(),
  leases: a(),
  retained_earnings: a(),
  cfi: a(),
  cff: a(),
  dividends: e(0),
  buybacks: e(0),
  employees: e(3400),
  customer_count: e(1200),
};

export function cellOf(values: Values, f: FieldDef): Cell {
  return values[f.key] ?? (f.typical ? a() : e(null));
}

export function isAssumed(values: Values, f: FieldDef) {
  return !!f.typical && cellOf(values, f).source === "assumed";
}

/** Revenue the demo model sees, per sector (latest, prior). */
function revenueOf(values: Values, sector: Sector, which: "latest" | "prior"): number | null {
  const v = (k: string) => values[k]?.[which] ?? null;
  const lat = (k: string) => values[k]?.latest ?? 0;
  if (sector === "industrial") return v("revenue");
  const [main, side] = sector === "bank" ? ["net_interest_income", "noninterest_income"] : ["premiums_earned", "net_investment_income"];
  const m = v(main);
  if (m === null) return null;
  // Prior of the secondary line is optional: when missing, take it flat.
  return m + (which === "prior" ? (v(side) ?? lat(side)) : lat(side));
}

export type BuildResult =
  | { ok: true; input: ModelInput; assumed: FieldDef[]; enteredCount: number; total: number; issues: Issue[] }
  | { ok: false; missing: string[]; assumed: FieldDef[]; enteredCount: number; total: number; issues: Issue[] };
export type Issue = { key: string; text: string; level: "warn" | "error" };

export function resolvedLatest(values: Values, f: FieldDef, revenue: number): number | null {
  const c = cellOf(values, f);
  if (f.typical && c.source === "assumed") return f.typical(revenue);
  return c.latest;
}

// The lines each sector maps to cost of sales, opex + R&D and other liabilities (as in buildInput).
const SECTOR_LINES: Record<Sector, { costs: string[]; otherLiabilities: string[] }> = {
  industrial: { costs: ["cost_of_sales", "opex", "rnd"], otherLiabilities: ["other_liabilities"] },
  bank: { costs: ["credit_loss_provision", "noninterest_expense"], otherLiabilities: ["deposits"] },
  insurance: { costs: ["benefits_and_claims", "ins_opex"], otherLiabilities: ["reserves_unpaid_claims", "reserves_future_benefits"] },
};

/**
 * Prior-year equity, total assets and net income from the "Prior" column, for the model's
 * year-on-year changes. Each is null unless every line it needs has a prior value.
 */
function priorYear(values: Values, sector: Sector, revPrev: number) {
  const p = (k: string) => values[k]?.prior ?? null;
  const sum = (keys: string[]) => (keys.every((k) => p(k) !== null) ? keys.reduce((s, k) => s + p(k)!, 0) : null);
  const { costs, otherLiabilities } = SECTOR_LINES[sector];
  const equity = p("equity");
  const debt = p("debt");
  const other = sum(otherLiabilities);
  const costSum = sum(costs);
  let netIncome: number | null = null;
  if (costSum !== null) {
    const operating = revPrev - costSum;
    const interest = (debt ?? values["debt"]?.latest ?? 0) * (values["interest_rate"]?.latest ?? 0.05);
    netIncome = operating - interest - Math.max(0, (operating - interest) * TAX_RATE);
  }
  return {
    equity_prev: equity,
    total_assets_prev: equity !== null && debt !== null && other !== null ? equity + debt + other : null,
    net_income_prev: netIncome,
  };
}

export function buildInput(values: Values, industry: string, sic: number | null = null): BuildResult {
  const sector = sectorOf(industry);
  const fields = FIELDS[sector];
  const assumed = fields.filter((f) => isAssumed(values, f));
  const enteredCount =
    fields.filter((f) => !isAssumed(values, f) && cellOf(values, f).latest !== null).length +
    (values[fields[0]!.key]?.prior != null ? 1 : 0);
  // Prior-year revenue counts as one input of its own.
  const total = fields.length + 1;
  const issues: Issue[] = [];
  const missing: string[] = [];

  const rev = revenueOf(values, sector, "latest");
  const revPrev = revenueOf(values, sector, "prior");
  const first = fields[0]!;
  if (rev === null || rev <= 0) missing.push(`${first.label} (latest)`);
  if (revPrev === null || revPrev <= 0) missing.push(`${first.label} (prior year)`);
  const shares = values["shares_outstanding"]?.latest ?? null;
  if (shares === null || shares <= 0) missing.push("Shares");

  for (const f of fields) {
    const c = cellOf(values, f);
    if (f.typical && c.source === "assumed") continue;
    if (c.latest === null && !f.required && !COMPANY_KEYS.has(f.key)) {
      issues.push({ key: f.key, text: "Empty: counted as 0", level: "warn" });
    }
    if (c.latest !== null && c.latest < 0 && f.key !== "equity" && f.key !== "cfi" && f.key !== "cff" && f.key !== "retained_earnings" && f.key !== "non_cash_items") {
      issues.push({ key: f.key, text: "Negative value: check the sign", level: "error" });
    }
  }
  const ir = values["interest_rate"];
  if (ir && ir.source === "entered" && ir.latest !== null && ir.latest > 0.3) {
    issues.push({ key: "interest_rate", text: "Above 30%: check it's a yearly rate", level: "warn" });
  }

  if (missing.length || rev === null || revPrev === null || shares === null) {
    return { ok: false, missing, assumed, enteredCount, total, issues };
  }
  const r = rev;
  const val = (k: string) => {
    const f = fields.find((x) => x.key === k);
    if (!f) return 0;
    return resolvedLatest(values, f, r) ?? 0;
  };
  const opt = (k: string) => {
    const f = fields.find((x) => x.key === k);
    return f ? (resolvedLatest(values, f, r) ?? 0) : undefined;
  };

  const common = {
    revenue: r,
    revenue_prev: revPrev,
    cash: val("cash"),
    debt: val("debt"),
    equity: val("equity"),
    shares_outstanding: shares,
    interest_rate: val("interest_rate"),
    non_cash_items: val("non_cash_items"),
    industry,
    sic: sicOf(industry, sic),
    employees: values["employees"]?.latest ?? null,
    customer_count: values["customer_count"]?.latest ?? null,
    sbc: values["sbc"]?.latest ?? null,
    intangibles: values["intangibles"]?.latest ?? null,
    ...priorYear(values, sector, revPrev),
  };
  const extras: Partial<ModelInput> = {};
  for (const k of ["inventory", "ppe", "goodwill", "leases", "retained_earnings", "cfi", "cff", "dividends", "buybacks"] as const) {
    const v = opt(k);
    if (v !== undefined) extras[k] = v;
  }
  let input: ModelInput;
  if (sector === "industrial") {
    input = { ...common, ...extras, cost_of_sales: val("cost_of_sales"), opex: val("opex"), rnd: val("rnd"), capex: val("capex"), other_liabilities: val("other_liabilities") };
  } else if (sector === "bank") {
    input = { ...common, ...extras, cost_of_sales: val("credit_loss_provision"), opex: val("noninterest_expense"), rnd: 0, capex: 0, other_liabilities: val("deposits") };
  } else {
    input = { ...common, ...extras, cost_of_sales: val("benefits_and_claims"), opex: val("ins_opex"), rnd: 0, capex: 0, other_liabilities: val("reserves_unpaid_claims") + val("reserves_future_benefits") };
  }
  if (input.cost_of_sales + input.opex + input.rnd > r * 1.5) {
    issues.push({ key: fields[1]!.key, text: "Costs are well above revenue: check units", level: "warn" });
  }
  return { ok: true, input, assumed, enteredCount, total, issues };
}
