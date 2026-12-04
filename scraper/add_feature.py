import json
import time
from pathlib import Path
import subprocess

import numpy as np
import pandas as pd
import requests

# ------------------------------------------------------------------ config
IN_CSV = "/Users/demian/code/D8M1AN/Censere/preproc/data/data_with_sic_0_5999.csv"
OUT_CSV = "/Users/demian/code/D8M1AN/Censere/preproc/data/data_enriched.csv"
CACHE = Path("feature_cache")

SEC_HEADERS = {"User-Agent": "Test Name demian.kostadinovich@gmail.com"}   # <- SEC requires a real contact here
FRED_HEADERS = {"User-Agent": "Mozilla/5.0"}
FILING_LAG_DAYS = 60

FRED_SERIES = {"DGS10": "dgs10", "VIXCLS": "vix", "SP500": "sp500", "FEDFUNDS": "fedfunds"}

XBRL_CONCEPTS = {
    "rd_expense": ("ResearchAndDevelopmentExpense", "duration"),
    "sga_expense": ("SellingGeneralAndAdministrativeExpense", "duration"),
    "interest_expense": ("InterestExpense", "duration"),
    "sbc": ("ShareBasedCompensation", "duration"),
    "goodwill": ("Goodwill", "instant"),
    "intangibles": ("IntangibleAssetsNetExcludingGoodwill", "instant"),
}

CHANGE_COLS = ["annual_revenue", "total_assets", "net_income", "shareholders_equity"]

RATIO_COLS = ["rd_to_rev", "sga_to_rev", "sbc_to_rev",
              "goodwill_to_assets", "intangibles_to_assets", "interest_to_debt"]


def to_dt(s):
    return pd.to_datetime(s, errors="coerce").astype("datetime64[ns]")


# ------------------------------------------------------------------ 1. per-company changes
def add_company_changes(df):
    out = df.sort_values(["cik", "snapshot_date"]).copy()
    g = out.groupby("cik")
    for c in CHANGE_COLS:
        prev = g[c].shift(1)
        out[f"{c}_chg"] = (out[c] - prev) / prev.abs().where(prev.abs() > 0)
    out["n_snapshots"] = g.cumcount()
    return out


# ------------------------------------------------------------------ 2. FRED market regime
import subprocess

def fetch_fred(series_id):
    path = CACHE / f"fred_{series_id}.csv"

    if not path.exists():
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"

        print(f"  Downloading {series_id} using curl...")

        result = subprocess.run(
            [
                "curl",
                "-L",
                "--fail",
                "--silent",
                "--show-error",
                "--retry", "5",
                "--retry-delay", "3",
                "--max-time", "180",
                "-o", str(path),
                url
            ],
            capture_output=True,
            text=True
        )

        if result.returncode != 0:
            if path.exists():
                path.unlink()

            raise RuntimeError(
                f"FRED download failed for {series_id}: {result.stderr}"
            )

    s = pd.read_csv(path)

    if len(s.columns) != 2:
        raise ValueError(f"Unexpected FRED CSV format for {series_id}")

    s.columns = ["date", "value"]
    s["date"] = to_dt(s["date"])
    s["value"] = pd.to_numeric(s["value"], errors="coerce")

    return s.dropna().sort_values("date").reset_index(drop=True)

def add_fred(df):
    out = df.sort_values("snapshot_date").copy()
    for sid, name in FRED_SERIES.items():
        s = fetch_fred(sid).rename(columns={"value": name})
        if sid == "SP500":
            s["sp500_ret_1y"] = s[name].pct_change(252)
        out = pd.merge_asof(out, s, left_on="snapshot_date", right_on="date",
                            direction="backward", tolerance=pd.Timedelta(days=45))
        out = out.drop(columns="date")
    return out


# ------------------------------------------------------------------ 3. SEC XBRL line items
def fetch_frame(tag, kind, year):
    period = f"CY{year}" if kind == "duration" else f"CY{year}Q4I"
    path = CACHE / f"frame_{tag}_{period}.json"
    if not path.exists():
        url = f"https://data.sec.gov/api/xbrl/frames/us-gaap/{tag}/USD/{period}.json"
        r = requests.get(url, headers=SEC_HEADERS, timeout=60)
        time.sleep(0.2)
        if r.status_code == 404:
            path.write_text('{"data": []}')
        else:
            r.raise_for_status()
            path.write_text(r.text)
    data = json.loads(path.read_text())["data"]
    if not data:
        return pd.DataFrame(columns=["cik", "end", "val"])
    return pd.DataFrame(data)[["cik", "end", "val"]]


