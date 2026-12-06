"""Generate realistic but 100% synthetic, deliberately messy sales exports.

No real customer data is used. Output: 2 CSV files + 1 Excel file with
inconsistent column names, mixed date formats, currency strings, duplicates,
blank rows and a few invalid rows, so the cleaner has real work to do.

Usage:  python scripts/generate_sample_data.py [output_dir] [--seed 42]
"""

from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook

REGIONS = ["North", "South", "East", "West", "Central"]
PRODUCTS = {
    "Wireless Mouse": 799.0,
    "Mechanical Keyboard": 3499.0,
    "USB-C Hub": 1899.0,
    "27in Monitor": 15999.0,
    "Laptop Stand": 1299.0,
    "Webcam HD": 2499.0,
    "Noise Cancelling Headphones": 7999.0,
}


def _orders(rng: random.Random, start: date, weeks: int, prefix: str, count: int) -> list[dict]:
    rows = []
    for n in range(count):
        d = start + timedelta(days=rng.randrange(weeks * 7))
        product = rng.choice(list(PRODUCTS))
        qty = rng.choices([1, 2, 3, 4, 5, 10], weights=[40, 25, 15, 10, 7, 3])[0]
        rows.append(
            {
                "order_id": f"{prefix}-{1000 + n}",
                "date": d,
                "region": rng.choice(REGIONS),
                "product": product,
                "qty": qty,
                "price": PRODUCTS[product],
            }
        )
    return rows


def _messy_label(rng: random.Random, text: str) -> str:
    return rng.choice([text, text.lower(), text.upper(), f"  {text} "])


def generate(out_dir: Path, seed: int = 42) -> list[Path]:
    rng = random.Random(seed)
    out_dir.mkdir(parents=True, exist_ok=True)
    start = date(2026, 10, 5)  # a Monday; 6 weeks of data
    paths: list[Path] = []

    # File 1: online store CSV, ISO dates, plain numbers, "total" column
    online = _orders(rng, start, 6, "WEB", 140)
    p = out_dir / "online_store_export.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Order ID", "Order Date", "Region", "Product", "Qty", "Unit Price", "Total"])
        for r in online:
            w.writerow([r["order_id"], r["date"].isoformat(), r["region"], r["product"], r["qty"],
                        f"{r['price']:.2f}", f"{r['qty'] * r['price']:.2f}"])
        # problems: a duplicate, a blank line, a bad quantity, an unreadable date
        dup = online[3]
        w.writerow([dup["order_id"], dup["date"].isoformat(), dup["region"], dup["product"], dup["qty"],
                    f"{dup['price']:.2f}", f"{dup['qty'] * dup['price']:.2f}"])
        w.writerow([])
        w.writerow(["WEB-9001", "2026-10-20", "North", "Webcam HD", "-2", "2499.00", "-4998.00"])
        w.writerow(["WEB-9002", "sometime last week", "South", "USB-C Hub", "1", "1899.00", "1899.00"])
    paths.append(p)

    # File 2: retail POS CSV, dd/mm/yyyy dates, rupee strings, different headers, no total
    retail = _orders(rng, start, 6, "POS", 120)
    p = out_dir / "retail_pos_export.csv"
    with p.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["order no", "sale date", "area", "item", "units", "price"])
        for r in retail:
            w.writerow([r["order_id"], r["date"].strftime("%d/%m/%Y"), _messy_label(rng, r["region"]),
                        _messy_label(rng, r["product"]), r["qty"], f"₹{r['price']:,.2f}"])
        # problems: missing region, missing product, missing price
        w.writerow(["POS-9001", "12/10/2026", "", "Laptop Stand", "1", "₹1,299.00"])
        w.writerow(["POS-9002", "13/10/2026", "East", "", "2", "₹799.00"])
        w.writerow(["POS-9003", "14/10/2026", "West", "Wireless Mouse", "1", ""])
    paths.append(p)

    # File 3: wholesale Excel, real Excel dates and text dates like "Oct 21, 2026", amount only
    wholesale = _orders(rng, start, 6, "WHS", 60)
    p = out_dir / "wholesale_orders.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.title = "Orders"
    ws.append(["OrderID", "Date", "Territory", "Product Name", "Quantity", "Amount"])
    for i, r in enumerate(wholesale):
        qty = r["qty"] * 5  # wholesale volumes
        d = r["date"] if i % 2 == 0 else r["date"].strftime("%b %d, %Y")
        ws.append([r["order_id"], d, r["region"], r["product"], qty, round(qty * r["price"], 2)])
    ws.append(["WHS-9001", "Oct 30, 2026", "Central", "27in Monitor", 0, 0])  # invalid quantity
    wb.save(p)
    paths.append(p)
    return paths


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("output_dir", nargs="?", default="sample_data", type=Path)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()
    for path in generate(args.output_dir, args.seed):
        print("wrote", path)


if __name__ == "__main__":
    main()
