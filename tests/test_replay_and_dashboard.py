from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

import bike_demand
from bike_demand import dashboard
from bike_demand.metrics import summarise
from bike_demand.replay import (
    ReplayDataError,
    describe_slice,
    load_outputs,
    slice_predictions,
    slice_summary,
)

APP = str(Path(bike_demand.__file__).with_name("dashboard.py"))


def test_slice_covers_whole_days_and_includes_missing_hours(results):
    pred, _ = load_outputs(results[0])
    view = slice_predictions(pred, pd.Timestamp("2012-07-24 15:30"), 1)
    assert len(view) == 24 and (~view["observed"]).sum() == 5  # the 5-hour test gap


def test_empty_slice_and_missing_folder_are_handled(results, tmp_path):
    pred, _ = load_outputs(results[0])
    assert slice_predictions(pred, pd.Timestamp("2011-01-01"), 3).empty
    assert describe_slice(pred.iloc[0:0]) == "No hours in this window."
    with pytest.raises(ReplayDataError, match="No results"):
        load_outputs(tmp_path)


def test_slice_numbers_come_from_the_same_summary_function(results):
    pred, _ = load_outputs(results[0])
    view = slice_predictions(pred, pd.Timestamp("2012-06-12"), 3)
    assert slice_summary(view) == summarise(view)
    assert "Model MAE" in describe_slice(view) and "missing" in describe_slice(view)


def test_chart_specs_are_valid_and_mark_missing_hours_and_cutoff(results):
    pred, metrics = load_outputs(results[0])
    cutoff = pd.Timestamp(metrics["split"]["test_start"])
    view = slice_predictions(pred, cutoff, 7)
    spec = dashboard.forecast_chart(view, cutoff).to_dict()
    marks = [layer["mark"]["type"] for layer in spec["layer"]]
    assert marks.count("rule") >= 1 and "text" in marks  # cutoff marker is inside this window
    assert dashboard.error_strip(view).to_dict()["mark"]["type"] == "bar"


def test_error_state_when_no_results_exist(tmp_path, monkeypatch):
    monkeypatch.setenv("BIKE_DEMAND_OUT", str(tmp_path))
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception
    assert app.error and "No results found" in app.error[0].value


def test_replay_screen_renders_and_reacts_to_controls(results, monkeypatch):
    monkeypatch.setenv("BIKE_DEMAND_OUT", str(results[0]))
    app = AppTest.from_file(APP, default_timeout=60).run()
    assert not app.exception and len(app.metric) == 4
    app.date_input[0].set_value(date(2012, 6, 12)).run()
    app.radio[0].set_value(7).run()
    assert not app.exception and "Text alternative" in " ".join(m.value for m in app.markdown)
