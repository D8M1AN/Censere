def target_next_revenue_growth(df):
    df = df.sort_values(["cik", "period_end"])
    nxt = df.groupby("cik")[["revenue", "period_end"]].shift(-1)
    growth = (nxt["revenue"] - df["revenue"]) / df["revenue"].abs()
    one_year_later = (nxt["period_end"] - df["period_end"]).dt.days.between(330, 400)
    return growth.where(one_year_later)


TARGETS = {"next_revenue_growth": target_next_revenue_growth}
