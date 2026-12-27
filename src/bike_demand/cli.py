"""Command line entry point: download, run, compare, demo, dashboard, leak-demo, fixture."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from bike_demand import fixture, leakdemo
from bike_demand.data import CITATION, DataError, DownloadError, download_hour_csv
from bike_demand.pipeline import run_pipeline

FIXTURE_LABEL = "SYNTHETIC FIXTURE (generated, not real data)"
REAL_LABEL = "UCI Bike Sharing hour.csv (Fanaee-T, 2013)"
THEME_FLAGS = [
    "--theme.base=dark",
    "--theme.primaryColor=#22d3ee",
    "--theme.backgroundColor=#0b1020",
    "--theme.secondaryBackgroundColor=#121a30",
    "--theme.textColor=#e6edf7",
    "--browser.gatherUsageStats=false",
]


def _cache_dir() -> str:
    return os.environ.get("BIKE_DEMAND_CACHE_DIR", "data/raw")


def _timeout() -> float:
    return float(os.environ.get("BIKE_DEMAND_TIMEOUT", "30"))


def headline(metrics: dict) -> str:
    test = metrics["test"]
    verdict = "beats" if test["model_beats_baseline"] else "does NOT beat"
    return (
        f"[{metrics['label']}]\n"
        f"chosen config: {metrics['model']['chosen']}; test {metrics['split']['test_start']} -> "
        f"{metrics['split']['test_end_exclusive']}\n"
        f"scored hours: {test['n_scored']} (coverage {100 * test['coverage']:.1f}% of observed)\n"
        f"MAE rentals/h  model {test['model']['mae']:.2f}  last week {test['baseline']['mae']:.2f}"
        f"  -> model {verdict} last week (MAE improvement {test['mae_improvement_pct']:+.1f}%)\n"
    )


def launch_dashboard(out_dir: Path) -> int:
    script = Path(__file__).with_name("dashboard.py")
    command = [sys.executable, "-m", "streamlit", "run", str(script), *THEME_FLAGS]
    env = {**os.environ, "BIKE_DEMAND_OUT": str(out_dir)}
    return subprocess.run(command, env=env, check=False).returncode


def _run(csv: Path, out: Path, label: str) -> None:
    metrics = run_pipeline(csv, out, label)
    print(headline(metrics))
    print(f"Results written to {out}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bike-demand", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    dl = sub.add_parser("download", help="download and cache hour.csv from UCI")
    dl.add_argument("--cache-dir", default=_cache_dir())
    dl.add_argument("--timeout", type=float, default=_timeout())
    dl.add_argument("--force", action="store_true")

    run = sub.add_parser("run", help="run the pipeline on a CSV (default: the cached download)")
    run.add_argument("--csv", type=Path, help="path to hour.csv")
    run.add_argument("--out", type=Path, default=Path("outputs/uci"))
    run.add_argument("--label", default=REAL_LABEL)

    cmp_ = sub.add_parser("compare", help="download (cached) then run: reproduces the comparison")
    cmp_.add_argument("--out", type=Path, default=Path("outputs/uci"))

    demo = sub.add_parser("demo", help="run on the synthetic fixture and open the dashboard")
    demo.add_argument("--out", type=Path, default=Path("outputs/demo"))
    demo.add_argument("--no-ui", action="store_true", help="skip launching Streamlit")

    dash = sub.add_parser("dashboard", help="open the replay screen on an output folder")
    dash.add_argument(
        "--out", type=Path, default=Path(os.environ.get("BIKE_DEMAND_OUT", "outputs/uci"))
    )

    sub.add_parser("leak-demo", help="show how a row shift leaks when an hour is missing")
    fx = sub.add_parser("fixture", help="regenerate the synthetic fixture CSV")
    fx.add_argument("--out", type=Path, default=Path("tests/fixtures/synthetic_hour_fixture.csv"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "download":
            path = download_hour_csv(
                cache_dir=args.cache_dir, timeout=args.timeout, force=args.force
            )
            print(f"hour.csv cached at {path}\n{CITATION}")
        elif args.command == "run":
            csv = args.csv or Path(_cache_dir()) / "hour.csv"
            if not csv.exists():
                print(
                    f"{csv} not found. Run 'bike-demand download' or pass --csv.", file=sys.stderr
                )
                return 2
            _run(csv, args.out, args.label)
        elif args.command == "compare":
            _run(
                download_hour_csv(cache_dir=_cache_dir(), timeout=_timeout()), args.out, REAL_LABEL
            )
        elif args.command == "demo":
            csv = fixture.write(args.out / "synthetic_hour_fixture.csv")
            _run(csv, args.out, FIXTURE_LABEL)
            return 0 if args.no_ui else launch_dashboard(args.out)
        elif args.command == "dashboard":
            return launch_dashboard(args.out)
        elif args.command == "leak-demo":
            table = leakdemo.demonstrate()
            print(table.round(1).to_string())
            print()
            print(leakdemo.explain(table))
        elif args.command == "fixture":
            print(f"wrote {fixture.write(args.out)}")
    except (DataError, DownloadError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0
