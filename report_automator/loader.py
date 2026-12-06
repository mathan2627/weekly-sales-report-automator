"""Read CSV and Excel sales exports into one DataFrame with standard column names."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from .config import Config

log = logging.getLogger(__name__)

REQUIRED_COLUMNS = ["order_id", "order_date", "region", "product", "quantity"]
STANDARD_COLUMNS = REQUIRED_COLUMNS + ["unit_price", "total"]


class InputError(Exception):
    """Raised when the input folder or files cannot be used."""


def find_input_files(cfg: Config) -> list[Path]:
    folder = Path(cfg.input_dir)
    if not folder.is_dir():
        raise InputError(f"Input folder not found: {folder}")
    files: set[Path] = set()
    for pattern in cfg.file_patterns:
        files.update(p for p in folder.glob(pattern) if p.is_file() and not p.name.startswith("~$"))
    if not files:
        raise InputError(f"No input files matching {cfg.file_patterns} in {folder}")
    return sorted(files)


def _standardise_columns(df: pd.DataFrame, aliases: dict[str, str], source: str) -> pd.DataFrame:
    rename: dict[str, str] = {}
    for col in df.columns:
        key = " ".join(str(col).strip().lower().replace("_", " ").split())
        target = aliases.get(key) or aliases.get(key.replace(" ", "_"))
        if target:
            rename[col] = target
    df = df.rename(columns=rename)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise InputError(f"{source}: missing required columns {missing} (found {list(df.columns)})")
    if "unit_price" not in df.columns and "total" not in df.columns:
        raise InputError(f"{source}: needs a unit price or a total column")
    for col in STANDARD_COLUMNS:
        if col not in df.columns:
            df[col] = None
    return df[STANDARD_COLUMNS]


def read_file(path: Path, cfg: Config) -> pd.DataFrame:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        # keep blank lines so row numbers match the file; they are dropped below
        df = pd.read_csv(path, dtype=object, skip_blank_lines=False, encoding="utf-8-sig")
    elif suffix in (".xlsx", ".xlsm"):
        df = pd.read_excel(path, dtype=object)
    else:
        raise InputError(f"Unsupported file type: {path.name}")
    # Spreadsheet row number (header is row 1), recorded before blank rows are removed
    df["source_row"] = range(2, len(df) + 2)
    df = df.dropna(how="all", subset=[c for c in df.columns if c != "source_row"])
    source_rows = df["source_row"].tolist()
    df = _standardise_columns(df.drop(columns="source_row"), cfg.column_aliases, path.name)
    df["source_file"] = path.name
    df["source_row"] = source_rows
    log.info("Loaded %s rows from %s", len(df), path.name)
    return df


def load_all(cfg: Config) -> pd.DataFrame:
    frames = [read_file(p, cfg) for p in find_input_files(cfg)]
    return pd.concat(frames, ignore_index=True)
