def target_next_revenue_growth(df):
    """EXAMPLE target: revenue growth to next year (features at t, target at t+1)."""
    df = df.sort_values(["cik", "period_end"])
    next_revenue = df.groupby("cik")["revenue"].shift(-1)
    return (next_revenue - df["revenue"]) / df["revenue"].abs()


TARGETS = {"next_revenue_growth": target_next_revenue_growth}
