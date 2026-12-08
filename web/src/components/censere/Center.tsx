import { useState, type ReactNode } from "react";
import { X } from "lucide-react";
import type { Calc } from "@/lib/censere/calc";
import { valueScenario } from "@/lib/censere/calc";
import { money, signedPct } from "@/lib/censere/format";
import type { Levers, ValuationModel } from "@/lib/censere/model";
import type { SavedScenario, State } from "@/lib/censere/store";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { cn } from "@/lib/utils";

const logPos = (v: number, lo: number, hi: number) =>
  Math.min(100, Math.max(0, ((Math.log(v) - Math.log(lo)) / (Math.log(hi) - Math.log(lo))) * 100));

type Props = {
  calc: Calc;
  model: ValuationModel;
  levers: Levers;
  saved: SavedScenario[];
  ipo: State["ipo"];
  firstLabel: string;
  onIpo: (ipo: State["ipo"]) => void;
  onRemoveSaved: (id: string) => void;
};

export function Center(p: Props) {
  const v = p.calc.valued;
  if (!v || !p.calc.build.ok) {
    const missing = p.calc.build.ok ? [] : p.calc.build.missing;
    return (
      <div className="px-10 pt-8">
        <div className="text-[11px] uppercase tracking-[0.12em] text-mute">Estimated valuation</div>
        <div className="mt-3 font-display text-[72px] leading-none text-mute/40">$—</div>
        <p className="mt-6 max-w-md text-[14px] leading-relaxed text-mute">
          To value the company, fill in {missing.map((m, i) => (
            <span key={m}>
              <span className="text-ink">{m}</span>
              {i < missing.length - 2 ? ", " : i === missing.length - 2 ? " and " : ""}
            </span>
          ))}{" "}
          in the Financials grid.
        </p>
      </div>
    );
  }
  const { base, v0, v1, factor } = v;
  const perShare = v0 / base.shares_outstanding;
  const scenChange = (v1 / v0 - 1) * 100;
  const hasScenario = Object.values(p.levers).some((x) => x);
  const lo = v0 / factor;
  const hi = v0 * factor;
  const ipoLow = p.ipo.low !== null ? p.ipo.low * base.shares_outstanding : null;
  const ipoHigh = p.ipo.high !== null ? p.ipo.high * base.shares_outstanding : null;
  const pts = [lo, hi, v1, ...(ipoLow ? [ipoLow] : []), ...(ipoHigh ? [ipoHigh] : [])];
  const dLo = Math.min(...pts) < lo ? Math.min(...pts) / 1.08 : lo;
  const dHi = Math.max(...pts) > hi ? Math.max(...pts) * 1.08 : hi;
  const pos = (x: number) => logPos(x, dLo, dHi);
  const pToday = pos(v0);
  const pScen = pos(v1);
  const scenRight = v1 >= v0;

  return (
    <div className="flex h-full flex-col">
      <section className="shrink-0 px-10 pt-7" aria-label="Valuation">
        <div className="text-[11px] uppercase tracking-[0.12em] text-mute">Estimated valuation</div>
        <div className="mt-2 flex flex-wrap items-baseline gap-x-8 gap-y-1">
          <div className="font-display text-[76px] leading-[0.95] tracking-[-0.02em] tnum" data-testid="valuation">
            {money(v0)}
          </div>
          <div className="text-[13px] text-mute">
            <span className="font-display text-[22px] text-ink tnum">${perShare.toFixed(2)}</span> per share
          </div>
          <div className="text-[13px] text-mute">
            <span className="font-display text-[22px] text-ink tnum">{(v0 / base.revenue).toFixed(1)}x</span> revenue
          </div>
        </div>

        <div className="mt-12">
          <div className="relative h-4 text-[11px] text-mute">
            <span className="absolute -translate-x-0" style={{ left: `${pos(lo)}%` }}>
              Fair value {money(lo)}
            </span>
            <span className="absolute -translate-x-full" style={{ left: `${pos(hi)}%` }}>
              {money(hi)}
            </span>
          </div>
          <div className="relative mt-1.5 h-[9px]">
            <div className="absolute inset-y-0 rounded-full bg-track" style={{ left: 0, right: 0 }} />
            <div
              className="absolute inset-y-0 rounded-full bg-rule"
              style={{ left: `${pos(lo)}%`, width: `${pos(hi) - pos(lo)}%` }}
              aria-hidden
            />
            {ipoLow !== null && ipoHigh !== null && (
              <div
                className="absolute inset-y-0 rounded-full bg-bar"
                style={{ left: `${pos(Math.min(ipoLow, ipoHigh))}%`, width: `${Math.max(0.6, pos(Math.max(ipoLow, ipoHigh)) - pos(Math.min(ipoLow, ipoHigh)))}%` }}
              />
            )}
            <div className="absolute -top-[5px] h-[19px] w-[2px] -translate-x-1/2 bg-ink" style={{ left: `${pToday}%` }} />
            {hasScenario && (
              <div className="absolute -top-[5px] h-[19px] w-[2px] -translate-x-1/2 bg-gold" style={{ left: `${pScen}%` }} />
            )}
          </div>
          <div className="relative mt-2 h-4 text-[11px]">
            <span
              className={cn("absolute whitespace-nowrap text-ink", hasScenario ? (scenRight ? "-translate-x-full pr-2" : "pl-2") : "-translate-x-1/2")}
              style={{ left: `${pToday}%` }}
            >
              Today
            </span>
            {hasScenario && (
              <span
                // Near an edge the label is pinned to that edge instead of running off the band.
                className={cn("absolute whitespace-nowrap text-gold", scenRight ? (pScen > 70 ? "" : "pl-2") : pScen < 30 ? "" : "-translate-x-full pr-2")}
                style={scenRight ? (pScen > 70 ? { right: 0 } : { left: `${pScen}%` }) : pScen < 30 ? { left: 0 } : { left: `${pScen}%` }}
                data-testid="scenario-marker"
              >
                Scenario {money(v1)} ({signedPct(scenChange)})
              </span>
            )}
          </div>
          <div className="relative mt-2 h-4 text-[11px] text-mute">
            <IpoEditor ipo={p.ipo} shares={base.shares_outstanding} onIpo={p.onIpo}>
              {ipoLow !== null && ipoHigh !== null ? (
                <span className="absolute whitespace-nowrap hover:text-ink" style={{ left: `${pos(Math.min(ipoLow, ipoHigh))}%` }}>
                  IPO range {money(Math.min(ipoLow, ipoHigh))}–{money(Math.max(ipoLow, ipoHigh))}
                </span>
              ) : (
                <span className="whitespace-nowrap underline decoration-rule underline-offset-2 hover:text-ink">+ Add IPO offer range</span>
              )}
            </IpoEditor>
          </div>
          <p className="mt-4 text-[11px] text-mute/80">
            Band ×{factor.toFixed(2).replace(/0$/, "")} around the estimate · widens with each assumed input ({p.calc.build.assumed.length})
          </p>
        </div>
      </section>

      <div className="mx-10 mt-6 border-t border-rule" />

      <section className="min-h-0 flex-1 overflow-y-auto px-10 pb-8 pt-7" aria-label="Scenarios against fair value">
        <h2 className="font-display text-[19px]">Scenarios against fair value</h2>
        <FootballField {...p} />
      </section>
    </div>
  );
}

