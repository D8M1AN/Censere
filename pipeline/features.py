from preproc.parameters.parameters import PARAMETERS

ALL_SECTORS = ["industrial", "bank", "insurance"]

# Ratios are scale-free: a small and a huge company become comparable.
# name -> (numerator, denominator), both PARAMETERS names
RATIOS = {
    "net_margin":       ("net_income", "revenue"),
    "operating_margin": ("operating_income", "revenue"),
    "roa":              ("net_income", "total_assets"),
    "leverage":         ("total_liabilities", "total_assets"),
    "cash_to_assets":   ("cash", "total_assets"),
    "cfo_to_assets":    ("cfo", "total_assets"),
    "rnd_intensity":    ("rnd", "revenue"),
}


def select_parameters(sectors=ALL_SECTORS, status=("keep",), statements=None, exclude=()):
    """Names from PARAMETERS that are valid for EVERY sector we model."""
    chosen = []
    for name, p in PARAMETERS.items():
        applies_to = p.get("sectors", ALL_SECTORS)
        if p["status"] not in status:
            continue
        if not set(sectors) <= set(applies_to):   # would be "not applicable" for some rows
            continue
        if statements and p["statement"] not in statements:
            continue
        if name in exclude:
            continue
        chosen.append(name)
    return chosen


def select_ratios(parameters, wanted=None):
    """Ratios whose two inputs are among the chosen parameters."""
    wanted = wanted or list(RATIOS)
    return [r for r in wanted if set(RATIOS[r]) <= set(parameters)]


def zero_fill_columns(parameters):
    """Parameters where an empty value means 0 (missing_means = 'zero')."""
    return [p for p in parameters if PARAMETERS[p].get("missing_means") == "zero"]
