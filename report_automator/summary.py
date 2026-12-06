"""Build the summaries shown in the report."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass
class Summary:
    kpis: dict[str, float | int | str]
    by_week: pd.DataFrame
    by_region: pd.DataFrame
    by_product: pd.DataFrame
    top_products: pd.DataFrame


def _pct_change(current: float, previous: float) -> float | None:
    if previous == 0:
        return None
    return round((current - previous) / previous * 100, 1)


def summarise(clean: pd.DataFrame, top_n: int = 5) -> Summary:
    if clean.empty:
        raise ValueError("No valid sales rows to summarise")

    df = clean.copy()
    df["week_start"] = (df["order_date"] - pd.to_timedelta(df["order_date"].dt.weekday, unit="D")).dt.normalize()

    by_week = (
        df.groupby("week_start", as_index=False)
        .agg(orders=("order_id", "count"), units=("quantity", "sum"), revenue=("total", "sum"))
        .sort_values("week_start")
        .reset_index(drop=True)
    )
    by_week["revenue"] = by_week["revenue"].round(2)

    by_region = (
        df.groupby("region", as_index=False)
        .agg(orders=("order_id", "count"), units=("quantity", "sum"), revenue=("total", "sum"))
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    total_revenue = float(df["total"].sum())
    by_region["revenue"] = by_region["revenue"].round(2)
    by_region["share_pct"] = (by_region["revenue"] / total_revenue * 100).round(1)

    by_product = (
        df.groupby("product", as_index=False)
        .agg(orders=("order_id", "count"), units=("quantity", "sum"), revenue=("total", "sum"))
        .sort_values("revenue", ascending=False)
        .reset_index(drop=True)
    )
    by_product["revenue"] = by_product["revenue"].round(2)
    by_product["avg_price"] = (by_product["revenue"] / by_product["units"]).round(2)

    latest = by_week.iloc[-1]
    previous = by_week.iloc[-2] if len(by_week) > 1 else None
    kpis: dict[str, float | int | str] = {
        "Period": f"{df['order_date'].min():%d %b %Y} to {df['order_date'].max():%d %b %Y}",
        "Total revenue": round(total_revenue, 2),
        "Orders": int(len(df)),
        "Units sold": int(df["quantity"].sum()),
        "Average order value": round(total_revenue / len(df), 2),
        "Latest week": f"{latest['week_start']:%d %b %Y}",
        "Latest week revenue": float(latest["revenue"]),
    }
    if previous is not None:
        change = _pct_change(float(latest["revenue"]), float(previous["revenue"]))
        kpis["Change vs previous week (%)"] = change if change is not None else "n/a"

    return Summary(
        kpis=kpis,
        by_week=by_week,
        by_region=by_region,
        by_product=by_product,
        top_products=by_product.head(top_n).reset_index(drop=True),
    )
