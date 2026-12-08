import type { FieldDef } from "./fields";
import { fromInput, parseNumber } from "./format";

export type PasteMatch = { field: FieldDef; latest: number | null; prior: number | null; rawLabel: string };
export type PasteResult = { matches: PasteMatch[]; unmatched: string[] };

const norm = (s: string) => s.toLowerCase().replace(/[^a-z0-9&]+/g, " ").replace(/\s+/g, " ").trim();

/**
 * Rows pasted from Excel: first column is the line item, then latest year, then prior year.
 * Columns split on tabs (Excel), semicolons or 2+ spaces. Header rows and blank rows are skipped.
 */
export function parsePaste(text: string, fields: FieldDef[], money$: "M" | "B"): PasteResult {
  const matches: PasteMatch[] = [];
  const unmatched: string[] = [];
  const index = new Map<string, FieldDef>();
  for (const f of fields) {
    for (const n of [f.label, f.key.replace(/_/g, " "), ...(f.aliases ?? [])]) index.set(norm(n), f);
  }
  for (const line of text.split(/\r?\n/)) {
    if (!line.trim()) continue;
    const cols = line.split(/\t|;|\s{2,}/).map((c) => c.trim());
    const label = cols[0] ?? "";
    const nums = cols.slice(1).map(parseNumber).filter((n) => n === null || !Number.isNaN(n)) as (number | null)[];
    if (!nums.some((n) => n !== null)) continue; // header or text-only row
    const f = index.get(norm(label));
    if (!f) {
      unmatched.push(label);
      continue;
    }
    const conv = (n: number | null | undefined) => {
      if (n === null || n === undefined) return null;
      if (f.unit === "pct") return n > 1 ? n / 100 : n;
      if (f.unit === "shares") return n > 100_000 ? n / 1e6 : n;
      return fromInput(n, f.unit, money$);
    };
    const existing = matches.findIndex((m) => m.field.key === f.key);
    const m = { field: f, latest: conv(nums[0]), prior: conv(nums[1]), rawLabel: label };
    if (existing >= 0) matches[existing] = m;
    else matches.push(m);
  }
  return { matches, unmatched };
}
