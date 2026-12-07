import { useMemo, useState } from "react";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import type { FieldDef } from "@/lib/censere/fields";
import { cellText } from "@/lib/censere/format";
import { parsePaste, type PasteMatch } from "@/lib/censere/paste";

type Props = { open: boolean; onOpenChange: (o: boolean) => void; fields: FieldDef[]; unit: "M" | "B"; onApply: (m: PasteMatch[]) => void };

export function PasteDialog({ open, onOpenChange, fields, unit, onApply }: Props) {
  const [text, setText] = useState("");
  const res = useMemo(() => parsePaste(text, fields, unit), [text, fields, unit]);
  return (
    <Dialog open={open} onOpenChange={(o) => { onOpenChange(o); if (!o) setText(""); }}>
      <DialogContent className="max-w-xl border-rule bg-paper">
        <DialogTitle className="font-display text-[22px] font-normal">Paste from Excel</DialogTitle>
        <DialogDescription className="text-[13px] text-mute">
          Copy rows with the line item in the first column, then latest year, then prior year (in ${unit}). Matching rows fill the grid as entered.
        </DialogDescription>
        <textarea
          aria-label="Pasted rows"
          autoFocus
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={"Revenue\t820\t640\nCost of sales\t330\t262\nCash\t210\t180"}
          className="h-32 w-full rounded-md border border-rule bg-card p-3 font-mono text-[12px] outline-hidden focus:border-ink"
        />
        {text.trim() && (
          <div className="max-h-48 overflow-y-auto text-[13px]">
            {res.matches.length === 0 && <p className="text-mute">No rows matched a line item yet.</p>}
            {res.matches.map((m) => (
              <div key={m.field.key} className="grid grid-cols-[minmax(0,1fr)_80px_80px] border-b border-rule py-1.5 tnum">
                <span>{m.field.label}</span>
                <span className="text-right font-medium">{cellText(m.latest, m.field.unit, unit)}</span>
                <span className="text-right text-mute">{m.field.unit === "money" ? cellText(m.prior, m.field.unit, unit) : ""}</span>
              </div>
            ))}
            {res.unmatched.length > 0 && <p className="pt-2 text-[11px] text-mute">Not recognised, skipped: {res.unmatched.join(", ")}</p>}
          </div>
        )}
        <div className="flex justify-end gap-2 text-[13px]">
          <button onClick={() => onOpenChange(false)} className="h-9 rounded-md border border-rule px-3.5">Cancel</button>
          <button disabled={!res.matches.length} onClick={() => { onApply(res.matches); onOpenChange(false); setText(""); }} className="h-9 rounded-md bg-ink px-3.5 text-paper disabled:opacity-40">
            Fill {res.matches.length || ""} rows
          </button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
