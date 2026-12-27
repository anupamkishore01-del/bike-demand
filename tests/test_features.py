import numpy as np
import pandas as pd
import pytest

from bike_demand.features import (
    FEATURE_COLUMNS,
    availability_table,
    build_features,
    require_hourly_grid,
    worked_example,
)


def hand_grid(hours=400, missing=(300,)):
    index = pd.date_range("2012-03-05", periods=hours, freq="h", name="timestamp")
    counts = pd.Series(np.arange(hours, dtype=float), index=index)
    counts.iloc[list(missing)] = np.nan
    return pd.DataFrame({"cnt": counts, "holiday": 0, "workingday": 1}, index=index)


def test_lags_join_by_timestamp_and_stay_missing_across_gaps():
    feats = build_features(hand_grid())
    assert pd.isna(feats["lag_1"].iloc[301])  # source hour 300 is missing
    assert feats["lag_1"].iloc[302] == 301
    assert pd.isna(feats["lag_24"].iloc[324])
    assert feats["lag_24"].iloc[325] == 301
    assert feats["lag_168"].iloc[200] == 32


def test_rolling_mean_uses_only_closed_hours():
    feats = build_features(hand_grid())
    assert feats["roll_mean_24"].iloc[100] == np.mean(np.arange(76, 100))  # excludes row 100


def test_rolling_mean_skips_missing_hours_without_filling():
    feats = build_features(hand_grid())
    expected = np.mean([h for h in range(277, 301) if h != 300])
    assert feats["roll_mean_24"].iloc[301] == expected


def test_grid_must_be_complete():
    index = pd.DatetimeIndex(["2012-03-05 00:00", "2012-03-05 02:00"])
    with pytest.raises(ValueError, match="gaps"):
        require_hourly_grid(index)


def test_forbidden_columns_never_become_features():
    forbidden = {"instant", "casual", "registered", "cnt", "temp", "atemp", "hum", "windspeed"}
    assert forbidden.isdisjoint(FEATURE_COLUMNS) and "target" not in FEATURE_COLUMNS


def test_future_counts_cannot_change_features_at_an_earlier_cutoff(grid, features):
    cutoff = grid.index[3000]
    perturbed = grid.copy()
    later = perturbed.index >= cutoff
    rng = np.random.default_rng(0)
    perturbed.loc[later, "cnt"] = rng.integers(500, 5000, later.sum()).astype(float)
    perturbed.loc[perturbed.index[3010:3020], "cnt"] = np.nan
    changed = build_features(perturbed)
    columns = [c for c in features.columns if c != "target"]
    # Row `cutoff` itself may only look at hours before it, so it is included.
    pd.testing.assert_frame_equal(features.loc[:cutoff, columns], changed.loc[:cutoff, columns])
    assert (
        not features.loc[cutoff + pd.Timedelta(hours=1), "lag_1"]
        == changed.loc[cutoff + pd.Timedelta(hours=1), "lag_1"]
    )  # sanity: the perturbation does reach later rows


def test_availability_table_lists_every_feature():
    table = availability_table()
    assert all(column in table for column in FEATURE_COLUMNS)
    assert "Excluded on purpose" in table and "casual, registered" in table


def test_worked_example_names_each_source_hour(grid, features):
    stamp = pd.Timestamp("2012-06-20 17:00")
    text = worked_example(grid, features, stamp)
    assert "2012-06-20 16:00" in text and "2012-06-19 17:00" in text and "2012-06-13 17:00" in text
    assert "hidden from every feature" in text
