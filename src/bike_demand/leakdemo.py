"""Show how a one-row shift misbehaves when an hourly record is missing."""

from __future__ import annotations

import pandas as pd


def demonstrate() -> pd.DataFrame:
    """Tiny series with hour 6 missing; build lag_1 four different ways for target hour 7."""
    counts = pd.Series(
        [10, 12, 15, 20, 30, 45, 60, 80, 70, 50],
        index=pd.date_range("2012-06-01 00:00", periods=10, freq="h"),
        name="cnt",
    ).drop(pd.Timestamp("2012-06-01 06:00"))  # the record for hour 6 never arrived

    grid = counts.reindex(pd.date_range(counts.index.min(), counts.index.max(), freq="h"))
    table = pd.DataFrame({"actual": grid})
    # 1. Row shift on the table that still has the hole: the "previous row" is 2 hours back.
    naive = counts.shift(1).reindex(grid.index)
    # 2./3. Repair the hole first, then shift: the repair borrows from hour 7 itself.
    # 4. Join by timestamp on the complete grid: the hole stays a hole.
    table["row_shift"] = naive
    table["backfill_then_shift"] = grid.bfill().shift(1)
    table["interpolate_then_shift"] = grid.interpolate().shift(1)
    table["clock_lookup"] = grid.shift(1)
    return table


def explain(table: pd.DataFrame) -> str:
    target = pd.Timestamp("2012-06-01 07:00")
    row = table.loc[target]
    return (
        "Target hour 07:00 (actual {a:.0f}); the 06:00 record is missing.\n"
        "  lag_1 by row shift on the gapped table : {r:.1f}  <- really the 05:00 count (2 h old)\n"
        "  lag_1 after backfill, then shift       : {b:.1f}  <- equals the target: a leak\n"
        "  lag_1 after interpolate, then shift    : {i:.1f}  <- half of it is the target: a leak\n"
        "  lag_1 by clock lookup on a full grid   : {c}  <- honest: nothing was known"
    ).format(
        a=row["actual"],
        r=row["row_shift"],
        b=row["backfill_then_shift"],
        i=row["interpolate_then_shift"],
        c="missing" if pd.isna(row["clock_lookup"]) else f"{row['clock_lookup']:.1f}",
    )
