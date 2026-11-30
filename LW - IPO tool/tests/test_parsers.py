"""Offline unit tests for the text parsers (no network access needed).

Run:  python -m pytest -q
"""
from datetime import date

from ipo_scraper import employees, ipo, metrics
from ipo_scraper.edgar import Filing, normalize_cik
from ipo_scraper.textutil import Document, html_to_text, next_trading_day, parse_full_date

COVER = (
    "Filed pursuant to Rule 424(b)(4) Registration No. 333-179287 421,233,615 Shares "
    "Class A Common Stock Facebook, Inc. is offering 180,000,000 shares of its Class A common stock "
    "and the selling stockholders are offering 241,233,615 shares of Class A common stock. "
    "This is our initial public offering. Per Share Total Initial public offering price $ 38.00 $ 16,006,622,370 "
    "The underwriters have the option to purchase up to an additional 63,185,042 shares "
    "MORGAN STANLEY J.P. MORGAN May 17, 2012 Table of Contents "
    "THE OFFERING Class A common stock offered By us 180,000,000 shares "
    "Class A common stock to be outstanding after our initial public offering 633,492,418 shares "
    "Class B common stock to be outstanding after our initial public offering 1,504,592,619 shares "
    "Total Class A and Class B common stock to be outstanding after our initial public offering 2,138,085,037 shares "
    "The number of shares of Class A and Class B common stock to be outstanding after our initial public offering is based on 1,000,000 shares"
)


def test_offer_price():
    price, unit, _ = ipo.extract_offer_price(COVER)
    assert price == 38.0 and unit == "share"


def test_shares_offered():
    so = ipo.extract_shares_offered(COVER)
    assert so["company"] == 180_000_000
    assert so["selling"] == 241_233_615
    assert so["total"] == 421_233_615
    assert so["overallotment"] == 63_185_042


def test_shares_outstanding_total_preferred():
    n, _ = ipo.extract_shares_outstanding_after(COVER)
    assert n == 2_138_085_037


def test_shares_outstanding_sum_of_classes():
    text = ("Class A common stock to be outstanding after this offering 10,000,000 shares "
            "Class B common stock to be outstanding after this offering 5,000,000 shares Use of proceeds")
    n, notes = ipo.extract_shares_outstanding_after(text)
    assert n == 15_000_000 and notes


def test_greenshoe_selling_not_counted():
    text = ("Uber Technologies, Inc. is offering 180,000,000 shares of its common stock. The selling stockholders "
            "identified in this prospectus are offering 27,000,000 shares of common stock if and to the extent "
            "that the underwriters exercise their option to purchase additional shares.")
    so = ipo.extract_shares_offered(text)
    assert so["total"] == 180_000_000 and so["selling"] is None


def test_prospectus_date():
    assert ipo.extract_prospectus_date(COVER) == date(2012, 5, 17)


def test_ipo_date_next_trading_day():
    f = Filing("0000000001", "0000000001-12-000001", "424B4", date(2012, 5, 18), None, "333-1", "x.htm")
    ipo_dt, pricing, method, _ = ipo.determine_ipo_date(f, None, date(2012, 5, 17))
    assert ipo_dt == date(2012, 5, 18) and pricing == date(2012, 5, 17)
    assert "consistent" in method


def test_trading_calendar():
    assert next_trading_day(date(2020, 12, 24)) == date(2020, 12, 28)  # Christmas + weekend
    assert next_trading_day(date(2019, 4, 18)) == date(2019, 4, 22)  # Good Friday


def test_employee_patterns():
    e = employees.extract_employee_count(
        "As of July 31, 2020, we had 384 employees in our research and development organization. "
        "As of July 31, 2020, we had 2,037 employees operating across 19 countries.")
    assert e.count == 2037 and e.as_of == date(2020, 7, 31)
    e = employees.extract_employee_count(
        "As of March 31, 2012, 2013 and 2014, we had a total of 21,930, 20,674 and 22,072 full-time employees, respectively.")
    assert e.count == 22072 and e.as_of == date(2014, 3, 31)
    e = employees.extract_employee_count("We had 22,263 employees as of December 31, 2018 consisting of")
    assert e.count == 22263
    e = employees.extract_employee_count("As of June 30, 2019, we had 100 employees.", not_after=date(2019, 1, 1))
    assert e is None or e.as_of is None


def test_metrics():
    assert metrics.growth(150, 100) == 0.5
    assert metrics.growth(10, -5) is None  # not meaningful
    assert metrics.safe_div(1, 0) is None
    assert metrics.market_cap(100, 10.0, ads_ratio=2, price_unit="ADS") == 500
    assert metrics.market_cap(100, 10.0, price_unit="ADS") is None


def test_helpers():
    assert normalize_cik("1326801") == "0001326801"
    assert parse_full_date("Sept. 5, 2014") == date(2014, 9, 5)
    text = html_to_text("<html><table><tr><td>Price</td><td>$</td><td>38.00</td></tr></table></html>")
    assert "Price | $ | 38.00" in text
    doc = Document.from_raw("u", "<p>Prospectus Summary</p><p>Overview</p><p>" + "We make things. " * 20 + "</p>")
    assert ipo.extract_business_description(doc).startswith("We make things.")
