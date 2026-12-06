import pandas as pd
import pytest

from report_automator.summary import summarise


def _clean():
    return pd.DataFrame(
        {
            "order_id": ["A", "B", "C", "D"],
            # Mon 5 Oct and Sun 11 Oct are the same week; 12 Oct starts the next
            "order_date": pd.to_datetime(["2026-10-05", "2026-10-11", "2026-10-12", "2026-10-14"]),
            "region": ["North", "South", "North", "East"],
            "product": ["Mouse", "Mouse", "Keyboard", "Hub"],
            "quantity": [1, 2, 1, 1],
            "unit_price": [100.0, 100.0, 300.0, 50.0],
            "total": [100.0, 200.0, 300.0, 50.0],
            "source_file": ["t"] * 4,
        }
    )


def test_weekly_totals_group_by_monday():
    s = summarise(_clean())
    assert list(s.by_week["week_start"].dt.strftime("%Y-%m-%d")) == ["2026-10-05", "2026-10-12"]
    assert list(s.by_week["revenue"]) == [300.0, 350.0]
    assert list(s.by_week["orders"]) == [2, 2]


def test_region_and_product_summaries():
    s = summarise(_clean(), top_n=2)
    assert s.by_region.iloc[0]["region"] == "North"
    assert s.by_region.iloc[0]["revenue"] == 400.0
    assert s.by_region["share_pct"].sum() == pytest.approx(100.0, abs=0.2)
    assert list(s.top_products["product"]) == ["Keyboard", "Mouse"]
    assert s.by_product.set_index("product").loc["Mouse", "avg_price"] == 100.0


def test_kpis():
    s = summarise(_clean())
    assert s.kpis["Total revenue"] == 650.0
    assert s.kpis["Orders"] == 4
    assert s.kpis["Units sold"] == 5
    assert s.kpis["Average order value"] == 162.5
    assert s.kpis["Latest week revenue"] == 350.0
    assert s.kpis["Change vs previous week (%)"] == pytest.approx(16.7)


def test_empty_data_raises():
    with pytest.raises(ValueError):
        summarise(_clean().iloc[0:0])
