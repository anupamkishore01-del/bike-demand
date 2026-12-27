"""Time-based splits: the last full weeks are the test set; expanding windows select models."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from bike_demand.config import SplitSettings


@dataclass(frozen=True)
class Fold:
    train_end: pd.Timestamp  # training targets are strictly before this
    val_start: pd.Timestamp
    val_end: pd.Timestamp  # exclusive


@dataclass(frozen=True)
class Split:
    first_timestamp: pd.Timestamp
    test_start: pd.Timestamp
    test_end: pd.Timestamp  # exclusive
    folds: tuple[Fold, ...]

    def as_dict(self) -> dict:
        return {
            "first_timestamp": str(self.first_timestamp),
            "train_end_exclusive": str(self.test_start),
            "test_start": str(self.test_start),
            "test_end_exclusive": str(self.test_end),
            "folds": [
                {
                    "train_end_exclusive": str(f.train_end),
                    "val_start": str(f.val_start),
                    "val_end_exclusive": str(f.val_end),
                }
                for f in self.folds
            ],
        }

    def train_mask(self, index: pd.DatetimeIndex) -> pd.Series:
        return pd.Series(index < self.test_start, index=index)

    def test_mask(self, index: pd.DatetimeIndex) -> pd.Series:
        return pd.Series((index >= self.test_start) & (index < self.test_end), index=index)


def make_split(index: pd.DatetimeIndex, settings: SplitSettings | None = None) -> Split:
    settings = settings or SplitSettings()
    last = index.max()
    # Only complete days count, so a file that stops mid-day loses that partial day.
    end = last.normalize() + pd.Timedelta(days=1) if last.hour == 23 else last.normalize()
    test_start = end - pd.Timedelta(weeks=settings.test_weeks)
    val_length = pd.Timedelta(weeks=settings.val_weeks)
    folds = []
    for k in range(settings.n_folds):
        val_end = test_start - (settings.n_folds - 1 - k) * val_length
        val_start = val_end - val_length
        folds.append(Fold(train_end=val_start, val_start=val_start, val_end=val_end))
    first_train = folds[0].train_end - index.min()
    if first_train < pd.Timedelta(weeks=settings.min_train_weeks):
        raise ValueError("not enough history for the requested test and validation windows")
    return Split(index.min(), test_start, end, tuple(folds))
