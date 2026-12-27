from pathlib import Path

import pytest

from bike_demand.data import load_hourly
from bike_demand.features import build_features
from bike_demand.pipeline import run_pipeline

FIXTURE = Path(__file__).parent / "fixtures" / "synthetic_hour_fixture.csv"


@pytest.fixture(scope="session")
def fixture_csv():
    return FIXTURE


@pytest.fixture(scope="session")
def grid():
    return load_hourly(FIXTURE)[0]


@pytest.fixture(scope="session")
def features(grid):
    return build_features(grid)


@pytest.fixture(scope="session")
def results(tmp_path_factory):
    """One full pipeline run on the synthetic fixture, shared by several test modules."""
    out = tmp_path_factory.mktemp("results")
    return out, run_pipeline(FIXTURE, out, "SYNTHETIC FIXTURE")
