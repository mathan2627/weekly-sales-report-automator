from datetime import date, datetime

import pandas as pd
import pytest

from report_automator.cleaning import clean_sales, parse_amount, parse_date, parse_quantity
from report_automator.config import DEFAULT_DATE_FORMATS


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("₹1,299.00", 1299.0),
        ("$ 45", 45.0),
        ("Rs. 2,500", 2500.0),
        ("(30.50)", -30.5),
        (12, 12.0),
        (7.25, 7.25),
        ("", None),
        (None, None),
        ("abc", None),
        (float("nan"), None),
    ],
)
def test_parse_amount(raw, expected):
    assert parse_amount(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [("3", 3), (2.0, 2), ("0", None), ("-1", None), ("1.5", None), ("", None)],
)
def test_parse_quantity(raw, expected):
    assert parse_quantity(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("2026-10-05", date(2026, 10, 5)),
        ("05/10/2026", date(2026, 10, 5)),
        ("Oct 05, 2026", date(2026, 10, 5)),
        ("5 Oct 2026", date(2026, 10, 5)),
        ("2026-10-05 00:00:00", date(2026, 10, 5)),
        (datetime(2026, 10, 5, 14, 30), date(2026, 10, 5)),
        (pd.Timestamp("2026-10-05"), date(2026, 10, 5)),
        ("sometime last week", None),
        ("", None),
    ],
)
def test_parse_date(raw, expected):
    assert parse_date(raw, DEFAULT_DATE_FORMATS) == expected


def _raw(rows):
    df = pd.DataFrame(rows)
    df["source_file"] = "test.csv"
    df["source_row"] = range(2, len(df) + 2)
    for col in ["order_id", "order_date", "region", "product", "quantity", "unit_price", "total"]:
        if col not in df.columns:
            df[col] = None
    return df


def test_clean_sales_keeps_valid_rows_and_normalises_labels():
    raw = _raw([
        {"order_id": "a-1", "order_date": "2026-10-05", "region": "  north ", "product": "WIRELESS MOUSE",
         "quantity": "2", "unit_price": "₹799.00"},
    ])
    clean, issues = clean_sales(raw, DEFAULT_DATE_FORMATS)
    assert issues == []
    row = clean.iloc[0]
    assert row["order_id"] == "A-1"
    assert row["region"] == "North"
    assert row["product"] == "Wireless Mouse"
    assert row["total"] == 1598.0


def test_clean_sales_drops_invalid_rows_with_reasons():
    raw = _raw([
        {"order_id": "A-1", "order_date": "2026-10-05", "region": "N", "product": "P", "quantity": 1, "unit_price": 10},
        {"order_id": "A-1", "order_date": "2026-10-05", "region": "N", "product": "P", "quantity": 1, "unit_price": 10},
        {"order_id": None, "order_date": "2026-10-05", "region": "N", "product": "P", "quantity": 1, "unit_price": 10},
        {"order_id": "A-2", "order_date": "nope", "region": "N", "product": "P", "quantity": 1, "unit_price": 10},
        {"order_id": "A-3", "order_date": "2026-10-05", "region": "N", "product": "", "quantity": 1, "unit_price": 10},
        {"order_id": "A-4", "order_date": "2026-10-05", "region": "N", "product": "P", "quantity": 0, "unit_price": 10},
        {"order_id": "A-5", "order_date": "2026-10-05", "region": "N", "product": "P", "quantity": 1},
    ])
    clean, issues = clean_sales(raw, DEFAULT_DATE_FORMATS)
    assert list(clean["order_id"]) == ["A-1"]
    dropped = [i.message for i in issues if i.severity == "dropped"]
    assert len(dropped) == 6
    assert any("Duplicate" in m for m in dropped)
    assert any("Missing order ID" in m for m in dropped)
    assert any("Unreadable date" in m for m in dropped)
    assert any("Missing product" in m for m in dropped)
    assert any("Invalid quantity" in m for m in dropped)
    assert any("No unit price or total" in m for m in dropped)
    # issues point back to the original spreadsheet row
    assert {i.source_row for i in issues} == {3, 4, 5, 6, 7, 8}


def test_clean_sales_warnings_for_fixable_problems():
    raw = _raw([
        {"order_id": "B-1", "order_date": "2026-10-05", "region": "", "product": "P", "quantity": 4, "total": "100"},
        {"order_id": "B-2", "order_date": "2026-10-05", "region": "S", "product": "P", "quantity": 2,
         "unit_price": 10, "total": 25},
    ])
    clean, issues = clean_sales(raw, DEFAULT_DATE_FORMATS)
    assert len(clean) == 2
    assert clean.loc[clean["order_id"] == "B-1", "unit_price"].item() == 25.0
    assert clean.loc[clean["order_id"] == "B-1", "region"].item() == "Unknown"
    assert clean.loc[clean["order_id"] == "B-2", "total"].item() == 20.0
    assert all(i.severity == "warning" for i in issues)
    assert len(issues) == 3
