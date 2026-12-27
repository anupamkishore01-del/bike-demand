from pathlib import Path

import pandas as pd
import pytest

from bike_demand.cli import main
from bike_demand.leakdemo import demonstrate
from bike_demand.pipeline import run_pipeline


def test_row_shift_over_a_missing_hour_leaks_or_mislabels():
    table = demonstrate()
    target = pd.Timestamp("2012-06-01 07:00")
    row = table.loc[target]
    assert row["row_shift"] == 45  # the 05:00 count presented as "1 hour ago"
    assert row["backfill_then_shift"] == row["actual"]  # repaired with the target itself
    assert row["interpolate_then_shift"] == (45 + row["actual"]) / 2
    assert pd.isna(row["clock_lookup"])  # honest: that hour was never observed


def test_demo_command_runs_headless(tmp_path, capsys):
    assert main(["demo", "--no-ui", "--out", str(tmp_path)]) == 0
    text = capsys.readouterr().out
    assert "SYNTHETIC FIXTURE" in text and "MAE rentals/h" in text
    assert (tmp_path / "predictions.csv").exists()


def test_bad_inputs_return_nonzero_exit_codes(tmp_path, capsys):
    assert main(["run", "--csv", str(tmp_path / "nope.csv"), "--out", str(tmp_path)]) == 2
    bad = tmp_path / "bad.csv"
    pd.DataFrame(
        {"dteday": ["2012-01-01"] * 2, "hr": [1, 1], "holiday": 0, "workingday": 0, "cnt": [1, 2]}
    ).to_csv(bad, index=False)
    assert main(["run", "--csv", str(bad), "--out", str(tmp_path / "o")]) == 1
    assert "duplicate" in capsys.readouterr().err


REAL = Path("data/raw/hour.csv")


@pytest.mark.skipif(not REAL.exists(), reason="real UCI file not downloaded (bike-demand download)")
def test_real_dataset_end_to_end(tmp_path):
    metrics = run_pipeline(REAL, tmp_path, "UCI real")
    prov = metrics["provenance"]
    assert prov["rows"] == 17379 and prov["first_timestamp"].startswith("2011-01-01")
    assert prov["grid_hours"] == 731 * 24  # 2011 and 2012 in full
    assert prov["missing_hours"] == 731 * 24 - prov["rows"]
    assert prov["last_timestamp"].startswith("2012-12-31 23")
    assert metrics["split"]["test_start"].startswith("2012-10-09")
