"""Scenario comparison helpers."""

from __future__ import annotations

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

    baseline_row = _select_baseline(summary_df)
    comparison = summary_df.copy().sort_values(
        by=["peak_temp_c", "time_over_critical_s", "warning_events"],
        ascending=[False, False, False],
    ).reset_index(drop=True)
    comparison["delta_peak_temp_c"] = comparison["peak_temp_c"] - float(baseline_row["peak_temp_c"])
    comparison["delta_min_flow_rate_kg_s"] = comparison["min_flow_rate_kg_s"] - float(
        baseline_row["min_flow_rate_kg_s"]
    )
    comparison["risk_rank"] = range(1, len(comparison) + 1)

    worst_case = comparison.sort_values(
        by=["safety_margin_c", "time_over_critical_s", "warning_events"],
        ascending=[True, False, False],
    ).iloc[0]

    aggregate = {
        "baseline": baseline_row.to_dict(),
        "worst_case": worst_case.to_dict(),
        "run_count": int(len(comparison)),
        "critical_run_count": int((comparison["critical_events"] > 0).sum()),
        "warning_run_count": int((comparison["warning_events"] > 0).sum()),
    }
    return comparison, aggregate


def _select_baseline(summary_df: pd.DataFrame) -> pd.Series:
    baseline_matches = summary_df[summary_df["scenario_name"].str.contains("baseline", case=False, na=False)]
    if not baseline_matches.empty:
        return baseline_matches.iloc[0]
    return summary_df.sort_values(by="scenario_name").iloc[0]
