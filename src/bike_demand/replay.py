"""Load exported results and slice them for the replay screen (no UI code here)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from bike_demand.metrics import summarise

REQUIRED_COLUMNS = [
    "timestamp", "observed", "actual", "forecast", "baseline_week", "baseline_fallback",
    "baseline_source", "scored", "error_model", "error_baseline", "is_peak", "dayofweek",
]  # fmt: skip


class ReplayDataError(RuntimeError):
    """The output folder is missing, incomplete or unreadable."""


def load_outputs(out_dir: str | Path) -> tuple[pd.DataFrame, dict]:
    folder = Path(out_dir)
    pred_path, metrics_path = folder / "predictions.csv", folder / "metrics.json"
    if not pred_path.exists() or not metrics_path.exists():
        raise ReplayDataError(f"No results found in '{folder}'.")
    try:
        pred = pd.read_csv(pred_path, parse_dates=["timestamp"])
        metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as error:
        raise ReplayDataError(f"Results in '{folder}' could not be read: {error}") from error
    missing = [c for c in REQUIRED_COLUMNS if c not in pred.columns]
    if missing:
        raise ReplayDataError(f"predictions.csv lacks columns: {missing}")
    return pred, metrics


def slice_predictions(pred: pd.DataFrame, start: pd.Timestamp, days: int) -> pd.DataFrame:
    begin = pd.Timestamp(start).normalize()
    stop = begin + pd.Timedelta(days=days)
    return pred[(pred["timestamp"] >= begin) & (pred["timestamp"] < stop)].reset_index(drop=True)


def slice_summary(view: pd.DataFrame) -> dict:
    """Same function that produced metrics.json, applied to the visible rows."""
    return summarise(view)


def describe_slice(view: pd.DataFrame) -> str:
    """Compact text alternative for the chart."""
    if view.empty:
        return "No hours in this window."
    summary = summarise(view)
    first, last = view["timestamp"].min(), view["timestamp"].max()
    text = (
        f"{first:%a %d %b %Y %H:%M} to {last:%a %d %b %H:%M}: {len(view)} hours, "
        f"{summary['n_missing_hours']} missing from the source data."
    )
    if summary["n_scored"] == 0:
        return text + " No hour could be scored against last week."
    scored = view[view["scored"]]
    model_wins = int((scored["error_model"].abs() < scored["error_baseline"].abs()).sum())
    worst = scored.loc[scored["error_model"].abs().idxmax()]
    return (
        text + f" Model MAE {summary['model']['mae']:.1f} vs last-week MAE "
        f"{summary['baseline']['mae']:.1f} rentals per hour on {summary['n_scored']} scored hours; "
        f"the model was closer in {model_wins}. Largest model miss: {worst['timestamp']:%a %H:%M}, "
        f"forecast {worst['forecast']:.0f} against {worst['actual']:.0f}."
    )


def status_label(row: pd.Series) -> str:
    if not row["observed"]:
        return "missing hour"
    if not row["scored"]:
        return "not scored (no last-week value)"
    return "scored"
