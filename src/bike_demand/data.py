"""Download, read and validate the UCI hourly file; build the complete hourly grid."""

from __future__ import annotations

import hashlib
import shutil
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

SOURCE_URL = "https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip"
CITATION = (
    "Fanaee-T, H. (2013). Bike Sharing [Dataset]. UCI Machine Learning Repository. "
    "https://doi.org/10.24432/C5W894 (licence: CC BY 4.0)"
)
CSV_NAME = "hour.csv"
# Only these columns are read. instant, casual, registered and same-hour weather are
# never loaded, so they cannot reach a feature by accident.
USE_COLUMNS = ["dteday", "hr", "holiday", "workingday", "cnt"]


class DataError(ValueError):
    """The input file breaks a rule the pipeline relies on."""


class DownloadError(RuntimeError):
    """The archive could not be fetched or did not contain hour.csv."""


@dataclass(frozen=True)
class Provenance:
    file_name: str
    sha256: str
    rows: int
    first_timestamp: str
    last_timestamp: str
    grid_hours: int
    missing_hours: int

    def as_dict(self) -> dict:
        return asdict(self)


def sha256_of(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download_hour_csv(
    url: str = SOURCE_URL,
    cache_dir: str | Path = "data/raw",
    timeout: float = 30.0,
    attempts: int = 3,
    force: bool = False,
) -> Path:
    """Fetch the archive once, keep it in the cache, and extract only hour.csv.

    `timeout` applies to each socket operation, not to the whole transfer.
    """
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    csv_path = cache / CSV_NAME
    zip_path = cache / "bike-sharing-dataset.zip"
    if csv_path.exists() and not force:
        return csv_path
    if force or not zip_path.exists():
        _fetch(url, zip_path, timeout, attempts)
    with zipfile.ZipFile(zip_path) as archive:
        member = next((n for n in archive.namelist() if n.endswith(CSV_NAME)), None)
        if member is None:
            raise DownloadError(f"{CSV_NAME} not found inside {zip_path.name}")
        csv_path.write_bytes(archive.read(member))
    return csv_path


def _fetch(url: str, target: Path, timeout: float, attempts: int) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "bike-demand/0.1"})
    partial = target.with_suffix(".part")
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                with partial.open("wb") as out:
                    shutil.copyfileobj(response, out)
            partial.replace(target)  # only a complete download ever gets the final name
            return
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = error
            if attempt < attempts:
                time.sleep(attempt)
    raise DownloadError(
        f"Could not download {url} after {attempts} attempts ({last_error}). "
        "Download the zip in a browser and pass the extracted file with --csv."
    )


def reconstruct_timestamps(raw: pd.DataFrame) -> pd.Series:
    """Build the hour-start timestamp from dteday and hr, rejecting invalid hours."""
    hour = pd.to_numeric(raw["hr"], errors="coerce")
    if hour.isna().any() or ((hour < 0) | (hour > 23) | (hour % 1 != 0)).any():
        raise DataError("hr must be an integer from 0 to 23")
    day = pd.to_datetime(raw["dteday"], errors="coerce", format="%Y-%m-%d")
    if day.isna().any():
        raise DataError("dteday must be formatted YYYY-MM-DD")
    return day + pd.to_timedelta(hour.astype(int), unit="h")


def clean_hourly(raw: pd.DataFrame) -> pd.DataFrame:
    """Validate rows and return a timestamp-indexed frame with only the used columns."""
    missing_columns = [c for c in USE_COLUMNS if c not in raw.columns]
    if missing_columns:
        raise DataError(f"missing columns: {missing_columns}")
    stamps = reconstruct_timestamps(raw)
    count = pd.to_numeric(raw["cnt"], errors="coerce")
    if count.isna().any():
        raise DataError("cnt must be numeric with no blanks")
    if (count < 0).any():
        raise DataError(f"negative counts found in {int((count < 0).sum())} rows")
    if stamps.duplicated().any():
        raise DataError(f"duplicate timestamps found: {int(stamps.duplicated().sum())} rows")
    frame = pd.DataFrame(
        {
            "cnt": count.astype(float).to_numpy(),
            "holiday": pd.to_numeric(raw["holiday"]).astype(int).to_numpy(),
            "workingday": pd.to_numeric(raw["workingday"]).astype(int).to_numpy(),
        },
        index=pd.DatetimeIndex(stamps, name="timestamp"),
    )
    return frame.sort_index()


def to_complete_grid(frame: pd.DataFrame) -> pd.DataFrame:
    """Reindex to every clock hour. Missing hours keep cnt = NaN (never filled)."""
    index = pd.date_range(frame.index.min(), frame.index.max(), freq="h", name="timestamp")
    grid = frame.reindex(index)
    grid["observed"] = grid["cnt"].notna()
    # Day-level flags are shared by all hours of a day; a fully missing day falls back to
    # the weekday rule (it cannot know about holidays, but it never carries a target).
    by_day = grid.groupby(index.normalize())[["holiday", "workingday"]].transform("max")
    weekday_rule = pd.Series((index.day_of_week < 5).astype(float), index=index)
    grid["holiday"] = by_day["holiday"].fillna(0).astype(int)
    grid["workingday"] = by_day["workingday"].fillna(weekday_rule).astype(int)
    return grid


def load_hourly(csv_path: str | Path) -> tuple[pd.DataFrame, Provenance]:
    """Read hour.csv (or a compatible file) into a complete grid plus provenance facts."""
    path = Path(csv_path)
    raw = pd.read_csv(path, usecols=lambda name: name in USE_COLUMNS)
    grid = to_complete_grid(clean_hourly(raw))
    provenance = Provenance(
        file_name=path.name,
        sha256=sha256_of(path),
        rows=len(raw),
        first_timestamp=str(grid.index[0]),
        last_timestamp=str(grid.index[-1]),
        grid_hours=len(grid),
        missing_hours=int((~grid["observed"]).sum()),
    )
    return grid, provenance
