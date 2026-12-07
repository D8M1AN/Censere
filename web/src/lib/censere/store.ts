import { useEffect, useReducer, useRef } from "react";
import { DEFAULT_VALUES, type Cell, type Values } from "./fields";
import type { Levers } from "./model";

export type SavedScenario = { id: string; name: string; levers: Levers };
export type State = {
  company: string;
  industry: string;
  /** SIC code typed by the analyst; null = the industry's typical code. */
  sic: number | null;
  /** Headquarters country (ISO code). */
  country: string;
  unit: "M" | "B";
  values: Values;
  levers: Levers;
  saved: SavedScenario[];
  /** IPO offer price range, $ per share. */
  ipo: { low: number | null; high: number | null };
};

export const INITIAL: State = {
  company: "Northwind Robotics",
  industry: "software",
  country: "US",
  sic: null,
  unit: "M",
  values: DEFAULT_VALUES,
  levers: {},
  saved: [
    { id: "s1", name: "Recession", levers: { revenue: -20, cost_of_sales: 5, cash: -20 } },
    { id: "s2", name: "Growth push", levers: { revenue: 30, opex: 25, shares: 10, cash: 20 } },
    { id: "s3", name: "Cost cutting", levers: { opex: -20, cost_of_sales: -10, revenue: -5 } },
  ],
  ipo: { low: 23.33, high: 30 },
};

export type Action =
  | { type: "set"; patch: Partial<State> }
  | { type: "cell"; key: string; cell: Partial<Cell> }
  | { type: "cells"; cells: Record<string, Partial<Cell>> }
  | { type: "lever"; key: keyof Levers; value: number }
  | { type: "save"; name: string }
  | { type: "removeSaved"; id: string }
  | { type: "reset" };

function reducer(s: State, a: Action): State {
  switch (a.type) {
    case "set":
      return { ...s, ...a.patch };
    case "cell":
    case "cells": {
      const cells = a.type === "cell" ? { [a.key]: a.cell } : a.cells;
      const values = { ...s.values };
      for (const [k, c] of Object.entries(cells)) {
        const prev = values[k] ?? { latest: null, prior: null, source: "entered" as const };
        values[k] = { ...prev, ...c };
      }
      return { ...s, values };
    }
    case "lever":
      return { ...s, levers: { ...s.levers, [a.key]: a.value } };
    case "save":
      return { ...s, saved: [...s.saved, { id: `s${Date.now()}`, name: a.name, levers: { ...s.levers } }] };
    case "removeSaved":
      return { ...s, saved: s.saved.filter((x) => x.id !== a.id) };
    case "reset":
      return INITIAL;
  }
}

const KEY = "censere.workspace.v2"; // v2: sliders start at zero

/** Workspace state, kept in this browser between visits. */
export function useWorkspace() {
  const [state, dispatch] = useReducer(reducer, INITIAL);
  const loaded = useRef(false);
  useEffect(() => {
    try {
      const raw = localStorage.getItem(KEY);
      if (raw) dispatch({ type: "set", patch: { ...INITIAL, ...(JSON.parse(raw) as Partial<State>) } });
    } catch {
      /* ignore corrupt storage */
    }
  }, []);
  useEffect(() => {
    if (!loaded.current) return;
    localStorage.setItem(KEY, JSON.stringify(state));
  }, [state]);
  useEffect(() => {
    loaded.current = true;
  }, []);
  return [state, dispatch] as const;
}
