"""Command-line entry point: python -m report_automator --config config.yaml"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from .config import load_config
from .loader import InputError
from .pipeline import run


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="report_automator",
        description="Turn a folder of CSV/Excel sales exports into a formatted weekly Excel report.",
    )
    p.add_argument("--config", type=Path, help="YAML config file (see config.example.yaml)")
    p.add_argument("--input", type=Path, help="Folder with CSV/XLSX files (overrides config)")
    p.add_argument("--output", type=Path, help="Output folder (overrides config)")
    p.add_argument("-v", "--verbose", action="store_true", help="Show every data issue in the log")
    return p


def setup_logging(output_dir: Path, verbose: bool) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", "%Y-%m-%d %H:%M:%S")
    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(logging.DEBUG)
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.DEBUG if verbose else logging.INFO)
    console.setFormatter(fmt)
    logfile = logging.FileHandler(output_dir / "run.log", encoding="utf-8")
    logfile.setLevel(logging.DEBUG)
    logfile.setFormatter(fmt)
    root.addHandler(console)
    root.addHandler(logfile)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cfg = load_config(args.config)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Config error: {exc}", file=sys.stderr)
        return 2
    if args.input:
        cfg.input_dir = args.input.resolve()
    if args.output:
        cfg.output_dir = args.output.resolve()

    setup_logging(Path(cfg.output_dir), args.verbose)
    log = logging.getLogger("report_automator")
    try:
        result = run(cfg)
    except InputError as exc:
        log.error("%s", exc)
        return 1
    except ValueError as exc:
        log.error("Could not build report: %s", exc)
        return 1

    dropped = sum(1 for i in result.issues if i.severity == "dropped")
    print()
    print(f"Done. {result.rows_clean} of {result.rows_read} rows used ({dropped} dropped).")
    print(f"Report: {result.report_path}")
    if result.issues:
        print("See the 'Data Issues' sheet for details on every dropped or adjusted row.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
