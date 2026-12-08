import type { Calc } from "@/lib/censere/calc";
import { valueScenario } from "@/lib/censere/calc";
import { FIELDS, cellOf, industryLabel, isAssumed, sectorOf, type Values } from "@/lib/censere/fields";
import { cellText, money, signedPct } from "@/lib/censere/format";
import { LEVERS, LEVER_KEYS, tornado, type Levers, type ValuationModel } from "@/lib/censere/model";
import type { SavedScenario, State } from "@/lib/censere/store";

const leverText = (l: Levers) => LEVER_KEYS.filter((k) => l[k]).map((k) => `${LEVERS[k].label} ${l[k]! > 0 ? "+" : ""}${l[k]}%`).join(", ") || "No changes";

export function Memo({ calc, model, company, industry, values, levers, saved, ipo }: { calc: Calc; model: ValuationModel; company: string; industry: string; values: Values; levers: Levers; saved: SavedScenario[]; ipo: State["ipo"] }) {
  const v = calc.valued;
  if (!v) return null;
  const sh = v.base.shares_outstanding;
  const rows = [{ name: "Today", levers: {} as Levers }, { name: "Current scenario", levers }, ...saved];
  return (
    <article className="hidden text-[11px] text-ink print:block">
      <header className="border-b border-ink pb-3">
        <div className="font-display text-[14px] italic">Censere · Valuation memo</div>
        <h1 className="font-display text-[26px]">{company || "Untitled company"}</h1>
        <p className="text-mute">{industryLabel(industry)} · {new Date().toLocaleDateString("en-US", { dateStyle: "long" })} · {model.isDemo ? "Demo model (sector multiples), not the trained model" : "Trained model"}</p>
      </header>
      <section className="mt-4 grid grid-cols-3 gap-4">
        <div><div className="text-mute">Estimated valuation</div><div className="font-display text-[30px]">{money(v.v0)}</div></div>
        <div><div className="text-mute">Per share</div><div className="font-display text-[22px]">${(v.v0 / sh).toFixed(2)}</div></div>
        <div><div className="text-mute">Valuation / revenue</div><div className="font-display text-[22px]">{(v.v0 / v.base.revenue).toFixed(1)}x</div></div>
      </section>
      <p className="mt-2">Fair value band {money(v.v0 / v.factor)} – {money(v.v0 * v.factor)} (×{v.factor.toFixed(2)}, {calc.build.assumed.length} inputs assumed).{ipo.low !== null && ipo.high !== null && <> IPO offer range ${ipo.low}–${ipo.high} per share = {money(ipo.low * sh)} – {money(ipo.high * sh)}.</>}</p>
      <h2 className="mt-5 font-display text-[16px]">Scenarios</h2>
      <table className="mt-1 w-full border-collapse">
        <thead><tr className="border-b border-ink text-left text-mute"><th className="py-1">Scenario</th><th>Levers</th><th className="text-right">Valuation</th><th className="text-right">Per share</th><th className="text-right">vs today</th></tr></thead>
        <tbody>{rows.map((r, i) => { const s = valueScenario(model, v.base, r.levers); return (
          <tr key={i} className="border-b border-rule"><td className="py-1">{r.name}</td><td>{leverText(r.levers)}</td><td className="text-right">{money(s.v)}</td><td className="text-right">${s.perShare.toFixed(2)}</td><td className="text-right">{signedPct((s.v / v.v0 - 1) * 100)}</td></tr>); })}</tbody>
      </table>
      <h2 className="mt-5 font-display text-[16px]">What moves the value (each lever ±20%)</h2>
      <table className="mt-1 w-full"><tbody>{tornado(model, v.base).map((t) => <tr key={t.key} className="border-b border-rule"><td className="py-1">{t.label}</td><td className="text-right">{t.down}%: {signedPct(t.low)}</td><td className="text-right">{t.up > 0 ? "+" : ""}{t.up}%: {signedPct(t.high)}</td></tr>)}</tbody></table>
      <h2 className="mt-5 font-display text-[16px]">Inputs ($M)</h2>
      <table className="mt-1 w-full"><thead><tr className="border-b border-ink text-left text-mute"><th className="py-1">Line item</th><th className="text-right">Latest</th><th className="text-right">Prior</th><th className="text-right">Source</th></tr></thead>
        <tbody>{FIELDS[sectorOf(industry)].map((f) => { const c = cellOf(values, f); const a = isAssumed(values, f); return (
          <tr key={f.key} className="border-b border-rule"><td className="py-1">{f.label}</td><td className="text-right">{cellText(a && f.typical ? f.typical(v.base.revenue) : c.latest, f.unit, "M")}</td><td className="text-right">{f.unit === "money" ? cellText(c.prior, f.unit, "M") : ""}</td><td className="text-right">{a ? `assumed (${f.typicalNote})` : "entered"}</td></tr>); })}</tbody></table>
      <p className="mt-4 text-mute">Derived: operating income {money(v.base.operating_income)}, net income {money(v.base.net_income)} (tax 21%), FCF {money(v.base.cfo - v.base.capex)}.</p>
    </article>
  );
}
