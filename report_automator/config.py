"""Configuration loading with sensible defaults."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEFAULT_COLUMN_ALIASES: dict[str, str] = {
    # order id
    "order_id": "order_id",
    "order id": "order_id",
    "orderid": "order_id",
    "order no": "order_id",
    "order number": "order_id",
    # date
    "order_date": "order_date",
    "order date": "order_date",
    "date": "order_date",
    "sale date": "order_date",
    "sale_date": "order_date",
    # region
    "region": "region",
    "area": "region",
    "territory": "region",
    # product
    "product": "product",
    "item": "product",
    "product name": "product",
    # quantity
    "quantity": "quantity",
    "qty": "quantity",
    "units": "quantity",
    # unit price
    "unit_price": "unit_price",
    "unit price": "unit_price",
    "price": "unit_price",
    # total
    "total": "total",
    "amount": "total",
    "revenue": "total",
    "line total": "total",
}

DEFAULT_DATE_FORMATS: list[str] = [
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%d-%m-%Y",
    "%b %d, %Y",
    "%d %b %Y",
]


@dataclass
class Config:
    input_dir: Path = Path("sample_data")
    output_dir: Path = Path("output")
    report_name: str = "weekly_sales_report"
    currency_symbol: str = "₹"
    date_formats: list[str] = field(default_factory=lambda: list(DEFAULT_DATE_FORMATS))
    column_aliases: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_COLUMN_ALIASES))
    top_products: int = 5
    file_patterns: list[str] = field(default_factory=lambda: ["*.csv", "*.xlsx"])

    @classmethod
    def from_dict(cls, data: dict[str, Any], base_dir: Path | None = None) -> "Config":
        cfg = cls()
        base = base_dir or Path.cwd()
        if "input_dir" in data:
            cfg.input_dir = (base / data["input_dir"]).resolve()
        if "output_dir" in data:
            cfg.output_dir = (base / data["output_dir"]).resolve()
        for key in ("report_name", "currency_symbol", "top_products"):
            if key in data:
                setattr(cfg, key, data[key])
        if "date_formats" in data:
            cfg.date_formats = list(data["date_formats"])
        if "file_patterns" in data:
            cfg.file_patterns = list(data["file_patterns"])
        if "column_aliases" in data:
            # User aliases extend (and can override) the defaults.
            extra = {str(k).strip().lower(): str(v) for k, v in data["column_aliases"].items()}
            cfg.column_aliases.update(extra)
        if not isinstance(cfg.top_products, int) or cfg.top_products < 1:
            raise ValueError("top_products must be a positive integer")
        return cfg


def load_config(path: Path | None) -> Config:
    """Load a YAML config file. Relative paths are resolved against the file's folder."""
    if path is None:
        return Config()
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"Config file not found: {path}")
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise ValueError(f"Config file must contain a mapping: {path}")
    return Config.from_dict(data, base_dir=path.parent.resolve())
