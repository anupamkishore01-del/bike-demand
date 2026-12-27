import numpy as np
import pandas as pd

from bike_demand.config import MODEL_CONFIGS
from bike_demand.features import FEATURE_COLUMNS
from bike_demand.metrics import commute_mask, summarise
from bike_demand.modeling import fit_model, make_model, predict, scoreable
from bike_demand.pipeline import prediction_frame
from bike_demand.splits import make_split


def tiny_test_frame():
    """Three hours with hand-picked numbers: targets 10, 20, 30; last week 12, 15, missing."""
    index = pd.date_range("2012-06-04 07:00", periods=3, freq="h")
    frame = pd.DataFrame(index=index, data={c: 1.0 for c in FEATURE_COLUMNS})
    frame["target"] = [10.0, 20.0, 30.0]
    frame["lag_168"] = [12.0, 15.0, np.nan]
    frame["lag_24"] = [11.0, 14.0, 29.0]
    frame["hour"] = [7, 8, 9]
    frame["is_workingday"] = 1
    return frame


def test_errors_and_metrics_match_a_hand_calculation():
    pred = prediction_frame(tiny_test_frame(), np.array([11.0, 25.0, 28.0]), ((7, 7),))
    # signed error = forecast - actual; only the first two hours can be scored
    assert pred["error_model"].iloc[:2].tolist() == [1.0, 5.0]
    assert pred["error_baseline"].iloc[:2].tolist() == [2.0, -5.0]
    assert pred[["error_model", "error_baseline"]].iloc[2].isna().all()
    summary = summarise(pred)
    assert summary["model"]["mae"] == 3.0 and summary["baseline"]["mae"] == 3.5
    assert np.isclose(summary["model"]["rmse"], np.sqrt(13))
    assert summary["model"]["bias"] == 3.0
    assert summary["n_scored"] == 2 and summary["coverage"] == 2 / 3
    assert summary["peak"]["n"] == 1 and summary["off_peak"]["n"] == 1


def test_both_forecasters_are_scored_on_identical_timestamps(results):
    out, _ = results
    pred = pd.read_csv(out / "predictions.csv")
    assert (pred["error_model"].notna() == pred["error_baseline"].notna()).all()
    assert (pred["error_model"].notna() == pred["scored"]).all()


def test_missing_last_week_falls_back_for_display_but_not_for_scoring():
    pred = prediction_frame(tiny_test_frame(), np.array([11.0, 25.0, 28.0]), ((7, 7),))
    assert pred["baseline_source"].tolist() == ["lag_168", "lag_168", "lag_24"]
    assert pred["baseline_fallback"].iloc[2] == 29.0
    assert not pred["scored"].iloc[2]


def test_commute_windows_are_a_real_setting():
    hours, workday = np.arange(24), np.ones(24, dtype=int)
    default = commute_mask(hours, workday, ((7, 9), (16, 18)))
    shifted = commute_mask(hours, workday, ((6, 8), (17, 19)))
    assert default.sum() == 6 and shifted.sum() == 6 and (default != shifted).any()
    assert not commute_mask(hours, np.zeros(24, dtype=int)).any()  # weekends never count


def test_preprocessing_is_fitted_on_training_rows_only(features):
    split = make_split(features.index)
    rows = split.train_mask(features.index)
    model = fit_model(features, MODEL_CONFIGS["shallow"], rows)
    trained = features.loc[rows & features["target"].notna(), FEATURE_COLUMNS]
    stats = model.named_steps["impute"].statistics_
    assert np.allclose(stats, trained.median().to_numpy())
    assert not np.allclose(stats, features[FEATURE_COLUMNS].median().to_numpy())


def test_no_internal_validation_split_and_fixed_seed(features):
    assert make_model(MODEL_CONFIGS["deep"]).named_steps["tree"].early_stopping is False
    split = make_split(features.index)
    rows = split.train_mask(features.index)
    sample = features.loc[scoreable(features)].iloc[-200:]
    first = predict(fit_model(features, MODEL_CONFIGS["balanced"], rows), sample)
    second = predict(fit_model(features, MODEL_CONFIGS["balanced"], rows), sample)
    assert np.array_equal(first, second)


def test_configured_commute_windows_are_valid_hours():
    from bike_demand.config import COMMUTE_WINDOWS

    assert COMMUTE_WINDOWS and all(0 <= first <= last <= 23 for first, last in COMMUTE_WINDOWS)
