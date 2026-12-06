"""PNG charts (for README/email use). Excel charts are created separately in excel_report.py."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # no GUI needed; works on servers and scheduled jobs
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

from .summary import Summary  # noqa: E402

BLUE = "#2563EB"
GREY = "#475569"


def _style(ax, title: str) -> None:
    ax.set_title(title, fontsize=13, fontweight="bold", color="#0F172A", loc="left")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#E2E8F0")
    ax.set_axisbelow(True)
    ax.tick_params(colors=GREY)


def save_charts(summary: Summary, out_dir: Path, currency_symbol: str = "₹") -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    money = FuncFormatter(lambda v, _: f"{currency_symbol}{v:,.0f}")
    paths: list[Path] = []

    fig, ax = plt.subplots(figsize=(8, 4), dpi=150)
    weeks = summary.by_week
    ax.plot(weeks["week_start"], weeks["revenue"], marker="o", color=BLUE, linewidth=2)
    ax.yaxis.set_major_formatter(money)
    _style(ax, "Weekly revenue")
    fig.autofmt_xdate()
    fig.tight_layout()
    p = out_dir / "weekly_revenue.png"
    fig.savefig(p)
    plt.close(fig)
    paths.append(p)

    fig, ax = plt.subplots(figsize=(8, 4), dpi=150)
    regions = summary.by_region.sort_values("revenue")
    ax.barh(regions["region"], regions["revenue"], color=BLUE)
    ax.xaxis.set_major_formatter(money)
    _style(ax, "Revenue by region")
    ax.grid(axis="x", color="#E2E8F0")
    ax.grid(axis="y", visible=False)
    fig.tight_layout()
    p = out_dir / "revenue_by_region.png"
    fig.savefig(p)
    plt.close(fig)
    paths.append(p)
    return paths
