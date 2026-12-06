"""End-to-end pipeline: load -> clean -> summarise -> write outputs."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pandas as pd

from .charts import save_charts
from .cleaning import Issue, clean_sales
from .config import Config
from .excel_report import write_report
from .loader import load_all
from .summary import Summary, summarise

log = logging.getLogger(__name__)


@dataclass
class RunResult:
    report_path: Path
    chart_paths: list[Path]
    rows_read: int
    rows_clean: int
    issues: list[Issue]
    summary: Summary
    clean: pd.DataFrame


def run(cfg: Config, timestamp: datetime | None = None) -> RunResult:
    raw = load_all(cfg)
    log.info("Read %s rows in total", len(raw))
    clean, issues = clean_sales(raw, cfg.date_formats)
    dropped = sum(1 for i in issues if i.severity == "dropped")
    log.info("Kept %s rows, dropped %s, %s warnings", len(clean), dropped, len(issues) - dropped)
    for issue in issues:
        log.debug("%s row %s: %s (%s)", issue.source_file, issue.source_row, issue.message, issue.severity)

    summary = summarise(clean, cfg.top_products)
    stamp = (timestamp or datetime.now()).strftime("%Y-%m-%d")
    out_dir = Path(cfg.output_dir)
    report_path = write_report(
        out_dir / f"{cfg.report_name}_{stamp}.xlsx", summary, clean, issues, cfg.currency_symbol
    )
    chart_paths = save_charts(summary, out_dir / "charts", cfg.currency_symbol)
    log.info("Report written to %s", report_path)
    return RunResult(report_path, chart_paths, len(raw), len(clean), issues, summary, clean)
