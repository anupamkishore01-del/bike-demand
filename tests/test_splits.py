import pandas as pd
import pytest

from bike_demand.config import SplitSettings
from bike_demand.splits import make_split


def test_test_set_is_the_last_twelve_full_weeks(features):
    split = make_split(features.index)
    assert split.test_end - split.test_start == pd.Timedelta(weeks=12)
    assert split.test_end == features.index.max() + pd.Timedelta(hours=1)


def test_folds_are_ordered_expanding_and_end_at_the_cutoff(features):
    split = make_split(features.index)
    assert len(split.folds) >= 3
    ends = [f.train_end for f in split.folds]
    assert ends == sorted(ends) and len(set(ends)) == len(ends)  # training window expands
    for fold, following in zip(split.folds, split.folds[1:], strict=False):
        assert fold.train_end <= fold.val_start < fold.val_end <= following.val_start
    assert split.folds[-1].val_end == split.test_start


def test_train_and_test_targets_are_disjoint_and_ordered(features):
    split = make_split(features.index)
    train = features.index[split.train_mask(features.index)]
    test = features.index[split.test_mask(features.index)]
    assert set(train).isdisjoint(test)
    assert train.max() < test.min()


def test_partial_last_day_is_not_part_of_the_test_set():
    index = pd.date_range("2012-01-02", "2012-08-12 11:00", freq="h")
    split = make_split(index)
    assert split.test_end == pd.Timestamp("2012-08-12 00:00")


def test_too_little_history_is_refused():
    index = pd.date_range("2012-01-02", periods=24 * 7 * 14, freq="h")
    with pytest.raises(ValueError, match="history"):
        make_split(index, SplitSettings())
