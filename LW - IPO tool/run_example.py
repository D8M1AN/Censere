"""Sample execution with multiple CIKs.

Run:
    export SEC_USER_AGENT="Your Name your.email@domain.com"
    python run_example.py
"""
import pandas as pd

from ipo_scraper import ScraperConfig, export_results, scrape_ipo_data

companies = pd.DataFrame(
    {
        "company": [
            "Facebook (Meta Platforms)",
            "Snowflake",
            "Airbnb",
            "Uber Technologies",
            "Shake Shack",
            "Alibaba Group (F-1, ADS, RMB financials)",
            "Google (2004 IPO, pre-XBRL)",
            "Spotify (direct listing)",
        ],
        "cik": [
            "0001326801",
            "0001640147",
            "0001559720",
            "0001543151",
            "0001620533",
            "0001577552",
            "0001288776",
            "0001639920",
        ],
    }
)

if __name__ == "__main__":
    config = ScraperConfig()  # reads SEC_USER_AGENT from the environment

    # 1) Several companies from a DataFrame
    results, sources = scrape_ipo_data(companies, config=config, return_sources=True)
    paths = export_results(results, sources, output_dir="output", basename="ipo_data_sample")

    # 2) A single CIK on its own
    single = scrape_ipo_data("1326801", config=config, show_progress=False)

    view = ["company_name", "ipo_date", "ipo_offer_price", "ipo_shares_offered", "shares_outstanding_post_ipo",
            "ipo_market_cap", "employee_count", "fiscal_period_end", "financial_currency", "revenue",
            "net_income", "revenue_growth_yoy", "price_to_sales", "data_completeness", "needs_manual_review"]
    with pd.option_context("display.width", 250, "display.max_columns", 30, "display.float_format", "{:,.2f}".format):
        print(results[view].to_string(index=False))
        print("\nSingle CIK:\n", single[view].T.to_string(header=False))
    print("\nFiles written:")
    for name, path in paths.items():
        print(f"  {name}: {path}")
