"""Write a formatted Excel workbook with native Excel charts."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from .cleaning import Issue
from .summary import Summary

HEADER_FILL = PatternFill("solid", fgColor="1F3A5F")
HEADER_FONT = Font(bold=True, color="FFFFFF")
TITLE_FONT = Font(bold=True, size=16, color="1F3A5F")
LABEL_FONT = Font(bold=True, color="333333")
THIN = Side(style="thin", color="D0D7E2")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

MONEY_COLUMNS = {"revenue", "total", "unit_price", "avg_price"}


def _money_format(symbol: str) -> str:
    return f'"{symbol}"#,##0.00'


def _write_table(ws: Worksheet, df: pd.DataFrame, start_row: int, start_col: int, money_fmt: str) -> tuple[int, int]:
    """Write df with styled header. Returns (last_row, last_col)."""
    for j, col in enumerate(df.columns):
        cell = ws.cell(row=start_row, column=start_col + j, value=str(col).replace("_", " ").title())
        cell.fill, cell.font, cell.border = HEADER_FILL, HEADER_FONT, BORDER
        cell.alignment = Alignment(horizontal="center")
    for i, record in enumerate(df.itertuples(index=False), start=1):
        for j, value in enumerate(record):
            if isinstance(value, pd.Timestamp):
                value = value.to_pydatetime().date()
            cell = ws.cell(row=start_row + i, column=start_col + j, value=value)
            cell.border = BORDER
            col_name = df.columns[j]
            if col_name in MONEY_COLUMNS:
                cell.number_format = money_fmt
            elif col_name in ("order_date", "week_start"):
                cell.number_format = "dd mmm yyyy"
            elif col_name == "share_pct":
                cell.number_format = '0.0"%"'
    return start_row + len(df), start_col + len(df.columns) - 1


def _autosize(ws: Worksheet, min_width: int = 10, max_width: int = 45) -> None:
    widths: dict[int, int] = {}
    for row in ws.iter_rows():
        for cell in row:
            if cell.value is not None:
                widths[cell.column] = max(widths.get(cell.column, 0), len(str(cell.value)))
    for col, width in widths.items():
        ws.column_dimensions[get_column_letter(col)].width = max(min_width, min(max_width, width + 3))


def _sheet_with_table(wb: Workbook, title: str, df: pd.DataFrame, money_fmt: str) -> Worksheet:
    ws = wb.create_sheet(title)
    _write_table(ws, df, 1, 1, money_fmt)
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    _autosize(ws)
    return ws


def write_report(
    path: Path,
    summary: Summary,
    clean: pd.DataFrame,
    issues: list[Issue],
    currency_symbol: str = "₹",
) -> Path:
    money_fmt = _money_format(currency_symbol)
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"

    ws["A1"] = "Weekly Sales Report"
    ws["A1"].font = TITLE_FONT
    ws["A2"] = "Generated automatically from the files in the input folder."
    ws["A2"].font = Font(italic=True, color="666666")

    row = 4
    for label, value in summary.kpis.items():
        ws.cell(row=row, column=1, value=label).font = LABEL_FONT
        cell = ws.cell(row=row, column=2, value=value)
        if label in ("Total revenue", "Average order value", "Latest week revenue"):
            cell.number_format = money_fmt
        row += 1

    region_top = row + 2
    ws.cell(row=region_top - 1, column=1, value="Revenue by region").font = LABEL_FONT
    region_last, _ = _write_table(ws, summary.by_region, region_top, 1, money_fmt)

    top_top = region_last + 3
    ws.cell(row=top_top - 1, column=1, value=f"Top {len(summary.top_products)} products").font = LABEL_FONT
    _write_table(ws, summary.top_products, top_top, 1, money_fmt)
    _autosize(ws)
    ws.column_dimensions["A"].width = 30

    # Native Excel bar chart: revenue by region
    bar = BarChart()
    bar.title = "Revenue by region"
    bar.y_axis.title = f"Revenue ({currency_symbol})"
    bar.y_axis.numFmt = "#,##0"
    rev_col = list(summary.by_region.columns).index("revenue") + 1
    bar.add_data(Reference(ws, min_col=rev_col, min_row=region_top, max_row=region_last), titles_from_data=True)
    bar.set_categories(Reference(ws, min_col=1, min_row=region_top + 1, max_row=region_last))
    bar.legend = None
    bar.height, bar.width = 7.5, 15
    ws.add_chart(bar, "H4")

    week_ws = _sheet_with_table(wb, "By Week", summary.by_week, money_fmt)
    line = LineChart()
    line.title = "Weekly revenue"
    line.y_axis.title = f"Revenue ({currency_symbol})"
    line.y_axis.numFmt = "#,##0"
    line.x_axis.number_format = "dd mmm"
    last = len(summary.by_week) + 1
    rev_idx = list(summary.by_week.columns).index("revenue") + 1
    line.add_data(Reference(week_ws, min_col=rev_idx, min_row=1, max_row=last), titles_from_data=True)
    line.set_categories(Reference(week_ws, min_col=1, min_row=2, max_row=last))
    line.legend = None
    line.height, line.width = 7.5, 15
    ws.add_chart(line, "H21")

    _sheet_with_table(wb, "By Region", summary.by_region, money_fmt)
    _sheet_with_table(wb, "By Product", summary.by_product, money_fmt)
    _sheet_with_table(wb, "Clean Data", clean, money_fmt)
    issues_df = pd.DataFrame(
        [vars(i) for i in issues], columns=["source_file", "source_row", "severity", "message"]
    )
    if issues_df.empty:
        issues_df = pd.DataFrame([{"source_file": "", "source_row": "", "severity": "", "message": "No issues found"}])
    _sheet_with_table(wb, "Data Issues", issues_df, money_fmt)

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path
