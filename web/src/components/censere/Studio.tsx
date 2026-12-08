import { useState } from "react";
import type { Calc } from "@/lib/censere/calc";
import { signedPct } from "@/lib/censere/format";
import { LEVERS, LEVER_KEYS, PRESETS, tornado, type LeverKey, type Levers, type ValuationModel } from "@/lib/censere/model";
import { cn } from "@/lib/utils";

type Props = {
  calc: Calc;
  model: ValuationModel;
  levers: Levers;
  savedCount: number;
  onLevers: (l: Levers) => void;
  onLever: (k: LeverKey, v: number) => void;
  onSave: (name: string) => void;
};

const same = (a: Levers, b: Levers) => LEVER_KEYS.every((k) => (a[k] ?? 0) === (b[k] ?? 0));

export function Studio(p: Props) {
  const [naming, setNaming] = useState<string | null>(null);
  const active = Object.entries(PRESETS).find(([, l]) => same(l, p.levers))?.[0];
  const v = p.calc.valued;
  const disabled = !v;

  return (
    <div className="px-6 pb-8 pt-6">
      <h2 className="font-display text-[19px]">Scenario studio</h2>
      <div className="mt-4 flex flex-wrap gap-1.5">
        {Object.entries(PRESETS).map(([name, l]) => (
          <button
            key={name}
            aria-pressed={active === name}
            onClick={() => p.onLevers(l)}
            className={cn("rounded border px-2.5 py-1 text-[12px]", active === name ? "border-ink bg-ink text-paper" : "border-rule hover:bg-card")}
          >
            {name}
          </button>
        ))}
        <button onClick={() => p.onLevers({})} className="px-2.5 py-1 text-[12px] text-mute hover:text-ink">
          Reset
        </button>
      </div>

      <div className="mt-5 space-y-3">
        {LEVER_KEYS.map((k) => {
          const val = p.levers[k] ?? 0;
          const id = `lever-${k}`;
          return (
            <div key={k}>
              <div className="flex justify-between text-[13px]">
                <label htmlFor={id}>{LEVERS[k].label}</label>
                <span className={cn("tnum", val ? "font-semibold" : "text-mute")}>{val > 0 ? "+" : ""}{val}%</span>
              </div>
              <input
                id={id}
                type="range"
                className="lever mt-1"
                min={LEVERS[k].min}
                max={LEVERS[k].max}
                step={1}
                value={val}
                onChange={(e) => p.onLever(k, Number(e.target.value))}
              />
            </div>
          );
        })}
      </div>

      {naming === null ? (
        <button
          disabled={disabled}
          onClick={() => setNaming(active ?? `Scenario ${p.savedCount + 1}`)}
          className="mt-5 h-9 w-full rounded-md bg-gold text-[13px] font-medium text-paper hover:bg-gold/90 disabled:opacity-40"
        >
          Save scenario
        </button>
      ) : (
        <form
          className="mt-5 flex gap-1.5"
          onSubmit={(e) => {
            e.preventDefault();
            if (!naming.trim()) return;
            p.onSave(naming.trim().slice(0, 40));
            setNaming(null);
          }}
        >
          <input
            autoFocus
            aria-label="Scenario name"
            value={naming}
            maxLength={40}
            onChange={(e) => setNaming(e.target.value)}
            onKeyDown={(e) => e.key === "Escape" && setNaming(null)}
            className="h-9 min-w-0 flex-1 rounded-md border border-rule bg-card px-2 text-[13px] outline-hidden focus:border-ink"
          />
          <button className="h-9 rounded-md bg-gold px-3 text-[13px] text-paper">Save</button>
          <button type="button" onClick={() => setNaming(null)} className="h-9 px-2 text-[12px] text-mute hover:text-ink">Cancel</button>
        </form>
      )}

      <h3 className="mt-7 border-b border-rule pb-2 text-[13px] font-medium">What moves the value (tornado)</h3>
      {!v ? <p className="pt-4 text-[12px] text-mute">Available once the company is valued.</p> : <Tornado {...p} />}
    </div>
  );
}

function Tornado({ calc, model }: Props) {
  const rows = tornado(model, calc.valued!.base);
  const m = Math.max(1, ...rows.flatMap((r) => [Math.abs(r.low), Math.abs(r.high)]));
  const bar = (x: number) => ({ left: `${50 + Math.min(0, x) / m * 50}%`, width: `${Math.abs(x) / m * 50}%` });
  return (
    <div className="pt-3">
      <p className="text-[11px] text-mute">Each lever moved ±20% on its own. Longest bars matter most.</p>
      <div className="mt-3 space-y-2">
        {rows.map((r) => (
          <div key={r.key} className="grid grid-cols-[86px_minmax(0,1fr)] items-center gap-2 text-[11px] text-mute" title={`${r.down}%: ${signedPct(r.low)} · ${r.up > 0 ? "+" : ""}${r.up}%: ${signedPct(r.high)}`}>
            <span className="truncate">{r.label}</span>
            <div className="relative h-2.5">
              <div className="absolute inset-y-[-3px] left-1/2 w-px bg-rule" />
              <div className="absolute inset-y-0 bg-bar" style={bar(r.low)} />
              <div className="absolute inset-y-0 bg-ink" style={bar(r.high)} />
            </div>
          </div>
        ))}
      </div>
      <div className="mt-2 flex justify-between pl-[94px] text-[10px] text-mute/80 tnum">
        <span>{signedPct(-m)}</span><span><span className="inline-block size-2 bg-bar" /> down · <span className="inline-block size-2 bg-ink" /> up</span><span>{signedPct(m)}</span>
      </div>
    </div>
  );
}