/** Round values ($M) for the axis on a log scale: 1, 2, 5 × 10^k inside [lo, hi]; only 1 × 10^k if that's too many. */
function axisTicks(lo: number, hi: number): number[] {
  const all: number[] = [];
  for (let e = Math.floor(Math.log10(lo)); e <= Math.ceil(Math.log10(hi)); e++) {
    for (const m of [1, 2, 5]) {
      const t = m * 10 ** e;
      if (t >= lo && t <= hi) all.push(t);
    }
  }
  return all.length > 7 ? all.filter((t) => Math.log10(t) % 1 === 0) : all;
}

const ROW = "grid grid-cols-[120px_minmax(0,1fr)_96px_16px] items-center gap-3";

// Every scenario on one shared value axis: a dot for the estimate, a bar for the likely range,
// and a dashed line at today's value so each scenario reads as "left of today = worth less".
function FootballField({ calc, model, saved, onRemoveSaved }: Props) {
  const [hover, setHover] = useState<string | null>(null);
  const v = calc.valued!;
  const f = v.factor;
  const rows = [
    { id: "today", name: "Today", v: v.v0, today: true },
    ...saved.map((s) => ({ id: s.id, name: s.name, v: valueScenario(model, v.base, s.levers).v, today: false })),
  ];
  const lo = Math.min(...rows.map((r) => r.v / f)) / 1.1;
  const hi = Math.max(...rows.map((r) => r.v * f)) * 1.1;
  const ticks = axisTicks(lo, hi);
  const x = (val: number) => `${logPos(val, lo, hi)}%`;

  // Grid lines and the today line, drawn in every row so they run unbroken through the chart.
  const guides = (
    <>
      {ticks.map((t) => (
        <div key={t} className="absolute inset-y-0 w-px bg-rule" style={{ left: x(t) }} aria-hidden />
      ))}
      <div className="absolute inset-y-0 border-l border-dashed border-ink/50" style={{ left: x(v.v0) }} aria-hidden />
    </>
  );

  return (
    <div className="mt-5 text-[13px]">
      <div className={cn(ROW, "text-[11px]")}>
        <span />
        <div className="relative h-5">
          {guides}
          <span className="absolute top-0 -translate-x-1/2 whitespace-nowrap bg-paper px-1 text-ink" style={{ left: x(v.v0) }}>
            Today {money(v.v0)}
          </span>
        </div>
        <span />
        <span />
      </div>

      {rows.map((r) => {
        const change = (r.v / v.v0 - 1) * 100;
        return (
          <div
            key={r.id}
            className={cn(ROW, "rounded-sm", hover === r.id && "bg-card")}
            onMouseEnter={() => setHover(r.id)}
            onMouseLeave={() => setHover(null)}
          >
            <span className={cn("truncate py-3 pl-1", r.today && "font-medium")}>{r.name}</span>
            <div className="relative h-11">
              {guides}
              <div
                className={cn("absolute top-1/2 h-2 -translate-y-1/2 rounded-full", r.today ? "bg-bar-strong/35" : "bg-bar/45")}
                style={{ left: x(r.v / f), width: `${logPos(r.v * f, lo, hi) - logPos(r.v / f, lo, hi)}%` }}
              />
              <div
                className={cn("absolute top-1/2 size-3 -translate-x-1/2 -translate-y-1/2 rounded-full ring-2 ring-paper", r.today ? "bg-ink" : "bg-bar-strong")}
                style={{ left: x(r.v) }}
              />
              {hover === r.id && (
                <div
                  role="tooltip"
                  className="pointer-events-none absolute bottom-full z-10 -translate-x-1/2 whitespace-nowrap rounded border border-rule bg-card px-2.5 py-1.5 text-[11px] shadow-sm"
                  style={{ left: x(r.v) }}
                >
                  <div className="font-medium text-ink">{r.name}: {money(r.v)}{!r.today && <span className="text-mute"> ({signedPct(change)} vs today)</span>}</div>
                  <div className="text-mute">Likely range {money(r.v / f)} – {money(r.v * f)}</div>
                </div>
              )}
            </div>
            <span className="text-right leading-tight tnum">
              <span className={cn(r.today && "font-medium")}>{money(r.v)}</span>
              {!r.today && <span className="block text-[11px] text-mute">{signedPct(change)} vs today</span>}
            </span>
            {r.today ? (
              <span />
            ) : (
              <button
                aria-label={`Remove ${r.name}`}
                onClick={() => onRemoveSaved(r.id)}
                className="text-mute/50 hover:text-ink focus-visible:text-ink"
              >
                <X className="size-3.5" />
              </button>
            )}
          </div>
        );
      })}

      <div className={cn(ROW, "text-[11px] text-mute")}>
        <span />
        <div className="relative h-5">
          {ticks.map((t) => (
            <span key={t} className="absolute top-1 -translate-x-1/2 tnum" style={{ left: x(t) }}>
              {money(t, 0)}
            </span>
          ))}
        </div>
        <span />
        <span />
      </div>

      <div className="mt-4 flex flex-wrap items-center gap-x-5 gap-y-1 text-[11px] text-mute">
        <span className="flex items-center gap-1.5"><span className="size-2.5 rounded-full bg-bar-strong" />Estimate</span>
        <span className="flex items-center gap-1.5"><span className="h-2 w-6 rounded-full bg-bar/45" />Likely range (estimate ÷ {f.toFixed(1)} to × {f.toFixed(1)})</span>
        <span className="flex items-center gap-1.5"><span className="h-3 border-l border-dashed border-ink/50" />Today's value</span>
      </div>
      {saved.length === 0 && (
        <p className="mt-3 text-[12px] text-mute">Save a scenario in the studio to compare it with today here.</p>
      )}
    </div>
  );
}

