"""Metrics computed only from the exported predictions table (units: rentals per hour)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from bike_demand.config import COMMUTE_WINDOWS

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def commute_mask(hours, workingday, windows=COMMUTE_WINDOWS) -> np.ndarray:
    """True for working-day hours inside any inclusive (first, last) commute window."""
    hours = np.asarray(hours)
    inside = np.zeros(len(hours), dtype=bool)
    for first, last in windows:
        inside |= (hours >= first) & (hours <= last)
    return inside & (np.asarray(workingday) == 1)


def error_stats(errors: pd.Series) -> dict:
    """MAE, RMSE and mean signed error (forecast - actual; negative = under-forecast)."""
    return {
        "mae": float(errors.abs().mean()),
        "rmse": float(np.sqrt((errors**2).mean())),
        "bias": float(errors.mean()),
    }


def _group(scored: pd.DataFrame, mask: pd.Series) -> dict:
    part = scored[mask]
    if part.empty:
        return {"n": 0, "model_mae": None, "baseline_mae": None}
    return {
        "n": len(part),
        "model_mae": float(part["error_model"].abs().mean()),
        "baseline_mae": float(part["error_baseline"].abs().mean()),
    }


def summarise(pred: pd.DataFrame) -> dict:
    """Head-to-head summary on the identical scored timestamps."""
    scored = pred[pred["scored"]]
    observed = int(pred["observed"].sum())
    out = {
        "n_hours": len(pred),
        "n_observed": observed,
        "n_missing_hours": int((~pred["observed"]).sum()),
        "n_scored": len(scored),
        "coverage": len(scored) / observed if observed else None,
    }
    if scored.empty:
        return {**out, "model": None, "baseline": None, "peak": None, "off_peak": None}
    model = error_stats(scored["error_model"])
    baseline = error_stats(scored["error_baseline"])
    peak = scored["is_peak"].astype(bool)
    return {
        **out,
        "model": model,
        "baseline": baseline,
        "mae_improvement_pct": 100 * (baseline["mae"] - model["mae"]) / baseline["mae"],
        "model_beats_baseline": model["mae"] < baseline["mae"],
        "peak": _group(scored, peak),
        "off_peak": _group(scored, ~peak),
    }


def day_of_week_table(pred: pd.DataFrame) -> pd.DataFrame:
    scored = pred[pred["scored"]]
    rows = []
    for day in range(7):
        part = scored[scored["dayofweek"] == day]
        if part.empty:
            continue
        rows.append(
            {
                "day": DAY_NAMES[day],
                "n": len(part),
                "model_mae": part["error_model"].abs().mean(),
                "baseline_mae": part["error_baseline"].abs().mean(),
                "model_bias": part["error_model"].mean(),
            }
        )
    return pd.DataFrame(rows)
