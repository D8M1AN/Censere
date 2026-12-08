import { useState, type ReactNode } from "react";
import { ChevronRight, RotateCcw } from "lucide-react";
import {
  COUNTRIES,
  FIELDS,
  SECTION_LABEL,
  cellOf,
  isAssumed,
  sectorOf,
  type Cell,
  type FieldDef,
  type Section,
  type Values,
} from "@/lib/censere/fields";
import { cellText, editText, fromInput, money, parseNumber, pct } from "@/lib/censere/format";
import type { Calc } from "@/lib/censere/calc";
import { cn } from "@/lib/utils";

// Assumable lines that always sit in their section (the others move there once entered).
const ALWAYS_SHOWN = new Set(["interest_rate", "non_cash_items", "other_liabilities"]);

type Props = {
  industry: string;
  country: string;
  onCountry: (c: string) => void;
  values: Values;
  unit: "M" | "B";
  calc: Calc;
  onUnit: (u: "M" | "B") => void;
  onCell: (key: string, cell: Partial<Cell>) => void;
};

export function InputsGrid({ industry, country, onCountry, values, unit, calc, onUnit, onCell }: Props) {
  const [openAssumed, setOpenAssumed] = useState(false);
  const fields = FIELDS[sectorOf(industry)];
  const { build, valued } = calc;
  const revenue = valued?.base.revenue ?? values["revenue"]?.latest ?? 0;
  const issueFor = (k: string) => build.issues.find((i) => i.key === k);

  const inMain = (f: FieldDef) => !f.typical || ALWAYS_SHOWN.has(f.key) || !isAssumed(values, f);
  const hidden = fields.filter((f) => !inMain(f));
  const sections: Section[] = ["company", "income", "balance", "cashflow"];

  const row = (f: FieldDef, extraClass?: string) => {
    const c = cellOf(values, f);
    const assumed = isAssumed(values, f);
    const shown = assumed && f.typical ? f.typical(revenue) : c.latest;
    const hasPrior = f.unit === "money";
    const issue = issueFor(f.key);
    return (
      <div key={f.key} className={cn("border-b border-rule", extraClass)}>
        <div className="grid grid-cols-[minmax(0,1fr)_64px_52px_62px] items-center gap-x-1 py-[7px] text-[13px]">
          <span className={cn("min-w-0 truncate", assumed && "italic text-mute")} title={f.contextOnly ? `${f.label}: context only, the demo model doesn't use it` : f.label}>
            {f.label}
            {f.required && c.latest === null && <span className="text-warn"> *</span>}
          </span>
          <NumCell
            label={`${f.label}, latest`}
            value={shown}
            unit={f.unit}
            money$={unit}
            className={cn("font-medium", assumed && "font-normal italic text-mute")}
            onCommit={(v) => onCell(f.key, { latest: v, source: "entered" })}
          />
          {hasPrior ? (
            <NumCell
              label={`${f.label}, prior year`}
              value={c.prior}
              unit={f.unit}
              money$={unit}
              className="text-mute"
              placeholder={f.priorRequired ? "required" : "—"}
              onCommit={(v) => onCell(f.key, { prior: v, source: assumed ? "entered" : c.source, ...(assumed ? { latest: shown } : {}) })}
            />
          ) : (
            <span className="text-right text-mute">—</span>
          )}
          <span className="flex items-center justify-end gap-1 text-[11px]">
            {f.typical && !assumed && (
              <button
                title="Use the model's assumption instead"
                aria-label={`Use the model's assumption for ${f.label}`}
                onClick={() => onCell(f.key, { source: "assumed", latest: null, prior: null })}
                className="text-mute/60 hover:text-ink"
              >
                <RotateCcw className="size-3" />
              </button>
            )}
            <span className={assumed ? "text-gold" : "text-mute"}>{assumed ? "assumed" : "entered"}</span>
          </span>
        </div>
        {issue && (
          <p className={cn("-mt-1 pb-1.5 text-[11px]", issue.level === "error" ? "text-warn" : "text-mute")}>{issue.text}</p>
        )}
      </div>
    );
  };

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 overflow-y-auto px-6 pt-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="font-display text-[19px]">Financials</h2>
          <div className="flex rounded border border-rule text-[11px]" role="group" aria-label="Units">
            {(["M", "B"] as const).map((u) => (
              <button
                key={u}
                aria-pressed={unit === u}
                onClick={() => onUnit(u)}
                className={cn("px-2 py-0.5", unit === u ? "bg-ink text-paper" : "text-mute hover:text-ink")}
              >
                ${u}
              </button>
            ))}
          </div>
        </div>
        <div className="grid grid-cols-[minmax(0,1fr)_64px_52px_62px] gap-x-1 border-b border-ink pb-2 text-[11px] uppercase tracking-[0.06em] text-mute">
          <span>Line item</span>
          <span className="text-right">Latest</span>
          <span className="text-right">Prior</span>
          <span className="text-right">Source</span>
        </div>

        {sections.map((s) => {
          const rows = fields.filter((f) => f.section === s && inMain(f));
          if (!rows.length) return null;
          return (
            <div key={s}>
              <div className="pt-3 pb-1 text-[10px] uppercase tracking-[0.08em] text-mute/80">{SECTION_LABEL[s]}</div>
              {s === "company" && (
                <div className="grid grid-cols-[minmax(0,1fr)_118px_62px] items-center gap-x-1 border-b border-rule py-[7px] text-[13px]">
                  <label htmlFor="hq-country">HQ country</label>
                  <select
                    id="hq-country"
                    value={country}
                    onChange={(e) => onCountry(e.target.value)}
                    className="w-full cursor-pointer rounded-sm bg-transparent px-1 py-0.5 text-right font-medium outline-hidden hover:bg-card focus:bg-card focus:ring-1 focus:ring-ink/30"
                  >
                    {COUNTRIES.map((c) => (
                      <option key={c.key} value={c.key}>
                        {c.label}
                      </option>
                    ))}
                  </select>
                  <span className="text-right text-[11px] text-mute">entered</span>
                </div>
              )}
              {rows.map((f) => row(f))}
            </div>
          );
        })}

        <div className="pt-3 pb-1 text-[10px] uppercase tracking-[0.08em] text-mute/80">Derived</div>
        <Derived calc={calc} values={values} industry={industry} />

        <button
          onClick={() => setOpenAssumed((o) => !o)}
          aria-expanded={openAssumed}
          className="flex w-full items-center justify-between py-3 text-[13px] text-mute hover:text-ink"
        >
          <span>Assumed by the model · {build.assumed.length}</span>
          <ChevronRight className={cn("size-3.5 transition-transform", openAssumed && "rotate-90")} />
        </button>
        {openAssumed && (
          <div className="pb-4">
            {hidden.length === 0 && build.assumed.length === 0 && (
              <p className="text-[12px] text-mute">Nothing assumed: every input comes from your data.</p>
            )}
            {hidden.map((f) => row(f))}
            {build.assumed.some((f) => ALWAYS_SHOWN.has(f.key)) && (
              <p className="pt-2 text-[11px] text-mute">
                Also assumed above: {build.assumed.filter((f) => ALWAYS_SHOWN.has(f.key)).map((f) => f.label.toLowerCase()).join(", ")}.
              </p>
            )}
            <p className="pt-2 text-[11px] leading-relaxed text-mute">
              Type a value to replace an assumption. Each one you fill narrows the fair value band.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

function Derived({ calc, values, industry }: { calc: Calc; values: Values; industry: string }) {
  const v = calc.valued;
  const b = v?.base;
  const industrial = sectorOf(industry) === "industrial";
  const p = (k: string) => values[k]?.prior ?? null;
  const priorRev = b?.revenue_prev ?? null;
  const priorGross = industrial && priorRev && p("cost_of_sales") !== null ? (priorRev - p("cost_of_sales")!) / priorRev : null;
  const priorOp =
    industrial && priorRev && p("cost_of_sales") !== null && p("opex") !== null && p("rnd") !== null
      ? (priorRev - p("cost_of_sales")! - p("opex")! - p("rnd")!) / priorRev
      : null;
  const rows: [string, ReactNode, ReactNode][] = b
    ? [
        ["Growth", pct(b.revenue / b.revenue_prev - 1, 0, true), null],
        ...(industrial ? ([["Gross margin", pct((b.revenue - b.cost_of_sales) / b.revenue), priorGross === null ? null : pct(priorGross)]] as [string, ReactNode, ReactNode][]) : []),
        ["Operating margin", pct(b.operating_income / b.revenue), priorOp === null ? null : pct(priorOp)],
        ["FCF", money(b.cfo - b.capex), null],
        ["Net income", money(b.net_income), null],
      ]
    : [];
  if (!b) return <p className="border-b border-rule py-2 text-[12px] text-mute">Shown once revenue, prior revenue and shares are in.</p>;
  return (
    <>
      {rows.map(([label, latest, prior]) => (
        <div key={label} className="grid grid-cols-[minmax(0,1fr)_64px_52px_62px] items-center gap-x-1 border-b border-rule py-[7px] text-[13px] text-mute">
          <span>{label}</span>
          <span className="text-right tnum">{latest}</span>
          <span className="text-right tnum">{prior ?? ""}</span>
          <span className="text-right text-[11px]">derived</span>
        </div>
      ))}
    </>
  );
}

function NumCell({
  value,
  unit,
  money$,
  onCommit,
  className,
  label,
  placeholder = "—",
}: {
  value: number | null;
  unit: FieldDef["unit"];
  money$: "M" | "B";
  onCommit: (v: number | null) => void;
  className?: string;
  label: string;
  placeholder?: string;
}) {
  const [draft, setDraft] = useState<string | null>(null);
  const [bad, setBad] = useState(false);
  const commit = () => {
    if (draft === null) return;
    const n = parseNumber(draft);
    if (Number.isNaN(n)) {
      setBad(true);
      setDraft(null);
      setTimeout(() => setBad(false), 1200);
      return;
    }
    const next = n === null ? null : fromInput(n, unit, money$);
    if (next !== value) onCommit(next);
    setDraft(null);
  };
  return (
    <input
      aria-label={label}
      inputMode="decimal"
      value={draft ?? (value === null ? "" : cellText(value, unit, money$))}
      placeholder={placeholder}
      onFocus={(e) => {
        setDraft(editText(value, unit, money$));
        requestAnimationFrame(() => e.target.select());
      }}
      onChange={(e) => setDraft(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => {
        if (e.key === "Enter") e.currentTarget.blur();
        if (e.key === "Escape") {
          setDraft(null);
          requestAnimationFrame(() => e.currentTarget?.blur());
        }
      }}
      className={cn(
        "w-full rounded-sm bg-transparent px-1 py-0.5 text-right tnum outline-hidden placeholder:text-mute/70 hover:bg-card focus:bg-card focus:ring-1 focus:ring-ink/30",
        placeholder === "required" && "placeholder:text-[10px] placeholder:text-warn/80",
        bad && "ring-1 ring-warn",
        className,
      )}
    />
  );
}