function IpoEditor({ ipo, shares, onIpo, children }: { ipo: State["ipo"]; shares: number; onIpo: (i: State["ipo"]) => void; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  const [low, setLow] = useState("");
  const [high, setHigh] = useState("");
  const l = Number(low);
  const h = Number(high);
  const valid = low !== "" && high !== "" && l > 0 && h > 0 && l <= h;
  return (
    <Popover
      open={open}
      onOpenChange={(o) => {
        setOpen(o);
        if (o) {
          setLow(ipo.low !== null ? String(ipo.low) : "");
          setHigh(ipo.high !== null ? String(ipo.high) : "");
        }
      }}
    >
      <PopoverTrigger className="text-left">{children}</PopoverTrigger>
      <PopoverContent align="start" className="w-72 border-rule bg-card p-4 text-[13px] shadow-sm">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!valid) return;
            onIpo({ low: l, high: h });
            setOpen(false);
          }}
        >
          <div className="font-display text-[16px]">IPO offer range</div>
          <p className="mt-1 text-[11px] text-mute">Price per share from the filing. Market value uses {shares.toLocaleString("en-US")}M shares.</p>
          <div className="mt-3 flex items-center gap-2">
            <label className="flex-1">
              <span className="sr-only">Low price per share</span>
              <input autoFocus inputMode="decimal" value={low} onChange={(e) => setLow(e.target.value)} placeholder="$ low" className="h-8 w-full rounded border border-rule bg-paper px-2 text-right tnum outline-hidden focus:border-ink" />
            </label>
            <span className="text-mute">–</span>
            <label className="flex-1">
              <span className="sr-only">High price per share</span>
              <input inputMode="decimal" value={high} onChange={(e) => setHigh(e.target.value)} placeholder="$ high" className="h-8 w-full rounded border border-rule bg-paper px-2 text-right tnum outline-hidden focus:border-ink" />
            </label>
          </div>
          <p className="mt-2 h-4 text-[11px] text-mute tnum">
            {valid ? `${money(l * shares)} – ${money(h * shares)}` : low && high && l > h ? "Low must not exceed high" : ""}
          </p>
          <div className="mt-2 flex justify-between">
            {ipo.low !== null ? (
              <button type="button" onClick={() => { onIpo({ low: null, high: null }); setOpen(false); }} className="text-[12px] text-mute hover:text-ink">
                Remove
              </button>
            ) : <span />}
            <button disabled={!valid} className="h-8 rounded-md bg-ink px-3 text-paper disabled:opacity-40">Set range</button>
          </div>
        </form>
      </PopoverContent>
    </Popover>
  );
}
