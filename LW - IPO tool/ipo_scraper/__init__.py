"""SEC EDGAR IPO data scraper.

Typical use::

    from ipo_scraper import ScraperConfig, scrape_ipo_data, export_results

    cfg = ScraperConfig(user_agent="Your Name your.email@domain.com")
    df, sources = scrape_ipo_data(companies_df, config=cfg, return_sources=True)
    export_results(df, sources, "output")
"""
from .config import ScraperConfig
from .http_client import SECClient
from .scraper import OUTPUT_COLUMNS, column_guide, export_results, scrape_company, scrape_ipo_data

__all__ = [
    "ScraperConfig",
    "SECClient",
    "scrape_ipo_data",
    "scrape_company",
    "export_results",
    "column_guide",
    "OUTPUT_COLUMNS",
]
