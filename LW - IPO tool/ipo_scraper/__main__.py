"""Command line interface.

Examples
--------
python -m ipo_scraper --cik 1326801
python -m ipo_scraper --cik 1326801 --cik 1640147 --out output
python -m ipo_scraper --input companies.csv --out output   # CSV with 'cik' (+ optional 'company', 'ipo_date')
"""
from __future__ import annotations

import argparse
import logging
import sys

import pandas as pd

from .config import ScraperConfig
from .scraper import export_results, scrape_ipo_data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="ipo_scraper", description="SEC EDGAR IPO data scraper")
    ap.add_argument("--cik", action="append", default=[], help="CIK to scrape (repeatable)")
    ap.add_argument("--input", help="CSV/XLSX file with a 'cik' column (optional 'company', 'ipo_date')")
    ap.add_argument("--out", default="output", help="Output folder (default: output)")
    ap.add_argument("--basename", default="ipo_data", help="Output file name stem")
    ap.add_argument("--user-agent", help="SEC User-Agent, e.g. 'Name email@domain.com' (or env SEC_USER_AGENT)")
    ap.add_argument("--cache-dir", default=".sec_cache")
    ap.add_argument("--no-post-ipo-employee-fallback", action="store_true")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING,
                        format="%(levelname)s %(name)s: %(message)s")
    if args.input:
        companies = pd.read_excel(args.input, dtype=str) if args.input.endswith((".xlsx", ".xls")) \
            else pd.read_csv(args.input, dtype=str)
    elif args.cik:
        companies = pd.DataFrame({"cik": args.cik})
    else:
        ap.error("provide --cik or --input")

    cfg = ScraperConfig(user_agent=args.user_agent, cache_dir=args.cache_dir,
                        allow_post_ipo_employee_fallback=not args.no_post_ipo_employee_fallback)
    df, sources = scrape_ipo_data(companies, config=cfg, return_sources=True)
    paths = export_results(df, sources, args.out, args.basename)
    cols = ["company_name", "ipo_date", "ipo_offer_price", "ipo_market_cap", "revenue", "employee_count",
            "data_completeness", "needs_manual_review"]
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(df[cols].to_string(index=False))
    for k, p in paths.items():
        print(f"{k}: {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
