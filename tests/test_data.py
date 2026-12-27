import hashlib
import zipfile

import pandas as pd
import pytest

from bike_demand import fixture
from bike_demand.data import (
    DataError,
    DownloadError,
    clean_hourly,
    download_hour_csv,
    load_hourly,
    reconstruct_timestamps,
    to_complete_grid,
)


def raw(hours, counts=None, day="2012-03-05"):
    counts = counts or [10 + h for h in hours]
    return pd.DataFrame({"dteday": day, "hr": hours, "holiday": 0, "workingday": 1, "cnt": counts})


def test_timestamps_come_from_date_and_hour():
    stamps = reconstruct_timestamps(raw([0, 7, 23]))
    assert list(stamps) == [
        pd.Timestamp("2012-03-05 00:00"),
        pd.Timestamp("2012-03-05 07:00"),
        pd.Timestamp("2012-03-05 23:00"),
    ]


@pytest.mark.parametrize("bad_hour", [24, -1, 1.5])
def test_invalid_hours_are_rejected(bad_hour):
    with pytest.raises(DataError, match="hr"):
        clean_hourly(raw([0, bad_hour]))


def test_duplicate_rows_are_rejected():
    with pytest.raises(DataError, match="duplicate"):
        clean_hourly(raw([3, 3]))


def test_negative_counts_are_rejected():
    with pytest.raises(DataError, match="negative"):
        clean_hourly(raw([0, 1], counts=[5, -1]))


def test_missing_columns_are_rejected():
    with pytest.raises(DataError, match="missing columns"):
        clean_hourly(raw([0]).drop(columns="cnt"))


def test_grid_shows_missing_hours_and_leaves_target_missing():
    grid = to_complete_grid(clean_hourly(raw([0, 1, 3, 4])))
    assert len(grid) == 5
    gap = grid.loc["2012-03-05 02:00"]
    assert not gap["observed"] and pd.isna(gap["cnt"])
    assert grid["observed"].sum() == 4


def test_provenance_records_digest_rows_and_range(tmp_path):
    path = tmp_path / "hour.csv"
    raw([0, 1, 3]).to_csv(path, index=False)
    grid, prov = load_hourly(path)
    assert prov.sha256 == hashlib.sha256(path.read_bytes()).hexdigest()
    assert prov.rows == 3 and prov.grid_hours == 4 and prov.missing_hours == 1
    assert prov.first_timestamp == "2012-03-05 00:00:00"
    assert prov.last_timestamp == "2012-03-05 03:00:00"


def test_download_extracts_only_hour_csv_and_uses_cache(tmp_path, fixture_csv):
    archive = tmp_path / "source" / "bike+sharing+dataset.zip"
    archive.parent.mkdir()
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("Readme.txt", "docs")
        zf.writestr("day.csv", "unused")
        zf.write(fixture_csv, "hour.csv")
    cache = tmp_path / "cache"
    first = download_hour_csv(archive.as_uri(), cache, timeout=5, attempts=1)
    assert first.read_bytes() == fixture_csv.read_bytes()
    assert not (cache / "day.csv").exists()
    archive.unlink()  # a second call must not need the network at all
    assert download_hour_csv(archive.as_uri(), cache, timeout=5, attempts=1) == first


def test_download_failure_points_to_manual_option(tmp_path):
    missing = (tmp_path / "nothing.zip").as_uri()
    with pytest.raises(DownloadError, match="--csv"):
        download_hour_csv(missing, tmp_path / "cache", timeout=1, attempts=1)


def test_committed_fixture_matches_generator(tmp_path, fixture_csv):
    regenerated = fixture.write(tmp_path / "again.csv")
    pd.testing.assert_frame_equal(pd.read_csv(regenerated), pd.read_csv(fixture_csv))
