"""Generate the small offline fixture used by tests and the demo.

SYNTHETIC DATA. The counts come from a seeded random process with commute humps, weekend
leisure hours, three holidays, one storm and a few missing hours. Nothing here is real
Capital Bikeshare data, and no result computed from it says anything about the real file.
The column layout copies UCI hour.csv so the same loader reads both.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HOLIDAYS = ["2012-01-16", "2012-02-20", "2012-05-28", "2012-07-04"]
STORM_DAYS = ["2012-06-12", "2012-06-13", "2012-06-14"]  # demand falls to a fifth


def generate(weeks: int = 32, start: str = "2012-01-02", seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    stamps = pd.date_range(start, periods=weeks * 7 * 24, freq="h")
    hour = stamps.hour.to_numpy()
    days = stamps.strftime("%Y-%m-%d")
    holiday = np.isin(days, HOLIDAYS).astype(int)
    workday = ((stamps.day_of_week < 5) & (holiday == 0)).astype(int)

    commute = 150 * np.exp(-((hour - 8) ** 2) / 2) + 190 * np.exp(-((hour - 17.5) ** 2) / 3)
    leisure = 100 * np.exp(-((hour - 14) ** 2) / 8)
    growth = 1 + 0.6 * np.arange(len(stamps)) / len(stamps)
    mean = (8 + np.where(workday == 1, commute, leisure) + 12 * (hour >= 6)) * growth
    storm = np.isin(days, STORM_DAYS)
    mean = np.where(storm, mean * 0.2, mean)
    count = rng.poisson(mean)

    season_wave = np.sin((stamps.day_of_year.to_numpy() - 80) / 366 * 2 * np.pi)
    casual = rng.binomial(count, 0.2)
    frame = pd.DataFrame(
        {
            "instant": np.arange(1, len(stamps) + 1),
            "dteday": days,
            "season": (stamps.month.to_numpy() % 12) // 3 + 1,
            "yr": stamps.year.to_numpy() - 2011,
            "mnth": stamps.month.to_numpy(),
            "hr": hour,
            "holiday": holiday,
            "weekday": (stamps.day_of_week.to_numpy() + 1) % 7,
            "workingday": workday,
            "weathersit": np.where(storm, 3, 1),
            "temp": np.round(0.5 + 0.35 * season_wave, 2),
            "atemp": np.round(0.5 + 0.33 * season_wave, 2),
            "hum": np.round(rng.uniform(0.3, 0.9, len(stamps)), 2),
            "windspeed": np.round(rng.uniform(0.0, 0.4, len(stamps)), 2),
            "casual": casual,
            "registered": count - casual,
            "cnt": count,
        }
    )
    drop = rng.random(len(frame)) < 0.01  # scattered single missing hours
    drop |= (stamps >= "2012-02-10 12:00") & (stamps < "2012-02-11 18:00")  # 30 h gap in training
    drop |= (stamps >= "2012-07-24 06:00") & (stamps < "2012-07-24 11:00")  # 5 h gap in testing
    return frame.loc[~drop].reset_index(drop=True)


def write(path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    generate().to_csv(target, index=False, lineterminator="\n")
    return target
