"""Scenario comparison helpers."""

from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd

from thermoshield.analysis.metrics import aggregate_batch_summaries, load_run_summary
from thermoshield.utils.io import collect_run_dirs


def load_batch_summaries(input_dir: str | Path) -> pd.DataFrame:
    """Load all run summaries found below a batch directory."""

    run_dirs = collect_run_dirs(input_dir)
    summaries = [load_run_summary(run_dir) for run_dir in run_dirs]
    return aggregate_batch_summaries(summaries)


def compare_summaries(summary_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Compute a batch comparison dataframe and aggregate conclusions."""

    if summary_df.empty:
        return summary_df, {"worst_case": None, "baseline": None}

    comparison = _normalize_comparison_frame(summary_df.copy())
    baseline_row = _select_baseline(comparison)
    comparison["delta_peak_temp_c"] = comparison["peak_temp_c"] - float(baseline_row["peak_temp_c"])
    comparison["delta_min_flow_rate_kg_s"] = comparison["min_flow_rate_kg_s"] - float(
        baseline_row["min_flow_rate_kg_s"]
    )
    comparison["delta_safety_margin_c"] = comparison["safety_margin_c"] - float(baseline_row["safety_margin_c"])
    comparison["delta_time_over_warning_s"] = comparison["time_over_warning_s"] - float(
        baseline_row["time_over_warning_s"]
    )
    comparison["delta_time_over_critical_s"] = comparison["time_over_critical_s"] - float(
        baseline_row["time_over_critical_s"]
    )
    comparison["delta_warning_events"] = comparison["warning_events"] - int(baseline_row["warning_events"])
    comparison["risk_score"] = _compute_risk_score(comparison)
    comparison = comparison.sort_values(
        by=["risk_score", "peak_temp_c", "time_over_critical_s", "warning_events"],
        ascending=[False, False, False, False],
    ).reset_index(drop=True)
    comparison["risk_rank"] = range(1, len(comparison) + 1)

    worst_case = comparison.iloc[0]
    most_common_faults = _count_faults(comparison["active_faults"])

    aggregate = {
        "baseline": baseline_row.to_dict(),
        "worst_case": worst_case.to_dict(),
        "run_count": int(len(comparison)),
        "critical_run_count": int((comparison["critical_events"] > 0).sum()),
        "warning_run_count": int((comparison["warning_events"] > 0).sum()),
        "recovered_run_count": int(comparison["recovered"].fillna(False).sum()),
        "peak_temp_mean_c": round(float(comparison["peak_temp_c"].mean()), 3),
        "peak_temp_p95_c": round(float(comparison["peak_temp_c"].quantile(0.95)), 3),
        "min_flow_mean_kg_s": round(float(comparison["min_flow_rate_kg_s"].mean()), 3),
        "min_flow_p05_kg_s": round(float(comparison["min_flow_rate_kg_s"].quantile(0.05)), 3),
        "safety_margin_mean_c": round(float(comparison["safety_margin_c"].mean()), 3),
        "safety_margin_min_c": round(float(comparison["safety_margin_c"].min()), 3),
        "largest_peak_delta_c": round(float(comparison["delta_peak_temp_c"].max()), 3),
        "largest_flow_drop_kg_s": round(float((-comparison["delta_min_flow_rate_kg_s"]).max()), 3),
        "longest_warning_exposure_s": round(float(comparison["time_over_warning_s"].max()), 3),
        "most_common_faults": most_common_faults,
        "top_risk_runs": comparison.head(5).to_dict(orient="records"),
    }
    return comparison, aggregate


def _select_baseline(summary_df: pd.DataFrame) -> pd.Series:
    baseline_matches = summary_df[summary_df["scenario_name"].str.contains("baseline", case=False, na=False)]
    if not baseline_matches.empty:
        return baseline_matches.iloc[0]
    return summary_df.sort_values(by="scenario_name").iloc[0]


def _normalize_comparison_frame(summary_df: pd.DataFrame) -> pd.DataFrame:
    scalar_defaults: dict[str, Any] = {
        "time_over_warning_s": 0.0,
        "time_over_critical_s": 0.0,
        "warning_events": 0,
        "critical_events": 0,
        "recovered": False,
    }
    for column, default in scalar_defaults.items():
        if column not in summary_df.columns:
            summary_df[column] = default
        else:
            summary_df[column] = summary_df[column].fillna(default)

    if "active_faults" not in summary_df.columns:
        summary_df["active_faults"] = [[] for _ in range(len(summary_df))]
    else:
        summary_df["active_faults"] = summary_df["active_faults"].apply(
            lambda value: [] if value is None else value
        )
    return summary_df


def _count_faults(active_faults: pd.Series) -> list[dict[str, Any]]:
    counter: Counter[str] = Counter()
    for faults in active_faults:
        if isinstance(faults, list):
            counter.update(str(fault) for fault in faults if fault)
        elif isinstance(faults, str):
            counter.update(fault for fault in faults.split(",") if fault)
    return [{"fault": fault, "count": count} for fault, count in counter.most_common(5)]


def _compute_risk_score(comparison: pd.DataFrame) -> pd.Series:
    negative_safety_margin = (-comparison["safety_margin_c"]).clip(lower=0.0)
    worsening_flow = (-comparison["delta_min_flow_rate_kg_s"]).clip(lower=0.0)
    worsening_temp = comparison["delta_peak_temp_c"].clip(lower=0.0)
    return (
        comparison["critical_events"] * 100.0
        + comparison["warning_events"] * 20.0
        + comparison["time_over_critical_s"] * 1.5
        + comparison["time_over_warning_s"] * 0.2
        + negative_safety_margin * 25.0
        + worsening_flow * 10.0
        + worsening_temp * 5.0
    ).round(3)
