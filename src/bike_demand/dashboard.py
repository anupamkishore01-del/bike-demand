"""Streamlit replay screen. Run: bike-demand dashboard --out <results folder>."""

from __future__ import annotations

import os

import altair as alt
import pandas as pd
import streamlit as st

from bike_demand.replay import (
    ReplayDataError,
    describe_slice,
    load_outputs,
    slice_predictions,
    slice_summary,
    status_label,
)

ACCENT, WARM, MUTED, AMBER = "#22d3ee", "#fb923c", "#8b9bbd", "#f59e0b"
CSS = """
<style>
.block-container {padding-top: 1.5rem; max-width: 1200px;}
div[data-testid="stMetric"] {background:#121a30; border:1px solid #243153;
    border-radius:12px; padding:10px 14px;}
.banner {border-radius:12px; padding:12px 16px; margin:6px 0 14px 0; border:1px solid #243153;}
.banner.good {background:#0f2a2e; border-color:#1d6b73;}
.banner.bad {background:#2e1d12; border-color:#8a4b1a;}
.chip {display:inline-block; background:#121a30; border:1px solid #243153; border-radius:999px;
    padding:2px 12px; margin:0 6px 6px 0; font-size:0.85rem; color:#c9d4ec;}
:focus-visible {outline: 2px solid #22d3ee !important; outline-offset: 2px;}
@media (max-width: 640px) {.block-container {padding: 1rem 0.7rem;}}
</style>
"""


@st.cache_data(show_spinner=False)
def _load(path: str, stamp: float):
    return load_outputs(path)  # stamp changes when files change, so the cache refreshes


def _style(chart: alt.Chart | alt.VConcatChart) -> alt.Chart | alt.VConcatChart:
    return (
        chart.configure(background="transparent")
        .configure_axis(
            labelColor=MUTED, titleColor=MUTED, gridColor="#1b2542", domainColor="#243153"
        )
        .configure_legend(labelColor="#c9d4ec", titleColor=MUTED, orient="top")
        .configure_view(stroke=None)
    )


def forecast_chart(view: pd.DataFrame, cutoff: pd.Timestamp) -> alt.Chart:
    names = {
        "actual": "Observed",
        "forecast": "Model forecast",
        "baseline_week": "Same hour last week",
    }
    long = view.melt("timestamp", list(names), "series", "rentals").assign(
        series=lambda d: d["series"].map(names)
    )
    colors = alt.Scale(domain=list(names.values()), range=["#e6edf7", ACCENT, WARM])
    dashes = alt.Scale(domain=list(names.values()), range=[[1, 0], [1, 0], [5, 4]])
    x = alt.X("timestamp:T", title=None)
    lines = (
        alt.Chart(long)
        .mark_line(invalid=None, strokeWidth=2)  # None keeps gaps open instead of bridging them
        .encode(
            x=x,
            y=alt.Y("rentals:Q", title="Rentals per hour"),
            color=alt.Color("series:N", scale=colors, title=None),
            strokeDash=alt.StrokeDash("series:N", scale=dashes, legend=None),
            tooltip=["timestamp:T", "series:N", alt.Tooltip("rentals:Q", format=".0f")],
        )
    )
    layers = [lines]
    missing = view.loc[~view["observed"], ["timestamp"]]
    if not missing.empty:
        layers.append(
            alt.Chart(missing)
            .mark_rule(color=AMBER, strokeDash=[2, 3], opacity=0.9)
            .encode(x=x, tooltip=[alt.Tooltip("timestamp:T", title="Missing hour")])
        )
    if view["timestamp"].min() <= cutoff <= view["timestamp"].max():
        marker = pd.DataFrame({"timestamp": [cutoff], "label": ["Training data cutoff"]})
        layers.append(alt.Chart(marker).mark_rule(color="#ef4444", strokeWidth=2).encode(x=x))
        layers.append(
            alt.Chart(marker).mark_text(align="left", dx=4, dy=-4, color="#ef4444", baseline="top")
            .encode(x=x, y=alt.value(0), text="label:N")
        )  # fmt: skip
    return alt.layer(*layers).properties(height=300)


def error_strip(view: pd.DataFrame) -> alt.Chart:
    x = alt.X("timestamp:T", title=None)
    bars = (
        alt.Chart(view[view["scored"]])
        .mark_bar()
        .encode(
            x=x,
            y=alt.Y("error_model:Q", title="Model error (rentals/h)"),
            color=alt.condition("datum.error_model < 0", alt.value(WARM), alt.value(ACCENT)),
            tooltip=[
                "timestamp:T",
                alt.Tooltip("error_model:Q", format=".0f", title="forecast - actual"),
            ],
        )
    )
    return bars.properties(height=110)


