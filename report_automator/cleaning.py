"""Clean and validate sales rows. Every dropped or changed row is recorded as an issue."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterable

import pandas as pd

_CURRENCY_RE = re.compile(r"(₹|\$|€|£|rs\.?|inr|usd|eur|gbp)", re.IGNORECASE)


@dataclass(frozen=True)
class Issue:
    source_file: str
    source_row: int
    severity: str  # "dropped" or "warning"
    message: str


def _is_blank(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return isinstance(value, str) and not value.strip()


def parse_amount(value: Any) -> float | None:
    """Parse money-like values such as '₹1,200.50', '$ 45', '(30.00)' or 12. Returns None if invalid."""
    if _is_blank(value):
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    text = _CURRENCY_RE.sub("", str(value)).replace(",", "").replace(" ", "").strip()
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    try:
        number = float(text)
    except ValueError:
        return None
    if math.isnan(number) or math.isinf(number):
        return None
    return -number if negative else number


def parse_quantity(value: Any) -> int | None:
    number = parse_amount(value)
    if number is None or number <= 0 or number != int(number):
        return None
    return int(number)


def parse_date(value: Any, formats: Iterable[str]) -> date | None:
    """Parse a date from a datetime object or a string in one of the given formats."""
    if _is_blank(value):
        return None
    if isinstance(value, pd.Timestamp):
        return None if pd.isna(value) else value.date()
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    # Excel sometimes stores dates as "2026-11-03 00:00:00"
    if re.fullmatch(r"\d{4}-\d{2}-\d{2} 00:00:00", text):
        text = text[:10]
    for fmt in formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _clean_label(value: Any) -> str | None:
    if _is_blank(value):
        return None
    return " ".join(str(value).split()).title()


def clean_sales(raw: pd.DataFrame, date_formats: Iterable[str]) -> tuple[pd.DataFrame, list[Issue]]:
    """Return (clean rows, issues). Invalid rows are dropped; fixable problems become warnings."""
    formats = list(date_formats)
    issues: list[Issue] = []
    rows: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    for rec in raw.to_dict("records"):
        src, row = str(rec.get("source_file", "?")), int(rec.get("source_row", 0))

        def drop(msg: str) -> None:
            issues.append(Issue(src, row, "dropped", msg))

        def warn(msg: str) -> None:
            issues.append(Issue(src, row, "warning", msg))

        order_id = None if _is_blank(rec.get("order_id")) else str(rec["order_id"]).strip().upper()
        if order_id is None:
            drop("Missing order ID")
            continue
        if order_id in seen_ids:
            drop(f"Duplicate order ID {order_id}")
            continue

        order_date = parse_date(rec.get("order_date"), formats)
        if order_date is None:
            drop(f"Unreadable date {rec.get('order_date')!r}")
            continue

        product = _clean_label(rec.get("product"))
        if product is None:
            drop("Missing product")
            continue

        quantity = parse_quantity(rec.get("quantity"))
        if quantity is None:
            drop(f"Invalid quantity {rec.get('quantity')!r}")
            continue

        unit_price = parse_amount(rec.get("unit_price"))
        given_total = parse_amount(rec.get("total"))
        if unit_price is None and given_total is None:
            drop("No unit price or total")
            continue
        if unit_price is None:
            unit_price = round(given_total / quantity, 2)
            warn("Unit price calculated from total")
        if unit_price < 0:
            drop(f"Negative unit price {unit_price}")
            continue
        total = round(quantity * unit_price, 2)
        if given_total is not None and abs(given_total - total) > max(0.01, 0.01 * total):
            warn(f"Total {given_total} did not match quantity x price; used {total}")

        region = _clean_label(rec.get("region"))
        if region is None:
            region = "Unknown"
            warn("Missing region; set to Unknown")

        seen_ids.add(order_id)
        rows.append(
            {
                "order_id": order_id,
                "order_date": pd.Timestamp(order_date),
                "region": region,
                "product": product,
                "quantity": quantity,
                "unit_price": unit_price,
                "total": total,
                "source_file": src,
            }
        )

    columns = ["order_id", "order_date", "region", "product", "quantity", "unit_price", "total", "source_file"]
    clean = pd.DataFrame(rows, columns=columns)
    if not clean.empty:
        clean = clean.sort_values(["order_date", "order_id"]).reset_index(drop=True)
    return clean, issues
