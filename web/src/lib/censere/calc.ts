import { buildInput, type BuildResult } from "./fields";
import { applyScenario, complete, errorFactor, type Completed, type Levers, type ValuationModel } from "./model";

export type Valued = { base: Completed; v0: number; scen: Completed; v1: number; factor: number };
export type Calc = { build: BuildResult; valued: Valued | null };

export function calculate(model: ValuationModel, values: Parameters<typeof buildInput>[0], industry: string, levers: Levers, sic: number | null = null): Calc {
  const build = buildInput(values, industry, sic);
  if (!build.ok) return { build, valued: null };
  const base = complete(build.input);
  const scen = applyScenario(base, levers);
  return {
    build,
    valued: { base, v0: model.predict(base), scen, v1: model.predict(scen), factor: errorFactor(model, build.assumed.length) },
  };
}

export function valueScenario(model: ValuationModel, base: Completed, levers: Levers) {
  const s = applyScenario(base, levers);
  const v = model.predict(s);
  return { v, perShare: v / s.shares_outstanding };
}
