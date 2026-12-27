"""Plain-text and markdown write-ups built from the exported predictions."""

from __future__ import annotations

import pandas as pd

from bike_demand.features import md_table

UNDERPREDICTION_COLUMNS = [
    "timestamp",
    "actual",
    "forecast",
    "error_model",
    "baseline_week",
    "lag_1",
    "lag_24",
    "lag_168",
    "roll_mean_24",
]


def largest_underpredictions(pred: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    """The n scored hours where the forecast was furthest below the actual count."""
    scored = pred[pred["scored"]]
    return scored.nsmallest(n, "error_model")[UNDERPREDICTION_COLUMNS].reset_index(drop=True)


def _show(value) -> str:
    return "missing" if pd.isna(value) else f"{value:.0f}"


def _mae(errors: pd.Series) -> float:
    return float(errors.abs().mean())


def _closest_signal(row: pd.Series) -> tuple[str, float]:
    options = {name: row[name] for name in ("lag_1", "lag_24", "lag_168") if pd.notna(row[name])}
    return min(options.items(), key=lambda item: abs(item[1] - row["actual"]))


def concrete_miss(pred: pd.DataFrame, counts: pd.Series) -> tuple[dict, str]:
    """Explain the worst under-forecast using only hours that had closed when it was issued."""
    row = largest_underpredictions(pred, 1).iloc[0]
    stamp = pd.Timestamp(row["timestamp"])
    just_closed = stamp - pd.Timedelta(hours=1)
    recent = counts.loc[stamp - pd.Timedelta(hours=6) : just_closed]
    seen = ", ".join(f"{t:%H:%M}={_show(v)}" for t, v in recent.items())

    name, value = _closest_signal(row)
    gap = 100 * abs(value - row["actual"]) / row["actual"]
    if gap <= 25:
        reading = (
            f"{name} = {value:.0f} was within {gap:.0f}% of the actual count, yet the forecast "
            f"was {row['forecast']:.0f}. The model leaned on lower signals instead "
            f"(lag_168 = {_show(row['lag_168'])}, roll_mean_24 = {_show(row['roll_mean_24'])})."
        )
    else:
        reading = (
            f"No lag signal was near the actual count (closest: {name} = {value:.0f}, "
            f"{gap:.0f}% away), so nothing the model saw hinted at it."
        )
    summary = {
        "timestamp": str(stamp),
        "actual": float(row["actual"]),
        "forecast": float(row["forecast"]),
        "error": float(row["error_model"]),
    }
    text = (
        "## Largest under-forecast\n\n"
        f"Target hour {stamp:%A %Y-%m-%d %H:%M}: forecast {row['forecast']:.0f}, actual "
        f"{row['actual']:.0f}, signed error {row['error_model']:.0f} rentals per hour. "
        f"Last week's value was {_show(row['baseline_week'])}.\n\n"
        f"Known when the forecast was issued (hour {just_closed:%H:%M} had just closed):\n\n"
        f"- the six closed hours before the target: {seen}\n"
        f"- lag_24 = {_show(row['lag_24'])}, lag_168 = {_show(row['lag_168'])}, "
        f"roll_mean_24 = {_show(row['roll_mean_24'])}\n"
        f"- calendar: {stamp:%A}, hour {stamp.hour}\n\n"
        f"Not known: the count at {stamp:%H:%M}, and weather or events during that hour.\n\n"
        f"{reading}\n"
    )
    return summary, text


def worst_week(pred: pd.DataFrame, features: pd.DataFrame) -> tuple[dict, str]:
    """Find the test week with the highest model MAE and describe it with numbers."""
    scored = pred[pred["scored"]].copy()
    first = pd.Timestamp(pred["timestamp"].min())
    scored["week"] = ((scored["timestamp"] - first) // pd.Timedelta(weeks=1)).astype(int)
    weekly = scored.groupby("week").agg(
        n=("actual", "size"),
        model_mae=("error_model", _mae),
        baseline_mae=("error_baseline", _mae),
        model_bias=("error_model", "mean"),
        mean_actual=("actual", "mean"),
        mean_last_week=("baseline_week", "mean"),
    )
    week = int(weekly["model_mae"].idxmax())
    row = weekly.loc[week]
    start = first + pd.Timedelta(weeks=week)
    end = start + pd.Timedelta(weeks=1) - pd.Timedelta(hours=1)
    before = slice(start - pd.Timedelta(weeks=1), start - pd.Timedelta(hours=1))
    holidays_now = features.loc[start:end, "is_holiday"].sum() / 24
    holidays_before = features.loc[before, "is_holiday"].sum() / 24
    change = 100 * (row["mean_actual"] / row["mean_last_week"] - 1)

    days = scored[scored["week"] == week].copy()
    days["day"] = days["timestamp"].dt.strftime("%a %m-%d")
    daily = days.groupby("day", sort=False).agg(
        model_mae=("error_model", _mae),
        baseline_mae=("error_baseline", _mae),
        mean_actual=("actual", "mean"),
        mean_last_week=("baseline_week", "mean"),
    )

    weekly_rows = []
    for number, r in weekly.iterrows():
        label = (first + pd.Timedelta(weeks=int(number))).strftime("%Y-%m-%d")
        mark = " **<- worst**" if number == week else ""
        weekly_rows.append(
            [
                label,
                str(int(r["n"])),
                f"{r['model_mae']:.1f}",
                f"{r['baseline_mae']:.1f}",
                f"{r['model_bias']:+.1f}{mark}",
            ]
        )
    day_rows = [
        [
            name,
            f"{r['model_mae']:.1f}",
            f"{r['baseline_mae']:.1f}",
            f"{r['mean_actual']:.1f}",
            f"{r['mean_last_week']:.1f}",
        ]
        for name, r in daily.iterrows()
    ]

    summary = {
        "week_start": str(start),
        "model_mae": float(row["model_mae"]),
        "baseline_mae": float(row["baseline_mae"]),
        "model_bias": float(row["model_bias"]),
        "demand_change_vs_last_week_pct": float(change),
    }
    text = (
        "## Weekly errors (rentals per hour)\n\n"
        + md_table(["week starting", "scored hours", "model MAE", "last-week MAE", "model bias"],
                   weekly_rows)
        + f"\n\n## Worst week: starting {start:%A %Y-%m-%d}\n\n"
        f"- model MAE {row['model_mae']:.1f} against last-week MAE {row['baseline_mae']:.1f}; "
        f"mean signed model error {row['model_bias']:+.1f} (positive = over-forecast)\n"
        f"- mean demand {row['mean_actual']:.1f} against {row['mean_last_week']:.1f} in the week "
        f"the baseline copies ({change:+.0f}%)\n"
        f"- holiday days: {holidays_now:.0f} this week, {holidays_before:.0f} the week before\n\n"
        + md_table(["day", "model MAE", "last-week MAE", "mean actual", "mean last-week value"],
                   day_rows)
        + "\n"
    )  # fmt: skip
    return summary, text
