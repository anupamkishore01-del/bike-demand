# Evidence log

Each claim lists the input, the command, what was expected, what was observed, and the output file. "Fixture" means the synthetic file in `tests/fixtures/`. "Real" means the UCI `hour.csv`.

| # | Claim | Input | Command | Expected | Observed | Output file |
|---|---|---|---|---|---|---|
| T1 | Full suite passes | repo | `python -m pytest` | all pass | 50 passed with the UCI file available | console |
| T2 | Lint and format clean | repo | `ruff format --check .` and `ruff check .` | no changes or errors | "31 files already formatted", "All checks passed!" | console |
| D1 | Timestamps come from `dteday` + `hr`; invalid hours, duplicates and negatives are rejected | synthetic rows | `pytest tests/test_data.py` | each bad input raises `DataError` | passes | console |
| D2 | Missing hours appear on the grid and their target stays missing | rows 0,1,3,4 | `pytest tests/test_data.py::test_grid_shows_missing_hours_and_leaves_target_missing` | 5-hour grid, 1 gap, target NaN | passes | console |
| D3 | Fixture provenance is recorded | fixture | `python -m bike_demand run --csv tests/fixtures/synthetic_hour_fixture.csv` | digest, row count, date range, missing count | 5,291 rows; 5,376-hour grid; 85 missing; 2012-01-02 00:00 to 2012-08-12 23:00; sha256 recorded | `docs/sample-results/metrics.json` (`provenance`) |
| F1 | Lags join by timestamp, so a missing source is missing | hand-built series, one hole | `pytest tests/test_features.py::test_lags_join_by_timestamp_and_stay_missing_across_gaps` | lag at the hole is NaN, the next hour is correct | passes | console |
| F2 | Rolling means use only closed hours and skip gaps without filling | hand-built series | `pytest tests/test_features.py::test_rolling_mean_uses_only_closed_hours` | mean excludes the target hour | passes | console |
| F3 | Future counts cannot change features at an earlier cutoff | fixture; counts after row 3000 replaced with random values, hours 3010–3019 removed | `pytest tests/test_features.py::test_future_counts_cannot_change_features_at_an_earlier_cutoff` | every feature up to the cutoff is identical | passes; a later row does change (sanity check) | console |
| S1 | Test set is the last 12 full weeks | fixture | `pytest tests/test_splits.py` | 2,016 hours, ends at the last complete day | test window 2012-05-21 00:00 to 2012-08-13 00:00 (exclusive) | `metrics.json` (`split`) |
| S2 | Validation folds expand and do not overlap the test set | fixture | `pytest tests/test_splits.py::test_folds_are_ordered_expanding_and_end_at_the_cutoff` | 3 folds, ordered, last ends at the test start | validation starts 2012-02-27, 2012-03-26, 2012-04-23, each 4 weeks | `metrics.json` (`split.folds`) |
| S3 | Training and test targets are disjoint and ordered | fixture | `pytest tests/test_splits.py::test_train_and_test_targets_are_disjoint_and_ordered` | no overlap, train before test | passes | console |
| S4 | Too little history is refused | 14 weeks of hours | `pytest tests/test_splits.py::test_too_little_history_is_refused` | `ValueError` | passes | console |
| M1 | Config selection uses validation MAE only | fixture | `python -m bike_demand run ...` | one configuration chosen | `shallow` chosen. Mean validation MAE: shallow 8.65, balanced 8.69, deep 8.73. The gap is small (0.08), so treat the choice as a near tie | `selection.csv`, `metrics.json` (`selection_mean_mae`) |
| M2 | Tree model vs same hour last week, identical hours | fixture | `python -m bike_demand demo --no-ui` | scored on identical timestamps | 1,968 scored (98.7% coverage). MAE 13.50 vs 15.51 (12.9% lower); RMSE 26.59 vs 35.88 | `predictions.csv`, `metrics.json` (`test`) |
| M3 | Hand-computed error and metrics match | 3 hand-picked hours | `pytest tests/test_modeling.py::test_errors_and_metrics_match_a_hand_calculation` | errors 1, 5 and 2, -5; MAE 3.0 vs 3.5; RMSE √13 | passes | console |
| M4 | Peak vs off-peak split | fixture | `demo` | separate MAE for commute and other hours | peak 35.42 vs 37.41 (n = 336); off-peak 8.99 vs 11.00 (n = 1,632) | `metrics.json` (`test.peak`, `test.off_peak`) |
| M5 | Day-of-week breakdown keeps worse days | fixture | `demo` | every weekday reported | Friday 10.4 vs 8.9 and Saturday 7.7 vs 7.2 are worse for the model; Wednesday shows the largest gain (21.7 vs 28.9) | `day_of_week.csv` |
| M6 | Lag ablation | fixture | `demo` | each variant on the same hours | full 13.50; without lag_1 15.18; without lag_168 14.99; without lag_24 13.92; without rolling means 13.11; calendar only 13.66. Removing lag_1 or lag_168 hurts most. Removing rolling means helps slightly, which is reported as is | `ablation.csv` |
| M7 | Largest under-forecast is explained with information available at issue time | fixture | `demo` | only hours before the target cited | Tue 2012-06-19 17:00: actual 300, forecast 97, lag_24 = 266 (11% away) was ignored in favour of lag_168 = 54 | `concrete_miss.md`, `underpredictions.csv` |
| M8 | Worst week is described with numbers | fixture | `demo` | week with highest model MAE | week starting 2012-06-11: MAE 24.8 vs 31.0; bias +15.2 (over-forecast); demand −36% vs last week (storm 12–14 June) | `worst_week.md` |
| M9 | Replay metrics match the exported predictions | fixture | `pytest tests/test_pipeline.py::test_exported_metrics_are_traceable_to_the_exported_predictions` | recomputed = stored | passes | console |
| M10 | Same input gives identical predictions | fixture | `pytest tests/test_pipeline.py::test_the_same_inputs_give_byte_identical_predictions` | byte-identical file | passes | console |
| U1 | Replay screen renders; date, window and metric controls work | fixture | `pytest tests/test_replay_and_dashboard.py::test_replay_screen_renders_and_reacts_to_controls` | 4 metric cards, no exception, text alternative shown | passes | console |
| U2 | Error state when no results exist | empty folder | `pytest tests/test_replay_and_dashboard.py::test_error_state_when_no_results_exist` | error message with the command to run | passes | console |
| U3 | Empty window shows a message | a date outside the test period | `pytest tests/test_replay_and_dashboard.py` | no crash | passes | console |
| L1 | Row shift over a missing hour labels a 2-hour-old value as 1 hour old | 10-hour series, hour 06:00 missing | `python -m bike_demand leak-demo` | row shift gives 45 (the 05:00 count) at 07:00 | 45.0 | console |
| L2 | Backfill, then shift, leaks the target | same | `leak-demo` | equals the actual (80) | 80.0 = actual (leak) | console |
| L3 | Interpolate, then shift, leaks part of the target | same | `leak-demo` | halfway between 45 and 80 | 62.5 (leak) | console |
| L4 | Clock lookup on a complete grid stays honest | same | `leak-demo` | missing | missing | console |
| C1 | Command-line error handling | missing file; duplicate rows | `pytest tests/test_leak_cli_real.py::test_bad_inputs_return_nonzero_exit_codes` | exit 2 for missing file, exit 1 for bad data | passes | console |
| R1 | Hourly grid and split | UCI | python -m bike_demand compare | Last 12 weeks | 17,379 rows, 165 gaps, test from 9 Oct to 31 Dec 2012 | [Metrics](uci-results/metrics.json) |
| R2 | MAE by model | UCI | python -m bike_demand compare | Same target hours | 26.23 vs 70.47 on 1,937 hours. Without the one-hour lag, 42.97. | [Ablations](uci-results/ablation.csv) |
| P1 | Windows PowerShell setup | Windows 10/11, Python 3.12 | commands in README | environment builds and demo runs | The data comparison and test suite ran on Windows with Python 3.13.1. A clean 3.12 setup remains unverified. | none |

## Interview demonstrations

**AI / ML Intern: compare a tree model with last week's demand.** Run `python -m bike_demand demo --no-ui`, then open `outputs/demo/metrics.json` and read `test.model` and `test.baseline`. Expect MAE 13.50 vs 15.51 on the same 1,968 hours (M2). Then run `python -m pytest tests/test_features.py::test_future_counts_cannot_change_features_at_an_earlier_cutoff -q` to show that a future observation cannot change the features (F3).

**Data Science Intern: time-based split, missing-hour policy, and the effect of an ablation.** Show the split in `metrics.json` (`split`, S1 and S2). Show the missing-hour policy with the grid test (D2) and the `leak-demo` output (L1 to L4). Show the ablation in `ablation.csv` (M6): removing `lag_1` raises MAE from 13.50 to 15.18, while removing the rolling means lowers it to 13.11. Keep both results.

## Not verified

- Windows PowerShell commands (P1).
- Screenshots from a real browser. The two PNGs in `docs/images/` are rendered from the Altair charts without a browser.
