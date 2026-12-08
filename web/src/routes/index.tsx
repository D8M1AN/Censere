import { createFileRoute } from "@tanstack/react-router";
import { useMemo, useState } from "react";
import { TopBar } from "@/components/censere/TopBar";
import { InputsGrid } from "@/components/censere/InputsGrid";
import { Center } from "@/components/censere/Center";
import { Studio } from "@/components/censere/Studio";
import { PasteDialog } from "@/components/censere/PasteDialog";
import { Memo } from "@/components/censere/Memo";
import { calculate } from "@/lib/censere/calc";
import { FIELDS, industryOfSic, sectorOf, type Cell } from "@/lib/censere/fields";
import { useApiModel } from "@/lib/censere/apiModel";
import { useWorkspace } from "@/lib/censere/store";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Censere · IPO valuation workspace" },
      { name: "description", content: "Value a company before its IPO, bend the numbers with scenarios and export a memo." },
      { property: "og:title", content: "Censere · IPO valuation workspace" },
      { property: "og:description", content: "Value a company before its IPO, bend the numbers with scenarios and export a memo." },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary_large_image" },
    ],
  }),
  component: Index,
});

function Index() {
  const [s, dispatch] = useWorkspace();
  const [pasteOpen, setPasteOpen] = useState(false);
  const model = useApiModel();
  const calc = useMemo(() => calculate(model, s.values, s.industry, s.levers, s.sic), [model, s.values, s.industry, s.levers, s.sic]);
  const fields = FIELDS[sectorOf(s.industry)];

  return (
    <>
      <div className="flex min-h-screen flex-col lg:h-screen print:hidden">
        <TopBar
          company={s.company}
          industry={s.industry}
          isDemo={model.isDemo}
          modelStatus={model.status}
          modelVersion={model.version}
          onCompany={(company) => dispatch({ type: "set", patch: { company } })}
          onIndustry={(industry) => dispatch({ type: "set", patch: { industry, sic: null } })}
          sic={s.sic}
          knownSic={model.knownSic}
          onSic={(sic) => dispatch({ type: "set", patch: sic === null ? { sic } : { sic, industry: industryOfSic(sic) } })}
          onPaste={() => setPasteOpen(true)}
          onExport={() => window.print()}
          canExport={!!calc.valued}
        />
        <main className="grid min-h-0 flex-1 grid-cols-1 md:grid-cols-[330px_minmax(0,1fr)] lg:grid-cols-[330px_minmax(0,1fr)_320px]">
          <aside className="order-2 min-h-0 border-rule md:order-1 md:border-r lg:overflow-hidden" aria-label="Financials">
            <InputsGrid
              industry={s.industry}
              country={s.country}
              onCountry={(country) => dispatch({ type: "set", patch: { country } })}
              values={s.values}
              unit={s.unit}
              calc={calc}
              onUnit={(unit) => dispatch({ type: "set", patch: { unit } })}
              onCell={(key, cell) => dispatch({ type: "cell", key, cell })}
            />
          </aside>
          <section className="order-1 min-h-0 md:order-2 lg:overflow-hidden">
            <Center
              calc={calc}
              model={model}
              levers={s.levers}
              saved={s.saved}
              ipo={s.ipo}
              firstLabel={fields[0]!.label}
              onIpo={(ipo) => dispatch({ type: "set", patch: { ipo } })}
              onRemoveSaved={(id) => dispatch({ type: "removeSaved", id })}
            />
          </section>
          <aside className="order-3 min-h-0 border-t border-rule md:col-span-2 lg:col-span-1 lg:overflow-y-auto lg:border-l lg:border-t-0" aria-label="Scenario studio">
            <Studio
              calc={calc}
              model={model}
              levers={s.levers}
              savedCount={s.saved.length}
              onLevers={(levers) => dispatch({ type: "set", patch: { levers } })}
              onLever={(key, value) => dispatch({ type: "lever", key, value })}
              onSave={(name) => dispatch({ type: "save", name })}
            />
          </aside>
        </main>
      </div>
      {model.status === "loading" && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-paper print:hidden" role="status">
          <p className="font-display text-[19px] italic text-mute">Loading the valuation model…</p>
        </div>
      )}
      <Memo calc={calc} model={model} company={s.company} industry={s.industry} values={s.values} levers={s.levers} saved={s.saved} ipo={s.ipo} />
      <PasteDialog
        open={pasteOpen}
        onOpenChange={setPasteOpen}
        fields={fields}
        unit={s.unit}
        onApply={(matches) => {
          const cells: Record<string, Partial<Cell>> = {};
          for (const m of matches) cells[m.field.key] = { latest: m.latest, ...(m.field.unit === "money" ? { prior: m.prior } : {}), source: "entered" };
          dispatch({ type: "cells", cells });
        }}
      />
    </>
  );
}
