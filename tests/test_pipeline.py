import json

import pandas as pd

from bike_demand.metrics import summarise
from bike_demand.pipeline import run_pipeline

EXPECTED_FILES = [
    "predictions.csv", "metrics.json", "selection.csv", "ablation.csv", "day_of_week.csv",
    "underpredictions.csv", "feature_availability.md", "worked_example.md",
    "concrete_miss.md", "worst_week.md",
]  # fmt: skip


def test_every_output_is_written(results):
    out, _ = results
    assert all((out / name).exists() for name in EXPECTED_FILES)


def test_exported_metrics_are_traceable_to_the_exported_predictions(results):
    out, metrics = results
    pred = pd.read_csv(out / "predictions.csv", parse_dates=["timestamp"])
    recomputed = summarise(pred)
    stored = json.loads((out / "metrics.json").read_text())["test"]
    assert recomputed["model"]["mae"] == stored["model"]["mae"] == metrics["test"]["model"]["mae"]
    assert recomputed["baseline"]["rmse"] == stored["baseline"]["rmse"]
    assert recomputed["peak"] == stored["peak"]


def test_test_period_is_the_last_twelve_weeks_after_the_cutoff(results):
    out, metrics = results
    pred = pd.read_csv(out / "predictions.csv", parse_dates=["timestamp"])
    start = pd.Timestamp(metrics["split"]["test_start"])
    assert pred["timestamp"].min() == start
    assert pred["timestamp"].max() - start == pd.Timedelta(weeks=12) - pd.Timedelta(hours=1)
    assert len(pred) == 12 * 7 * 24  # a complete grid: missing hours are rows, not omissions


def test_coverage_is_reported_and_below_one_when_last_week_is_missing(results):
    _, metrics = results
    test = metrics["test"]
    assert 0.9 < test["coverage"] < 1.0
    assert test["n_scored"] < test["n_observed"] <= test["n_hours"]
    assert test["n_missing_hours"] == test["n_hours"] - test["n_observed"] > 0


def test_ablation_keeps_every_variant_including_worse_ones(results):
    out, _ = results
    ablation = pd.read_csv(out / "ablation.csv")
    assert len(ablation) == 6 and ablation["variant"].iloc[0] == "full model"
    assert ablation["n_scored"].nunique() == 1  # every variant scored on the same hours
    assert (ablation["mae_change_vs_full"] > 0).any()  # at least one removal hurts


def test_largest_underpredictions_are_negative_and_sorted(results):
    out, _ = results
    misses = pd.read_csv(out / "underpredictions.csv")
    assert (misses["error_model"] < 0).all() and misses["error_model"].is_monotonic_increasing


def test_the_same_inputs_give_byte_identical_predictions(results, fixture_csv, tmp_path):
    out, _ = results
    run_pipeline(fixture_csv, tmp_path, "again")
    assert (tmp_path / "predictions.csv").read_bytes() == (out / "predictions.csv").read_bytes()


def test_concrete_miss_only_cites_hours_before_the_target(results):
    out, metrics = results
    stamp = pd.Timestamp(metrics["highlights"]["largest_underprediction"]["timestamp"])
    text = (out / "concrete_miss.md").read_text()
    assert f"{stamp - pd.Timedelta(hours=1):%H:%M}=" in text
    assert f"{stamp:%H:%M}=" not in text
