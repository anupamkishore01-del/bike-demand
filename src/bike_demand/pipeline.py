"""One pipeline: load -> features -> split -> select -> forecast -> export.

The CLI, the metrics and the dashboard all read what this module writes.
"""

from __future__ import annotations

import json
import platform
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn

from bike_demand.config import COMMUTE_WINDOWS, MODEL_CONFIGS, SEED, SplitSettings
from bike_demand.data import CITATION, SOURCE_URL, load_hourly
from bike_demand.features import (
    CALENDAR_COLUMNS,
    FEATURE_COLUMNS,
    LAG_COLUMNS,
    ROLL_COLUMNS,
    availability_table,
    build_features,
    worked_example,
)
from bike_demand.metrics import commute_mask, day_of_week_table, summarise
from bike_demand.modeling import fit_model, predict, scoreable, select_config
from bike_demand.report import concrete_miss, largest_underpredictions, worst_week
from bike_demand.splits import make_split

# Each ablation drops a group of features and refits the chosen configuration.
ABLATIONS = {
    "full model": [],
    "without lag_1": ["lag_1"],
    "without lag_24": ["lag_24"],
    "without lag_168": ["lag_168"],
    "without rolling means": ROLL_COLUMNS,
    "calendar only": LAG_COLUMNS + ROLL_COLUMNS,
}


def prediction_frame(test: pd.DataFrame, forecast: np.ndarray, windows) -> pd.DataFrame:
    """Every test hour with forecast, baseline, signed errors and the features used."""
    last_week = test["lag_168"]
    # Documented fallback for display only: last week, else yesterday, else the last hour.
    # Scoring never uses it, so both forecasters stay on identical timestamps.
    fallback = last_week.fillna(test["lag_24"]).fillna(test["lag_1"])
    source = np.select(
        [last_week.notna(), test["lag_24"].notna(), test["lag_1"].notna()],
        ["lag_168", "lag_24", "lag_1"],
        default="none",
    )
    observed = test["target"].notna()
    frame = pd.DataFrame(
        {
            "timestamp": test.index,
            "observed": observed.to_numpy(),
            "actual": test["target"].to_numpy(),
            "forecast": forecast,
            "baseline_week": last_week.to_numpy(),
            "baseline_fallback": fallback.to_numpy(),
            "baseline_source": source,
            "scored": (observed & last_week.notna()).to_numpy(),
        }
    )
    # Signed error = forecast - actual, so negative means under-forecast.
    frame["error_model"] = (frame["forecast"] - frame["actual"]).where(frame["scored"])
    frame["error_baseline"] = (frame["baseline_week"] - frame["actual"]).where(frame["scored"])
    frame["is_peak"] = commute_mask(test["hour"], test["is_workingday"], windows)
    for column in FEATURE_COLUMNS:
        frame[column] = test[column].to_numpy()
    return frame


def run_ablation(features, test_rows, params, train_rows, seed) -> pd.DataFrame:
    test = features.loc[test_rows & scoreable(features)]
    baseline_mae = float((test["lag_168"] - test["target"]).abs().mean())
    records = []
    for name, dropped in ABLATIONS.items():
        columns = [c for c in FEATURE_COLUMNS if c not in dropped]
        model = fit_model(features, params, train_rows, columns, seed)
        errors = predict(model, test, columns) - test["target"].to_numpy()
        records.append(
            {
                "variant": name,
                "features_dropped": ", ".join(dropped) or "none",
                "n_scored": len(test),
                "mae": float(np.abs(errors).mean()),
                "rmse": float(np.sqrt((errors**2).mean())),
                "last_week_mae": baseline_mae,
            }
        )
    table = pd.DataFrame(records)
    table["mae_change_vs_full"] = table["mae"] - table.loc[0, "mae"]
    return table


def run_pipeline(
    csv_path,
    out_dir,
    label: str,
    split_settings: SplitSettings | None = None,
    windows=COMMUTE_WINDOWS,
    configs=MODEL_CONFIGS,
    seed: int = SEED,
) -> dict:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    grid, provenance = load_hourly(csv_path)
    features = build_features(grid)
    split = make_split(features.index, split_settings)

    best, selection = select_config(features, split, configs, FEATURE_COLUMNS, seed)
    train_rows = split.train_mask(features.index)
    test_rows = split.test_mask(features.index)
    model = fit_model(features, configs[best], train_rows, FEATURE_COLUMNS, seed)

    # Features at hour t use only counts before t, so already observed test hours serve
    # as history for later test hours while the fitted model stays frozen.
    test = features.loc[test_rows]
    pred = prediction_frame(test, predict(model, test, FEATURE_COLUMNS), windows)
    ablation = run_ablation(features, test_rows, configs[best], train_rows, seed)
    misses = largest_underpredictions(pred)
    miss_summary, miss_text = concrete_miss(pred, features["target"])
    week_summary, week_text = worst_week(pred, features)

    pred.to_csv(out / "predictions.csv", index=False, lineterminator="\n")
    selection.to_csv(out / "selection.csv", index=False, lineterminator="\n")
    ablation.to_csv(out / "ablation.csv", index=False, lineterminator="\n")
    day_of_week_table(pred).to_csv(out / "day_of_week.csv", index=False, lineterminator="\n")
    misses.to_csv(out / "underpredictions.csv", index=False, lineterminator="\n")

    example_time = pred.loc[pred["scored"], "timestamp"].iloc[len(pred) // 2]
    (out / "feature_availability.md").write_text(availability_table(), encoding="utf-8")
    (out / "worked_example.md").write_text(
        worked_example(grid, features, example_time), encoding="utf-8"
    )
    (out / "concrete_miss.md").write_text(miss_text, encoding="utf-8")
    (out / "worst_week.md").write_text(week_text, encoding="utf-8")

    metrics = {
        "label": label,
        "units": "rentals per hour; signed error = forecast - actual",
        "citation": CITATION,
        "source_url": SOURCE_URL,
        "provenance": provenance.as_dict(),
        "split": split.as_dict(),
        "commute_windows": [list(w) for w in windows],
        "seed": seed,
        "model": {
            "chosen": best,
            "params": configs[best],
            "candidates": configs,
            "feature_columns": FEATURE_COLUMNS,
            "calendar_columns": CALENDAR_COLUMNS,
            "early_stopping": False,
        },
        "selection_mean_mae": selection.groupby("config", sort=False)["mae"].mean().to_dict(),
        "test": summarise(pred),
        "highlights": {"largest_underprediction": miss_summary, "worst_week": week_summary},
        "environment": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
        },
    }
    (out / "metrics.json").write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")
    return metrics
