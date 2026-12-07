import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { INDUSTRIES, sicOf } from "@/lib/censere/fields";
import type { ModelStatus } from "@/lib/censere/apiModel";
import { cn } from "@/lib/utils";

type Props = {
  company: string;
  industry: string;
  isDemo: boolean;
  modelStatus?: ModelStatus;
  modelVersion?: string | undefined;
  onCompany: (v: string) => void;
  onIndustry: (v: string) => void;
  sic: number | null;
  knownSic?: Set<number> | undefined;
  onSic: (v: number | null) => void;
  onPaste: () => void;
  onExport: () => void;
  canExport: boolean;
};

export function TopBar(p: Props) {
  return (
    <header className="flex h-16 shrink-0 items-center gap-5 border-b border-rule px-8 print:hidden">
      <div className="font-display text-[22px] italic">Censere</div>
      <div className="h-6 w-px bg-rule" />
      <div className="min-w-0">
        <input
          aria-label="Company name"
          value={p.company}
          onChange={(e) => p.onCompany(e.target.value)}
          placeholder="Company name"
          className="block w-64 truncate rounded-sm bg-transparent font-display text-[19px] leading-tight outline-hidden placeholder:text-mute focus-visible:ring-1 focus-visible:ring-rule"
        />
        <label className="relative inline-flex items-center gap-1 text-[11px] text-mute hover:text-ink focus-within:text-ink focus-within:underline">
          <span className="sr-only">Industry</span>
          <span aria-hidden className="pr-3">{INDUSTRIES.find((i) => i.key === p.industry)?.label}</span>
          <select
            value={p.industry}
            onChange={(e) => p.onIndustry(e.target.value)}
            className="absolute inset-0 cursor-pointer appearance-none opacity-0"
          >
            {INDUSTRIES.map((i) => (
              <option key={i.key} value={i.key}>
                {i.label}
              </option>
            ))}
          </select>
          <ChevronDown className="pointer-events-none absolute right-0 size-2.5" aria-hidden />
        </label>
        <SicInput {...p} />
      </div>
      {p.isDemo && (
        <span
          className="ml-2 rounded border border-gold/50 px-2 py-0.5 text-[11px] text-gold"
          title={p.modelStatus === "offline"
            ? "The model server can't be reached: valuations come from a demo model with sector multiples"
            : "Valuations come from a demo model with sector multiples, not the trained model"}
        >
          {p.modelStatus === "offline" ? "Demo model · server offline" : "Demo model"}
        </span>
      )}
      {!p.isDemo && (
        <span
          className="ml-2 rounded border border-rule px-2 py-0.5 text-[11px] text-mute"
          title={`Valuations come from the trained model${p.modelVersion ? ` (${p.modelVersion})` : ""}, trained on public companies`}
        >
          Trained model
        </span>
      )}
      <div className="ml-auto flex gap-2 text-[13px]">
        <button onClick={p.onPaste} className="h-9 rounded-md border border-rule px-3.5 hover:bg-card">
          Paste from Excel
        </button>
        <button
          onClick={p.onExport}
          disabled={!p.canExport}
          className="h-9 rounded-md bg-ink px-3.5 text-paper hover:bg-ink/90 disabled:opacity-40"
        >
          Export memo
        </button>
      </div>
    </header>
  );
}

/** SIC code: typed by the analyst, or the industry's typical code (shown greyed). */
function SicInput({ industry, sic, knownSic, onSic }: Props) {
  const [draft, setDraft] = useState<string | null>(null);
  const shown = sicOf(industry, sic);
  const unknown = knownSic !== undefined && !knownSic.has(shown);
  const commit = () => {
    if (draft === null) return;
    const t = draft.trim();
    const n = Number(t);
    if (t === "") onSic(null);
    else if (Number.isInteger(n) && n >= 100 && n <= 9999) onSic(n);
    setDraft(null);
  };
  return (
    <span className="ml-2 inline-flex items-center gap-1 text-[11px] text-mute">
      <label htmlFor="sic-code">· SIC</label>
      <input
        id="sic-code"
        inputMode="numeric"
        maxLength={4}
        value={draft ?? String(shown)}
        title={sic === null ? "Typical code for this industry. Type the company's own SIC code to use it instead." : "SIC code typed for this company. Clear it to use the industry's typical code."}
        onFocus={(e) => {
          setDraft(sic === null ? "" : String(sic));
          requestAnimationFrame(() => e.target.select());
        }}
        onChange={(e) => setDraft(e.target.value.replace(/\D/g, ""))}
        onBlur={commit}
        onKeyDown={(e) => {
          if (e.key === "Enter") e.currentTarget.blur();
          if (e.key === "Escape") {
            setDraft(null);
            requestAnimationFrame(() => e.currentTarget?.blur());
          }
        }}
        placeholder={String(sicOf(industry, null))}
        className={cn(
          "w-10 rounded-sm bg-transparent px-0.5 tnum outline-hidden hover:bg-card focus:bg-card focus:ring-1 focus:ring-ink/30",
          sic === null ? "text-mute" : "font-medium text-ink",
        )}
      />
      {unknown && <span className="text-warn" title="The model never saw this SIC code in training, so it treats the industry as unknown">not in training data</span>}
    </span>
  );
}
