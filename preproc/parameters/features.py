"""
Feature selection, read from parameters.py (the single source of truth).

Every component that picks, renames or drops features goes through this module:
    preproc/preproc_pipeline.py   builds X with build_features()
    pipeline/pipeline.py          routes only feature_names() columns to the model

To change the features, edit parameters.py (PARAMETERS, HELPERS, SECTORS, SELECTION).
Nothing in this file lists features by hand.

Input formats accepted by build_features() / parameters_from_tags():
    - wide table of SEC tags, columns named "Tag" or "Tag_unit"
      (e.g. "Revenues" or "Revenues_USD"), one row per company-period
    - table that already has parameter columns (e.g. "revenue"): used as is
    - table with columns named after an entry's "aliases"
      (e.g. "annual_revenue" in the market-data CSV): read as that parameter
"""
import pandas as pd

from preproc.parameters.parameters import HELPERS, INDUSTRIES, PARAMETERS, SECTORS, SELECTION

ALL_SECTORS = list(SECTORS)


# ---------------- Sectors ----------------

def sector_of(sic, groups=SECTORS):
    """Group name for a SIC code, using the ranges in `groups` (SECTORS by default).
    None if sic is missing."""
    if pd.isna(sic):
        return None
    sic = int(sic)
    fallback = None
    for name, spec in groups.items():
        ranges = spec["sic_ranges"]
        if not isinstance(ranges, list):        # "all other SIC codes"
            fallback = name
            continue
        if any(lo <= sic <= hi for lo, hi in ranges):
            return name
    return fallback


def industry_of(sic):
    """Industry group for a SIC code, using INDUSTRIES. None if sic is missing."""
    return sector_of(sic, INDUSTRIES)


def sectors_in(df):
    """Sectors present in df (from its "sic" column). All sectors if there is no SIC."""
    if "sic" not in df.columns:
        return ALL_SECTORS
    found = {sector_of(s) for s in df["sic"].dropna().unique()}
    return [s for s in ALL_SECTORS if s in found] or ALL_SECTORS


# ---------------- Which parameters are features ----------------

def feature_names(sectors=None, exclude=()):
    """
    Parameters selected as features, in dictionary order.

    sectors=None      -> every parameter whose status is in SELECTION["status"]
    sectors=[...]     -> only those that apply to ALL the given sectors
                         (otherwise some rows would be "not applicable")
    exclude           -> names to leave out, e.g. the target
    """
    chosen = []
    for name, p in PARAMETERS.items():
        if p["status"] not in SELECTION["status"] or name in exclude:
            continue
        applies_to = p.get("sectors", ALL_SECTORS)
        if sectors is not None and not set(sectors) <= set(applies_to):
            continue
        chosen.append(name)
    return chosen


def zero_fill_names(names):
    """Among `names`, the parameters where a missing value means 0."""
    return [n for n in names if PARAMETERS[n].get("missing_means") == "zero"]


def required_tags():
    """Every (taxonomy, tag) the dictionary reads, parameters and helpers.
    Use it to filter the facts table before pivoting (e.g. SQL `WHERE tag IN ...`)."""
    pairs = []
    for spec in [*PARAMETERS.values(), *HELPERS.values()]:
        taxonomy = spec.get("taxonomy", "us-gaap")
        pairs += [(taxonomy, t) for t in spec["tags"] if (taxonomy, t) not in pairs]
    return pairs


def feature_catalog(names=None):
    """
    One row per feature with its meaning: for reports, reviews and LLM prompts.
    Columns: name, label, statement, period, unit, sectors, missing_means, note.
    """
    names = feature_names() if names is None else names
    rows = []
    for n in names:
        p = PARAMETERS[n]
        rows.append({
            "name": n,
            "label": p["label"],
            "statement": p["statement"],
            "period": p["period"],
            "unit": p["unit"],
            "sectors": p.get("sectors", ALL_SECTORS),
            "missing_means": p.get("missing_means", "unknown"),
            "note": p.get("note", ""),
        })
    return pd.DataFrame(rows)


# ---------------- From raw tags to features ----------------

def _first_available(wide, name, spec):
    """Coalesce the entry's tag columns in priority order: first non-missing wins, row by row.
    A column already named like the entry (e.g. "revenue") has top priority, then its aliases."""
    candidates = [name, *spec.get("aliases", [])]
    for tag in spec["tags"]:
        candidates += [tag, f"{tag}_{spec['unit']}"]
    present = [c for c in candidates if c in wide.columns]
    if not present:
        return pd.Series(float("nan"), index=wide.index, name=name)
    values = wide[present]
    if spec.get("unit") == "category":
        return values.astype(object).bfill(axis=1).iloc[:, 0].rename(name)
    values = values.apply(pd.to_numeric, errors="coerce")
    return values.bfill(axis=1).iloc[:, 0].rename(name)


def parameters_from_tags(wide):
    """
    Turn a wide table into one column per PARAMETERS entry (same index as `wide`).
    Tags are taken in priority order; "derive" formulas fill what is still missing.
    Columns not referenced by the dictionary are dropped.
    """
    entries = {**HELPERS, **PARAMETERS}
    table = pd.concat([_first_available(wide, n, s) for n, s in entries.items()], axis=1)
    for name, p in PARAMETERS.items():
        if "derive" in p:
            table[name] = table[name].fillna(table.eval(p["derive"], engine="python"))
        if p.get("from_sic") and "sic" in wide.columns:
            table[name] = table[name].astype(object).fillna(wide["sic"].map(industry_of))
    # Ratios divided by zero give +-inf: treat them as missing.
    return table[list(PARAMETERS)].replace([float("inf"), float("-inf")], float("nan"))


def build_features(df, sectors=None, exclude=()):
    """
    The feature matrix X: exactly the dictionary's features, in dictionary order.

    sectors=None -> inferred from the "sic" column (all sectors if there is none)
    exclude      -> names to leave out, e.g. the target if it is a parameter
    Missing values are kept, except where missing_means = "zero".
    """
    sectors = sectors_in(df) if sectors is None else sectors
    names = feature_names(sectors, exclude=exclude)
    X = parameters_from_tags(df)[names]
    zero = zero_fill_names(names)
    X[zero] = X[zero].fillna(0)
    return X


def drop_sparse(X, min_coverage=None):
    """Drop features filled in fewer than `min_coverage` of rows (default: SELECTION)."""
    min_coverage = SELECTION["min_coverage"] if min_coverage is None else min_coverage
    if min_coverage is None:
        return X
    return X.dropna(axis=1, thresh=int(min_coverage * len(X)))