def fetch_concept(name, tag, kind, years):
    frames = [fetch_frame(tag, kind, y) for y in years]
    frames = [f for f in frames if not f.empty]
    if not frames:
        return pd.DataFrame(columns=["cik", "end", name])
    f = pd.concat(frames, ignore_index=True)
    f["cik"] = f["cik"].astype("int64")
    f["end"] = to_dt(f["end"])
    f = f.rename(columns={"val": name}).drop_duplicates(["cik", "end"])
    return f.sort_values("end").reset_index(drop=True)


def add_xbrl(df, years):
    out = df.sort_values("snapshot_date").copy()
    out["_asof"] = out["snapshot_date"] - pd.Timedelta(days=FILING_LAG_DAYS)
    for name, (tag, kind) in XBRL_CONCEPTS.items():
        f = fetch_concept(name, tag, kind, years)
        if f.empty:
            print(f"  no data found for {tag}")
            out[name] = np.nan
            continue
        out = pd.merge_asof(out, f[["cik", "end", name]], left_on="_asof", right_on="end",
                            by="cik", direction="backward",
                            tolerance=pd.Timedelta(days=550))
        out = out.drop(columns="end")
    return out.drop(columns="_asof")


def add_ratios(df):
    rev = df["annual_revenue"].where(df["annual_revenue"] > 0)
    assets = df["total_assets"].where(df["total_assets"] > 0)
    debt = df["total_debt"].where(df["total_debt"] > 0)
    df["rd_to_rev"] = df["rd_expense"] / rev
    df["sga_to_rev"] = df["sga_expense"] / rev
    df["sbc_to_rev"] = df["sbc"] / rev
    df["goodwill_to_assets"] = df["goodwill"] / assets
    df["intangibles_to_assets"] = df["intangibles"] / assets
    df["interest_to_debt"] = df["interest_expense"] / debt
    return df


# ------------------------------------------------------------------ main
def main():
    CACHE.mkdir(exist_ok=True)

    df = pd.read_csv(IN_CSV)
    new_cols = ([f"{c}_chg" for c in CHANGE_COLS] + ["n_snapshots"] + list(FRED_SERIES.values())
                + ["sp500_ret_1y"] + list(XBRL_CONCEPTS) + RATIO_COLS)
    df = df.drop(columns=[c for c in new_cols if c in df.columns])

    df["snapshot_date"] = to_dt(df["snapshot_date"])
    n0 = len(df)
    df = df.dropna(subset=["cik", "snapshot_date"]).copy()
    if len(df) < n0:
        print(f"dropped {n0 - len(df)} rows with missing cik or snapshot_date")
    df["cik"] = df["cik"].astype("int64")
    df["_row"] = np.arange(len(df))

    years = range(df["snapshot_date"].dt.year.min() - 2, df["snapshot_date"].dt.year.max() + 1)

    print("1/3 per-company changes")
    df = add_company_changes(df)
    print("2/3 FRED market variables")
    df = add_fred(df)
    print(f"3/3 SEC XBRL line items ({len(XBRL_CONCEPTS) * len(years)} downloads on first run)")
    df = add_xbrl(df, years)
    df = add_ratios(df)

    df = df.sort_values("_row").drop(columns="_row").reset_index(drop=True)
    df.to_csv(OUT_CSV, index=False)

    print("\nfill rate of the new columns:")
    print(df[new_cols].notna().mean().round(3).sort_values().to_string())
    print(f"\nsaved {len(df)} rows -> {OUT_CSV}")

    print("\nto use them in the models:")
    print("  add to log_features (dollar columns): "
          f"{['rd_expense', 'sga_expense', 'interest_expense', 'sbc', 'goodwill', 'intangibles']}")
    print("  add to ratios (no log needed):        "
          f"{[f'{c}_chg' for c in CHANGE_COLS] + ['n_snapshots'] + list(FRED_SERIES.values()) + ['sp500_ret_1y'] + RATIO_COLS}")


if __name__ == "__main__":
    main()
