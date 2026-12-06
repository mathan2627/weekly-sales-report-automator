import importlib.util
from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from report_automator.cli import main
from report_automator.config import Config, load_config
from report_automator.loader import InputError, find_input_files
from report_automator.pipeline import run

ROOT = Path(__file__).resolve().parents[1]


def _load_generator():
    spec = importlib.util.spec_from_file_location("gen", ROOT / "scripts" / "generate_sample_data.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def sample_dir(tmp_path):
    data = tmp_path / "data"
    _load_generator().generate(data, seed=7)
    return data


def test_full_run_produces_report(sample_dir, tmp_path):
    cfg = Config(input_dir=sample_dir, output_dir=tmp_path / "out")
    result = run(cfg, timestamp=datetime(2026, 11, 24))

    assert result.report_path.name == "weekly_sales_report_2026-11-24.xlsx"
    assert result.report_path.exists()
    assert all(p.exists() for p in result.chart_paths)

    # 140 + 1 dup + 2 bad (online) + 120 + 3 bad (retail) + 60 + 1 bad (wholesale)
    assert result.rows_read == 327
    dropped = [i for i in result.issues if i.severity == "dropped"]
    assert len(dropped) == 6  # dup, bad qty, bad date, no product, no price, zero qty
    warnings = [i for i in result.issues if i.severity == "warning"]
    assert any("Missing region" in w.message for w in warnings)
    assert result.rows_clean == 321

    wb = load_workbook(result.report_path)
    assert wb.sheetnames == ["Summary", "By Week", "By Region", "By Product", "Clean Data", "Data Issues"]
    assert len(wb["Summary"]._charts) == 2
    # revenue in the workbook matches the cleaned data
    total_cell = next(r[1].value for r in wb["Summary"].iter_rows(min_row=4, max_row=12) if r[0].value == "Total revenue")
    assert total_cell == pytest.approx(result.clean["total"].sum(), abs=0.01)


def test_cli_end_to_end(sample_dir, tmp_path, capsys):
    out = tmp_path / "cli_out"
    code = main(["--input", str(sample_dir), "--output", str(out)])
    assert code == 0
    assert list(out.glob("weekly_sales_report_*.xlsx"))
    assert (out / "run.log").read_text(encoding="utf-8").strip()
    assert "Done." in capsys.readouterr().out


def test_cli_reports_missing_folder(tmp_path):
    code = main(["--input", str(tmp_path / "nope"), "--output", str(tmp_path / "o")])
    assert code == 1


def test_missing_required_column_is_reported(tmp_path):
    (tmp_path / "bad.csv").write_text("id,when\n1,2026-10-05\n", encoding="utf-8")
    cfg = Config(input_dir=tmp_path, output_dir=tmp_path / "o")
    with pytest.raises(InputError, match="missing required columns"):
        run(cfg)


def test_issue_rows_match_file_lines_after_blank_lines(tmp_path):
    (tmp_path / "s.csv").write_text(
        "order id,date,region,product,qty,price\n"
        "A-1,2026-10-05,North,Mouse,1,100\n"
        "\n"
        "A-2,2026-10-05,North,Mouse,0,100\n",
        encoding="utf-8",
    )
    result = run(Config(input_dir=tmp_path, output_dir=tmp_path / "o"))
    assert [(i.source_row, i.severity) for i in result.issues] == [(4, "dropped")]


def test_config_file_resolves_relative_paths(tmp_path):
    (tmp_path / "in").mkdir()
    (tmp_path / "in" / "a.csv").write_text("x\n", encoding="utf-8")
    cfg_file = tmp_path / "config.yaml"
    cfg_file.write_text("input_dir: in\noutput_dir: out\ntop_products: 3\n", encoding="utf-8")
    cfg = load_config(cfg_file)
    assert cfg.input_dir == (tmp_path / "in").resolve()
    assert cfg.top_products == 3
    assert [p.name for p in find_input_files(cfg)] == ["a.csv"]
