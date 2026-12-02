#!/usr/bin/env python3
"""
Censere historical market-data scraper.

Downloads daily market prices for one public-company ticker and, when the
provider supplies dated observations, historical shares outstanding.

Market capitalization estimate = daily closing price * dated shares outstanding.

Important:
- Uses yfinance (an unofficial Yahoo Finance interface).
- Historical shares outstanding are not available for every ticker/date.
- Enterprise value is NOT calculated here: it also requires date-matched
  total debt and cash. Join those from Censere's SEC dataset to avoid using
  today's balance-sheet figures for historical dates.
"""

import argparse
import logging
from pathlib import Path

import pandas as pd
import yfinance as yf


def scrape_market_data(ticker_symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
    ticker_symbol = ticker_symbol.upper().strip()
    ticker = yf.Ticker(ticker_symbol)

    # Flip the dates if they're given in the wrong order.
    start_ts, end_ts = pd.Timestamp(start_date), pd.Timestamp(end_date)
    if start_ts > end_ts:
        start_ts, end_ts = end_ts, start_ts
    start_date = start_ts.strftime("%Y-%m-%d")
    end_date = end_ts.strftime("%Y-%m-%d")

    # yfinance treats the end date as exclusive; add one day to include it.
    end_exclusive = (pd.Timestamp(end_date) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

    prices = ticker.history(
        start=start_date,
        end=end_exclusive,
        interval="1d",
        auto_adjust=False,
        actions=True,
    )

    if prices.empty:
        raise RuntimeError(
            f"No price data returned for {ticker_symbol}. "
            "Check the ticker and date range."
        )

    prices.index = pd.to_datetime(prices.index).tz_localize(None)
    prices.index.name = "date"
    prices = prices.reset_index()
    prices["ticker"] = ticker_symbol

        # Retrieve dated shares observations if Yahoo Finance provides them.
    try:
        shares = ticker.get_shares_full(start=start_date, end=end_exclusive)
    except Exception as exc:
        logging.warning("Historical shares lookup failed: %s", exc)
        shares = None

    prices["date"] = pd.to_datetime(prices["date"]).astype("datetime64[us]")

    if shares is not None and not shares.empty:
        shares_df = shares.rename("shares_outstanding").to_frame()
        shares_df.index = pd.to_datetime(shares_df.index).tz_localize(None)
        shares_df.index.name = "shares_date"
        shares_df = shares_df.reset_index()
        shares_df["shares_date"] = shares_df["shares_date"].astype("datetime64[us]")

        prices = prices.sort_values("date")
        shares_df = shares_df.sort_values("shares_date")

        prices = pd.merge_asof(
            prices,
            shares_df,
            left_on="date",
            right_on="shares_date",
            direction="backward",
        )
    else:
        prices["shares_outstanding"] = pd.NA
        prices["shares_date"] = pd.NaT

    # Keep provider/company metadata where available.
    try:
        info = ticker.get_info()
    except Exception:
        info = {}

    prices["company_name"] = info.get("longName") or info.get("shortName")
    prices["exchange"] = info.get("exchange")
    prices["currency"] = info.get("currency")

    # Explicitly leave EV blank: historical debt/cash must be date-matched.
    prices["total_debt"] = pd.NA
    prices["cash_and_equivalents"] = pd.NA
    prices["enterprise_value"] = pd.NA

    return prices


def main():
    parser = argparse.ArgumentParser(
        description="Download historical market data for one Censere company."
    )
    parser.add_argument("--ticker", required=True, help="Ticker symbol, e.g. AAPL")
    parser.add_argument("--start", required=True, help="Start date: YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="End date: YYYY-MM-DD (inclusive)")
    parser.add_argument(
        "--output",
        default=None,
        help="Output CSV path (default: TICKER_market_data_START_END.csv)",
    )
    args = parser.parse_args()

    start = pd.Timestamp(args.start)
    end = pd.Timestamp(args.end)
    if start > end:
        parser.error("--start must be on or before --end")

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    data = scrape_market_data(args.ticker, args.start, args.end)

    output = Path(
        args.output
        or f"{args.ticker.upper()}_market_data_{args.start}_{args.end}.csv"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(output, index=False)

    logging.info("Saved %s daily rows to %s", len(data), output.resolve())
    logging.info(
        "Rows with an estimated market cap: %s",
        data["market_cap_estimate"].notna().sum(),
    )


if __name__ == "__main__":
    main()
