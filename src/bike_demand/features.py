"""Features for forecasting total rentals in target hour t.

Contract: when the forecast is made, hour t-1 has just closed. Every feature is built
from counts at timestamps strictly before t, or from the calendar.
"""

from __future__ import annotations

import pandas as pd

from bike_demand.config import LAGS_HOURS, ROLLING_WINDOWS

LAG_COLUMNS = [f"lag_{k}" for k in LAGS_HOURS]
ROLL_COLUMNS = [f"roll_mean_{w}" for w in ROLLING_WINDOWS]
CALENDAR_COLUMNS = ["hour", "dayofweek", "month", "is_holiday", "is_workingday"]
FEATURE_COLUMNS = LAG_COLUMNS + ROLL_COLUMNS + CALENDAR_COLUMNS

# (what is excluded, why). Shown in the feature availability table.
EXCLUDED = [
    ("instant", "row counter that encodes time order; never loaded"),
    ("temp, atemp, hum, windspeed, weathersit", "observed during hour t; no forecast is stored"),
    ("casual, registered", "components of the target cnt at hour t; never loaded"),
    ("cnt at hour t", "this is the target"),
]


def require_hourly_grid(index: pd.DatetimeIndex) -> None:
    if not (index.is_monotonic_increasing and index.is_unique):
        raise ValueError("index must be sorted and unique")
    if len(index) > 1 and not (index[1:] - index[:-1] == pd.Timedelta(hours=1)).all():
        raise ValueError("index has gaps; call to_complete_grid first")


def build_features(grid: pd.DataFrame) -> pd.DataFrame:
    """Return target plus FEATURE_COLUMNS on the complete hourly grid."""
    index = grid.index
    require_hourly_grid(index)
    counts = grid["cnt"].astype(float)
    features = pd.DataFrame(index=index)
    features["target"] = counts
    for k in LAGS_HOURS:
        # A join by timestamp: a missing source hour gives NaN, never a neighbouring row.
        features[f"lag_{k}"] = counts.reindex(index - pd.Timedelta(hours=k)).to_numpy()
    closed = counts.shift(1)  # on a complete grid one row is exactly one clock hour
    for w in ROLLING_WINDOWS:
        # Half the window must be observed, otherwise the mean is left missing.
        features[f"roll_mean_{w}"] = closed.rolling(w, min_periods=w // 2).mean()
    features["hour"] = index.hour
    features["dayofweek"] = index.day_of_week
    features["month"] = index.month
    features["is_holiday"] = grid["holiday"].to_numpy()
    features["is_workingday"] = grid["workingday"].to_numpy()
    return features


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def availability_table() -> str:
    lag_rows = [
        [f"lag_{k}", f"count at t - {k} h (joined by timestamp)", f"t - {k} h", "closed before t"]
        for k in LAGS_HOURS
    ]
    roll_rows = [
        [
            f"roll_mean_{w}",
            f"mean of counts at t-{w} h ... t-1 h (at least {w // 2} observed)",
            "t - 1 h",
            "built from closed hours only",
        ]
        for w in ROLLING_WINDOWS
    ]
    cal_rows = [
        [name, "from the timestamp or the day-level calendar flag", "known in advance", "calendar"]
        for name in CALENDAR_COLUMNS
    ]
    included = md_table(
        ["feature", "definition", "newest source hour", "why it is available at forecast time"],
        lag_rows + roll_rows + cal_rows,
    )
    excluded = md_table(["excluded", "reason"], [[a, b] for a, b in EXCLUDED])
    return f"### Included features\n\n{included}\n\n### Excluded on purpose\n\n{excluded}\n"


def worked_example(grid: pd.DataFrame, features: pd.DataFrame, target_time: pd.Timestamp) -> str:
    """Spell out where every feature of one row came from."""
    row = features.loc[target_time]
    counts = grid["cnt"]

    def source(hours_back: int) -> str:
        stamp = target_time - pd.Timedelta(hours=hours_back)
        value = counts.get(stamp)
        shown = "missing" if pd.isna(value) else f"{value:.0f}"
        return f"{stamp:%Y-%m-%d %H:%M} -> {shown}"

    def show(value: float) -> str:
        return "missing" if pd.isna(value) else f"{value:.1f}"

    lines = [
        f"Target hour t = {target_time:%A %Y-%m-%d %H:%M}. Forecast issued once hour t-1 closed.",
        "",
        f"- target (hidden from every feature): {show(row['target'])}",
    ]
    lines += [f"- lag_{k} = count at {source(k)}" for k in LAGS_HOURS]
    for w in ROLLING_WINDOWS:
        first = target_time - pd.Timedelta(hours=w)
        last = target_time - pd.Timedelta(hours=1)
        lines.append(
            f"- roll_mean_{w} = {show(row[f'roll_mean_{w}'])}"
            f" (mean of {first:%m-%d %H:%M} .. {last:%m-%d %H:%M})"
        )
    lines.append(
        f"- calendar: hour={int(row['hour'])}, dayofweek={int(row['dayofweek'])} (0 = Monday), "
        f"month={int(row['month'])}, is_holiday={int(row['is_holiday'])}, "
        f"is_workingday={int(row['is_workingday'])}"
    )
    return "\n".join(lines) + "\n"
