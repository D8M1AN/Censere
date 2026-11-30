"""Derived (calculated) metrics. Every function returns None when inputs are missing."""
from __future__ import annotations


def safe_div(num: float | None, den: float | None) -> float | None:
    if num is None or den is None or den == 0:
        return None
    return num / den


def growth(current: float | None, prior: float | None, require_positive_base: bool = True) -> float | None:
    """(current - prior) / prior. Not meaningful (None) if the base is <= 0."""
    if current is None or prior is None or prior == 0:
        return None
    if require_positive_base and prior < 0:
        return None
    return (current - prior) / abs(prior)


def market_cap(shares_outstanding: int | None, price: float | None, ads_ratio: float | None = None,
               price_unit: str | None = "share") -> float | None:
    """Shares outstanding x offer price. For ADS pricing, converts shares to ADS equivalents."""
    if shares_outstanding is None or price is None:
        return None
    if price_unit == "ADS":
        if not ads_ratio:
            return None
        return shares_outstanding / ads_ratio * price
    return shares_outstanding * price


def enterprise_value(mcap: float | None, debt: float | None, cash: float | None) -> float | None:
    if mcap is None or debt is None or cash is None:
        return None
    return mcap + debt - cash