def main() -> None:
    st.set_page_config(page_title="Bike demand replay", page_icon="🚲", layout="wide")
    st.markdown(CSS, unsafe_allow_html=True)
    st.title("Does the tree model earn its complexity?")
    st.caption("Next-hour bike rentals: boosted tree vs the same hour last week.")

    out_dir = os.environ.get("BIKE_DEMAND_OUT", "outputs/demo")
    try:
        with st.spinner("Loading predictions..."):
            path = os.path.join(out_dir, "predictions.csv")
            pred, metrics = _load(out_dir, os.path.getmtime(path) if os.path.exists(path) else 0.0)
    except ReplayDataError as error:
        st.error(str(error))
        st.code("bike-demand demo --no-ui   # or: bike-demand compare", language="bash")
        st.stop()

    cutoff = pd.Timestamp(metrics["split"]["test_start"])
    prov = metrics["provenance"]
    st.markdown(
        f'<span class="chip">Source: {metrics["label"]}</span>'
        f'<span class="chip">Training data cutoff: {cutoff:%Y-%m-%d %H:%M}</span>'
        f'<span class="chip">Last observed hour: {prov["last_timestamp"]}</span>'
        f'<span class="chip">Chosen model: {metrics["model"]["chosen"]}</span>',
        unsafe_allow_html=True,
    )

    total = metrics["test"]
    if total["model_beats_baseline"]:
        verdict = (
            f"The tree model lowers MAE by {total['mae_improvement_pct']:.1f}% versus last week"
        )
        css = "good"
    else:
        worse = -total["mae_improvement_pct"]
        verdict = f"The tree model does NOT beat last week (model MAE is {worse:.1f}% higher)"
        css = "bad"
    st.markdown(
        f'<div class="banner {css}"><b>{verdict}</b> on {total["n_scored"]} identical hours '
        f"(coverage {100 * total['coverage']:.1f}% of observed test hours).</div>",
        unsafe_allow_html=True,
    )

    first, last = pred["timestamp"].min().date(), pred["timestamp"].max().date()
    default = pd.Timestamp(metrics["highlights"]["largest_underprediction"]["timestamp"]).date()
    c1, c2 = st.columns([2, 3])
    day = c1.date_input("Replay date", value=default, min_value=first, max_value=last)
    span = c2.radio(
        "Window", [1, 3, 7], horizontal=True, format_func=lambda d: f"{d} day{'s' * (d > 1)}"
    )
    view = slice_predictions(pred, pd.Timestamp(day), span)

    if view.empty:
        st.info("No hours in this window. Pick a date inside the test period.")
        st.stop()

    summary = slice_summary(view)
    cols = st.columns(4)
    if summary["n_scored"]:
        cols[0].metric("Model MAE (rentals/h)", f"{summary['model']['mae']:.1f}")
        cols[1].metric("Last-week MAE (rentals/h)", f"{summary['baseline']['mae']:.1f}")
        cols[2].metric("Scored hours", summary["n_scored"])
        cols[3].metric("Missing hours", summary["n_missing_hours"])
    else:
        st.warning("None of these hours can be scored against last week.")

    st.altair_chart(_style(forecast_chart(view, cutoff)), width="stretch")
    st.caption("Amber dotted lines mark hours missing from the source data. Gaps in the dashed "
               "line mean no value from the same hour last week.")  # fmt: skip
    st.altair_chart(_style(error_strip(view)), width="stretch")
    st.caption("Error strip: orange = under-forecast, cyan = over-forecast (forecast - actual).")
    st.markdown(f"**Text alternative.** {describe_slice(view)}")

    table = view.assign(status=view.apply(status_label, axis=1))[
        [
            "timestamp",
            "actual",
            "forecast",
            "baseline_week",
            "error_model",
            "error_baseline",
            "status",
        ]
    ]
    st.dataframe(
        table,
        hide_index=True,
        width="stretch",
        column_config={
            "timestamp": st.column_config.DatetimeColumn(
                "Hour starting", format="ddd DD MMM HH:mm"
            ),
            "actual": st.column_config.NumberColumn("Observed (rentals/h)", format="%.0f"),
            "forecast": st.column_config.NumberColumn("Model (rentals/h)", format="%.1f"),
            "baseline_week": st.column_config.NumberColumn("Last week (rentals/h)", format="%.0f"),
            "error_model": st.column_config.NumberColumn("Model error", format="%.1f"),
            "error_baseline": st.column_config.NumberColumn("Last-week error", format="%.0f"),
            "status": "Status",
        },
    )
    st.download_button(
        "Download this slice (CSV)",
        view.to_csv(index=False).encode("utf-8"),
        file_name=f"bike_demand_{day}_{span}d.csv",
        mime="text/csv",
    )


if __name__ == "__main__":  # Streamlit runs the script as __main__; imports stay inert
    main()
