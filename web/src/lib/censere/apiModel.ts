// The trained model, served by the Python API (api/main.py in the repository root).
//
// The UI calls model.predict() synchronously, many times per render (scenarios, sensitivity,
// tornado). So predict() answers from a cache, and every input it has not seen yet is
// collected and sent to POST /api/valuations in one batch after the render. When the answers
// arrive the model object changes, and the UI renders again with the real values.
// Until then a missing value is taken from the closest input already valued (tree models are
// step functions, so it is usually the same number), which keeps sliders from flickering.
// If the API can't be reached the demo model takes over, and the UI says so.
import { useEffect, useMemo, useRef, useState } from "react";
import { demoModel, type Completed, type ValuationModel } from "./model";

const API_URL = (import.meta.env["VITE_API_URL"] as string | undefined)?.replace(/\/$/, "") ?? "";
const MAX_CACHE = 5000;

export type ModelStatus = "loading" | "ready" | "offline";
export type LiveModel = ValuationModel & {
  status: ModelStatus;
  version?: string | undefined;
  /** SIC codes seen in training; others are an unknown industry to the model. */
  knownSic?: Set<number> | undefined;
};

type Entry = { x: Completed; v: number };

const keyOf = (x: Completed) => JSON.stringify(x, Object.keys(x).sort());

/** Distance between two inputs: relative differences, summed; another industry is far away. */
function distance(a: Completed, b: Completed): number {
  if (a.industry !== b.industry) return 1e9;
  let d = 0;
  for (const k of Object.keys(a) as (keyof Completed)[]) {
    const p = a[k];
    const q = b[k];
    if (typeof p === "number" && typeof q === "number") d += Math.abs(p - q) / (Math.abs(p) + Math.abs(q) + 1e-9);
  }
  return d;
}

export function useApiModel(): LiveModel {
  const cache = useRef(new Map<string, Entry>());
  const pending = useRef(new Map<string, Completed>());
  const inFlight = useRef(false);
  const [round, setRound] = useState(0);
  const [status, setStatus] = useState<ModelStatus>("loading");
  const [info, setInfo] = useState<{ factor: number; version: string; knownSic: Set<number> } | null>(null);

  useEffect(() => {
    fetch(`${API_URL}/api/model-info`)
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((j: { typical_error_factor: number; model_version: string; known_sic: number[] }) =>
        setInfo({ factor: j.typical_error_factor, version: j.model_version, knownSic: new Set(j.known_sic) }),
      )
      .catch(() => setStatus("offline"));
  }, []);

  const model = useMemo<LiveModel>(() => {
    if (status === "offline") return { ...demoModel, status };
    return {
      id: `api-${round}`,
      isDemo: false,
      status,
      version: info?.version,
      knownSic: info?.knownSic,
      baseErrorFactor: info?.factor ?? 2.0,
      predict(x: Completed) {
        const key = keyOf(x);
        const hit = cache.current.get(key);
        if (hit) return hit.v;
        pending.current.set(key, x);
        let best: Entry | undefined;
        let bestD = Infinity;
        for (const e of cache.current.values()) {
          const d = distance(x, e.x);
          if (d < bestD) [best, bestD] = [e, d];
        }
        return best?.v ?? Number.NaN;
      },
    };
  }, [round, status, info]);

  // After every render: send what the UI asked for and the cache didn't have.
  useEffect(() => {
    if (status === "offline" || inFlight.current || pending.current.size === 0) return;
    const batch = [...pending.current.entries()];
    pending.current.clear();
    inFlight.current = true;
    fetch(`${API_URL}/api/valuations`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ companies: batch.map(([, x]) => x) }),
    })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then((j: { valuations_musd: number[] }) => {
        if (cache.current.size > MAX_CACHE) cache.current.clear();
        batch.forEach(([k, x], i) => cache.current.set(k, { x, v: j.valuations_musd[i]! }));
        setStatus("ready");
      })
      .catch((e) => {
        console.error("Censere API unreachable, switching to the demo model", e);
        setStatus("offline");
      })
      .finally(() => {
        inFlight.current = false;
        setRound((n) => n + 1); // new model object -> UI renders again with the answers
      });
  });

  return model;
}
