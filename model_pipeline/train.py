"""
Train the valuation model and save it, ready for the app.

    uv run python -m preproc.fetch_sic --data path/to/data.csv   # once: SIC code per company
    uv run python -m pipeline.train --data path/to/data.csv

Input:  the market-data CSV (one row per company and year, with a "market_cap" column)
        and, if present, preproc/data/sic.csv (--sic) for the "industry" feature.
Output: models/model.pkl, a dict saved with joblib:
    pipeline  - preprocessing + model; pipeline.predict(X) returns log10(market cap in $)
    features  - the columns X must have, in order (amounts in $, not $M)
    target    - "log10_market_cap_usd"
    metrics   - test scores of every candidate model (companies never seen in training)
    model     - name of the saved model in MODELS (--model, default hist_gb)

Features come from preproc/parameters/parameters.py, as everywhere else.
Columns that contain the answer (share_price, enterprise_value, pe_ratio, market_cap)
are not dictionary parameters, so they never reach the model.
"""
import argparse
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.model_selection import GroupShuffleSplit

from preproc.parameters.features import build_features, drop_sparse

from .evaluate import compare_models
from .models import MODELS
from .pipeline import build_pipeline

TARGET = "market_cap"
RANDOM_STATE = 42

# Every company is treated as "industrial" when choosing the features: this keeps capex
# (an industrial-only parameter, missing for most banks and insurers). The industry
# itself, banks included, reaches the model through the "industry" feature.
SECTORS = ["industrial"]


def load_xy(path, sic_path=None):
    """X (dictionary features), y (log10 market cap) and the company id of each row."""
    df = pd.read_csv(path, low_memory=False)
    df = df[df[TARGET] > 0].reset_index(drop=True)   # also drops missing targets
    if sic_path and Path(sic_path).exists() and "sic" not in df.columns:
        sic = pd.read_csv(sic_path, usecols=["cik", "sic"])
        df = df.merge(sic, on="cik", how="left")
    elif "sic" not in df.columns:
        print(f"No SIC codes ({sic_path} not found): the model is trained without the industry.")

    X = drop_sparse(build_features(df, sectors=SECTORS, exclude=[TARGET]))
    X = X.loc[:, X.nunique() > 1]                     # e.g. rnd: all zeros in this CSV
    y = np.log10(df[TARGET]).rename("log10_market_cap_usd")
    return X, y, df["cik"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="market-data CSV")
    ap.add_argument("--sic", default="preproc/data/sic.csv", help="cik -> SIC table (preproc/fetch_sic.py)")
    ap.add_argument("--out", default="models/model.pkl")
    ap.add_argument("--test-size", type=float, default=0.2)
    # hist_gb by default: about as accurate as random_forest, but a few MB instead of ~140.
    ap.add_argument("--model", default="hist_gb", choices=list(MODELS), help="model to save")
    args = ap.parse_args()

    X, y, groups = load_xy(args.data, args.sic)
    print(f"{len(X)} rows, {groups.nunique()} companies, {X.shape[1]} features:\n  {list(X.columns)}\n")

    # Split by company: a company is never both in train and test.
    split = GroupShuffleSplit(n_splits=1, test_size=args.test_size, random_state=RANDOM_STATE)
    train, test = next(split.split(X, y, groups))
    table = compare_models(X.iloc[train], X.iloc[test], y.iloc[train], y.iloc[test])
    # MAE on log10: 0.30 means the estimate is typically off by a factor 10**0.30 = x2
    table["typical_error_factor"] = 10 ** table["mae"]
    print(table.to_string(index=False), "\n")

    # Chosen model, retrained on every company before saving.
    best = args.model
    pipe = build_pipeline(clone(MODELS[best])).fit(X, y)

    bundle = {
        "pipeline": pipe,
        "features": list(X.columns),
        "target": y.name,
        "metrics": table.to_dict("records"),
        "model": best,
        "rows": len(X),
        "sklearn_version": sklearn.__version__,
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, args.out)
    print(f"Saved {best} to {args.out}")


if __name__ == "__main__":
    main()
