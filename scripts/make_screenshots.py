"""Render README/portfolio screenshots from the REAL generated files.

Reads the messy input CSV and the generated Excel workbook (values are taken
from the workbook itself, not recomputed), builds simple HTML views and
screenshots them with headless Chrome.

Usage: python scripts/make_screenshots.py [--chrome PATH]
"""

from __future__ import annotations

import argparse
import csv
import html
import subprocess
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "screenshots"
DEFAULT_CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

CSS = """
*{box-sizing:border-box} body{margin:0;font-family:'Segoe UI',Arial,sans-serif;background:#F1F5F9;color:#0F172A}
.wrap{padding:36px 44px} h1{margin:0 0 4px;font-size:30px} .sub{color:#475569;margin-bottom:22px;font-size:16px}
.tag{display:inline-block;background:#FEE2E2;color:#991B1B;border-radius:6px;padding:2px 8px;font-size:13px;font-weight:600}
.ok{background:#DCFCE7;color:#166534}
table{border-collapse:collapse;background:#fff;font-size:14px;box-shadow:0 1px 3px #0002}
th{background:#1F3A5F;color:#fff;text-align:left;padding:8px 12px;font-weight:600}
td{padding:7px 12px;border-bottom:1px solid #E2E8F0;white-space:nowrap}
td.bad{background:#FEF2F2;color:#B91C1C;font-weight:600}
.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:22px}
.kpi{background:#fff;border-radius:10px;padding:14px 16px;box-shadow:0 1px 3px #0002}
.kpi b{display:block;font-size:24px;margin-top:4px} .kpi span{color:#475569;font-size:13px}
.row{display:flex;gap:22px;align-items:flex-start} .row img{width:560px;border-radius:10px;background:#fff;box-shadow:0 1px 3px #0002}
.note{color:#64748B;font-size:13px;margin-top:14px}
"""


def page(body: str) -> str:
    return f"<!doctype html><meta charset='utf-8'><style>{CSS}</style><div class='wrap'>{body}</div>"


def shoot(chrome: str, html_text: str, name: str, size: str) -> Path:
    OUT.mkdir(parents=True, exist_ok=True)
    src = OUT / f"_{name}.html"
    src.write_text(html_text, encoding="utf-8")
    png = OUT / f"{name}.png"
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--window-size={size}",
                    f"--screenshot={png}", src.as_uri()], check=True, capture_output=True, timeout=90)
    src.unlink()
    return png


def messy_input() -> str:
    path = ROOT / "sample_data" / "retail_pos_export.csv"
    with path.open(encoding="utf-8") as f:
        rows = list(csv.reader(f))
    shown = rows[:9] + rows[-3:]
    head = "".join(f"<th>{html.escape(h)}</th>" for h in shown[0])
    body = ""
    for r in shown[1:]:
        cells = ""
        for col, v in enumerate(r):
            bad = (not v.strip()) or v != v.strip() or v.startswith("₹") or (col > 0 and v.isupper() and len(v) > 3)
            cells += f"<td class='{'bad' if bad else ''}'>{html.escape(v) if v.strip() else '(empty)'}</td>"
        body += f"<tr>{cells}</tr>"
    return page(
        "<h1>Before: a messy POS export</h1>"
        "<div class='sub'>Inconsistent headers, mixed case, extra spaces, currency text and missing values "
        "<span class='tag'>highlighted</span>. Synthetic data.</div>"
        f"<table><tr>{head}</tr>{body}</table>"
    )


def report_summary(xlsx: Path) -> str:
    wb = load_workbook(xlsx, data_only=True)
    ws = wb["Summary"]
    kpis = {}
    for r in ws.iter_rows(min_row=4, max_row=14, max_col=2, values_only=True):
        if r[0] and r[1] is not None:
            kpis[r[0]] = r[1]

    def money(v):
        return f"₹{v:,.0f}" if isinstance(v, (int, float)) else str(v)

    cards = [("Total revenue", money(kpis.get("Total revenue"))), ("Orders", kpis.get("Orders")),
             ("Average order value", money(kpis.get("Average order value"))),
             ("Change vs previous week", f"{kpis.get('Change vs previous week (%)')}%")]
    kpi_html = "".join(f"<div class='kpi'><span>{k}</span><b>{v}</b></div>" for k, v in cards)

    reg = wb["By Region"]
    rows = list(reg.iter_rows(values_only=True))
    head = "".join(f"<th>{html.escape(str(h))}</th>" for h in rows[0])
    body = ""
    for r in rows[1:]:
        body += "<tr>" + "".join(
            f"<td>{money(v) if i == 3 else (f'{v}%' if i == 4 else v)}</td>" for i, v in enumerate(r)) + "</tr>"
    charts = ROOT / "output" / "charts"
    return page(
        f"<h1>After: Weekly Sales Report</h1><div class='sub'>{kpis.get('Period')} · values read from "
        f"<b>{xlsx.name}</b> (Summary and By Region sheets)</div>"
        f"<div class='grid'>{kpi_html}</div>"
        f"<div class='row'><table><tr>{head}</tr>{body}</table>"
        f"<img src='{(charts / 'weekly_revenue.png').as_uri()}'></div>"
        "<div class='note'>Charts are also embedded in the workbook as native Excel charts.</div>"
    )


def data_issues(xlsx: Path) -> str:
    wb = load_workbook(xlsx, data_only=True)
    rows = list(wb["Data Issues"].iter_rows(values_only=True))
    dropped = [r for r in rows[1:] if r[2] == "dropped"]
    warnings = [r for r in rows[1:] if r[2] == "warning"]
    region_warnings = [w for w in warnings if "region" in str(w[3]).lower()]
    other_warnings = [w for w in warnings if w not in region_warnings]
    show = dropped + region_warnings + other_warnings[:2]
    head = "".join(f"<th>{html.escape(str(h).replace('_', ' ').title())}</th>" for h in rows[0])
    body = ""
    for r in show:
        cls = "tag" if r[2] == "dropped" else "tag ok"
        body += (f"<tr><td>{r[0]}</td><td>{r[1]}</td><td><span class='{cls}'>{r[2]}</span></td>"
                 f"<td>{html.escape(str(r[3]))}</td></tr>")
    return page(
        "<h1>Every problem is logged, nothing is silently lost</h1>"
        f"<div class='sub'>{len(dropped)} rows dropped and {len(warnings)} rows auto-corrected. "
        "Each entry points to the exact file and spreadsheet row. (Data Issues sheet)</div>"
        f"<table><tr>{head}</tr>{body}</table>"
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome", default=DEFAULT_CHROME)
    args = ap.parse_args()
    reports = sorted((ROOT / "output").glob("weekly_sales_report_*.xlsx"))
    if not reports:
        raise SystemExit("Run the report first: python -m report_automator --config config.example.yaml")
    xlsx = reports[-1]
    for name, content, size in [
        ("01-messy-input", messy_input(), "1280,720"),
        ("02-report-summary", report_summary(xlsx), "1280,720"),
        ("03-data-issues", data_issues(xlsx), "1280,720"),
    ]:
        print("wrote", shoot(args.chrome, content, name, size))


if __name__ == "__main__":
    main()
