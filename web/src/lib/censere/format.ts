import type { Unit } from "./fields";

/** $M amount → "$4.2B" / "$560M". */
export function money(vM: number, digits = 1): string {
  const sign = vM < 0 ? "−" : "";
  const a = Math.abs(vM);
  if (a >= 1000) return `${sign}$${(a / 1000).toFixed(digits)}B`;
  return `${sign}$${Math.round(a).toLocaleString("en-US")}M`;
}

export const pct = (v: number, digits = 0, signed = false) =>
  `${signed && v > 0 ? "+" : v < 0 ? "−" : ""}${Math.abs(v * 100).toFixed(digits)}%`;

export const signedPct = (p: number) => `${p > 0 ? "+" : p < 0 ? "−" : ""}${Math.abs(Math.round(p))}%`;

export function cellText(v: number | null, unit: Unit, money$: "M" | "B"): string {
  if (v === null) return "—";
  if (unit === "pct") return `${(v * 100).toFixed(1)}%`;
  if (unit === "shares") return `${trim(v)}M`;
  if (unit === "count") return Math.round(v).toLocaleString("en-US");
  if (money$ === "B") return (v / 1000).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).replace("-", "−");
  return Math.round(v).toLocaleString("en-US").replace("-", "−");
}

/** Text placed in the input when editing (no thousands separators). */
export function editText(v: number | null, unit: Unit, money$: "M" | "B"): string {
  if (v === null) return "";
  if (unit === "pct") return trim(v * 100);
  if (unit === "shares" || unit === "count") return trim(v);
  return money$ === "B" ? trim(v / 1000) : trim(v);
}

function trim(v: number) {
  return String(Math.round(v * 1000) / 1000);
}

/** Parses "1,234", "(56)", "$0.82", "5%", "150M". Returns null for empty, NaN for garbage. */
export function parseNumber(raw: string): number | null {
  let s = raw.trim().replace(/[\s$€£,]/g, "").replace(/[−–]/g, "-");
  if (s === "" || s === "-" || s === "—") return null;
  let neg = false;
  if (/^\(.*\)$/.test(s)) {
    neg = true;
    s = s.slice(1, -1);
  }
  s = s.replace(/%$/, "").replace(/[mM]$/, "");
  const n = Number(s);
  if (!Number.isFinite(n)) return Number.NaN;
  return neg ? -n : n;
}

/** Converts what the analyst typed (in display units) to the stored value. */
export function fromInput(n: number, unit: Unit, money$: "M" | "B"): number {
  if (unit === "pct") return n / 100;
  if (unit === "shares" || unit === "count") return n;
  return money$ === "B" ? n * 1000 : n;
}
