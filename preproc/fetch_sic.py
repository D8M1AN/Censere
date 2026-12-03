"""
Download the SIC industry code of every company in a CSV, from the SEC.

    uv run python -m preproc.fetch_sic --data path/to/data.csv

Output: preproc/data/sic.csv with columns cik, sic, sic_description.
Re-running only downloads the companies that are still missing.

The SEC asks every script to identify itself with a User-Agent ("name contact").
Set SEC_USER_AGENT to your own; the default is a generic one.
SEC limit: 10 requests per second. We stay below it.
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

URL = "https://data.sec.gov/submissions/CIK{:010d}.json"
USER_AGENT = os.environ.get("SEC_USER_AGENT", "censere-research-script admin@example.com")
WORKERS, PAUSE = 4, 0.5          # 4 threads x 2 requests/s = 8 requests/s


def fetch(cik):
    time.sleep(PAUSE)
    req = urllib.request.Request(URL.format(int(cik)), headers={"User-Agent": USER_AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
            return {"cik": int(cik), "sic": pd.to_numeric(d.get("sic"), errors="coerce"),
                    "sic_description": d.get("sicDescription")}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                break
            time.sleep(2 * (attempt + 1))      # 429 or server error: wait and retry
        except (urllib.error.URLError, TimeoutError):
            time.sleep(2 * (attempt + 1))
    return {"cik": int(cik), "sic": None, "sic_description": None}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True, help="CSV with a cik column")
    ap.add_argument("--out", default="preproc/data/sic.csv")
    args = ap.parse_args()

    ciks = set(pd.read_csv(args.data, usecols=["cik"])["cik"].dropna().astype(int))
    out = Path(args.out)
    done = pd.read_csv(out) if out.exists() else pd.DataFrame(columns=["cik", "sic", "sic_description"])
    todo = sorted(ciks - set(done.dropna(subset=["sic"])["cik"].astype(int)))
    print(f"{len(ciks)} companies, {len(todo)} to download")

    rows = []
    with ThreadPoolExecutor(WORKERS) as pool:
        for i, row in enumerate(pool.map(fetch, todo), 1):
            rows.append(row)
            if i % 500 == 0:
                print(f"  {i}/{len(todo)}", flush=True)

    result = pd.concat([done[~done["cik"].isin(todo)], pd.DataFrame(rows)]).sort_values("cik")
    out.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(out, index=False)
    print(f"Saved {out}: {result['sic'].notna().sum()} of {len(result)} companies have a SIC")


if __name__ == "__main__":
    main()
