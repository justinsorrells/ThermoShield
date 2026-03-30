"""Run-level and batch-level metrics."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from thermoshield.config.models import SimulationConfig
from thermoshield.utils.io import read_json


def _severity_count(events: list[dict[str, Any]], severity: str) -> int:
    return sum(1 for event in events if event.get("severity") == severity)


def compute_run_summary(
    config: SimulationConfig,
    timeseries: pd.DataFrame,
    events: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute summary metrics for a single simulation run."""

    dt = config.time_step_s
    thresholds = config.thresholds
    peak_temp_c = float(timeseries["coolant_temp_c"].max())
    min_flow_rate_kg_s = float(timeseries["flow_rate_kg_s"].min())
    mean_flow_rate_kg_s = float(timeseries["flow_rate_kg_s"].mean())
    warning_mask = timeseries["coolant_temp_c"] >= thresholds.temperature_warning_c
    critical_mask = timeseries["coolant_temp_c"] >= thresholds.temperature_critical_c
    low_flow_mask = timeseries["flow_rate_kg_s"] <= thresholds.low_flow_warning_kg_s
    safety_margin_c = thresholds.temperature_critical_c - peak_temp_c
    recovered_events = [event for event in events if event["kind"] == "recovered"]
    active_faults = sorted({fault for faults in timeseries["active_faults"] for fault in str(faults).split(",") if fault})
    peak_temp_time_s = float(timeseries.loc[timeseries["coolant_temp_c"].idxmax(), "time_s"])

    if len(timeseries) > 1:
        trailing_gradients = (
            timeseries["coolant_temp_c"].diff().abs().fillna(0.0) / dt
        ).tail(max(1, int(round(thresholds.stable_window_s / dt))))
        stability_score = max(
            0.0,
            1.0 - float(trailing_gradients.mean()) / thresholds.stable_gradient_c_per_s,
        )
    else:
        stability_score = 1.0

    return {
        "scenario_name": config.scenario_name,
        "description": config.description,
        "duration_s": config.duration_s,
        "time_step_s": config.time_step_s,
        "peak_temp_c": peak_temp_c,
        "final_temp_c": float(timeseries["coolant_temp_c"].iloc[-1]),
        "mean_temp_c": float(timeseries["coolant_temp_c"].mean()),
        "min_flow_rate_kg_s": min_flow_rate_kg_s,
        "mean_flow_rate_kg_s": mean_flow_rate_kg_s,
        "max_sensor_discrepancy_c": float(timeseries["sensor_discrepancy_c"].max()),
        "peak_temp_time_s": peak_temp_time_s,
        "time_over_warning_s": float(warning_mask.sum() * dt),
        "time_over_critical_s": float(critical_mask.sum() * dt),
        "time_below_low_flow_s": float(low_flow_mask.sum() * dt),
        "warning_events": _severity_count(events, "warning"),
        "critical_events": _severity_count(events, "critical"),
        "info_events": _severity_count(events, "info"),
        "recovered": bool(recovered_events),
        "recovery_time_s": recovered_events[0]["time_s"] if recovered_events else None,
        "stability_score": round(stability_score, 3),
        "safety_margin_c": round(safety_margin_c, 3),
        "active_faults": active_faults,
    }


def load_run_summary(run_dir: str | Path) -> dict[str, Any]:
    """Load the summary artifact from a run directory."""

    return read_json(Path(run_dir) / "summary.json")


def aggregate_batch_summaries(run_summaries: list[dict[str, Any]]) -> pd.DataFrame:
    """Create a dataframe from run summaries."""

    dataframe = pd.DataFrame(run_summaries)
    if dataframe.empty:
        return dataframe
    return dataframe.sort_values(
        by=["peak_temp_c", "time_over_critical_s", "warning_events"],
        ascending=[False, False, False],
    ).reset_index(drop=True)
