"""Regression baseline helpers for scenario summaries."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from thermoshield.analysis.metrics import compute_run_summary
from thermoshield.config.loader import load_config
from thermoshield.simulation.engine import SimulationEngine
from thermoshield.utils.io import read_json


def load_regression_baseline(path: str | Path) -> dict[str, Any]:
    """Load a regression baseline definition."""

    return read_json(path)


def run_regression_check(path: str | Path) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run configured scenarios and compare summaries against stored expectations."""

    baseline_path = Path(path)
    payload = load_regression_baseline(baseline_path)
    default_tolerances = payload.get("default_tolerances", {})
    rows: list[dict[str, Any]] = []
    detailed_results: list[dict[str, Any]] = []

    for scenario in payload.get("scenarios", []):
        scenario_name = str(scenario["name"])
        config_path = Path(scenario["config"])
        if not config_path.is_absolute():
            config_path = baseline_path.parent / config_path

        config = load_config(config_path)
        result = SimulationEngine(config).run()
        summary = compute_run_summary(config, result.timeseries, result.event_dicts())

        comparisons: dict[str, Any] = {}
        failed_metrics: list[str] = []
        max_abs_delta = 0.0

        for metric, expected in scenario.get("expected", {}).items():
            tolerance = float(scenario.get("tolerances", {}).get(metric, default_tolerances.get(metric, 0.0)))
            actual = summary[metric]
            delta, passed = _compare_metric(actual, expected, tolerance)
            if delta is not None:
                max_abs_delta = max(max_abs_delta, abs(delta))
            comparisons[metric] = {
                "expected": expected,
                "actual": actual,
                "tolerance": tolerance,
                "delta": delta,
                "passed": passed,
            }
            if not passed:
                failed_metrics.append(metric)

        passed = not failed_metrics
        rows.append(
            {
                "scenario_name": scenario_name,
                "config": str(config_path.resolve()),
                "status": "pass" if passed else "fail",
                "metrics_checked": len(comparisons),
                "failed_metric_count": len(failed_metrics),
                "failed_metrics": ",".join(failed_metrics),
                "max_abs_delta": round(max_abs_delta, 6),
                "peak_temp_c": summary["peak_temp_c"],
                "min_flow_rate_kg_s": summary["min_flow_rate_kg_s"],
                "warning_events": summary["warning_events"],
                "critical_events": summary["critical_events"],
            }
        )
        detailed_results.append(
            {
                "scenario_name": scenario_name,
                "config": str(config_path.resolve()),
                "status": "pass" if passed else "fail",
                "comparisons": comparisons,
                "summary": summary,
            }
        )

    results_df = pd.DataFrame(rows).sort_values(by=["status", "scenario_name"]).reset_index(drop=True)
    aggregate = {
        "baseline_file": str(baseline_path.resolve()),
        "scenario_count": int(len(results_df)),
        "passed_scenarios": int((results_df["status"] == "pass").sum()) if not results_df.empty else 0,
        "failed_scenarios": int((results_df["status"] == "fail").sum()) if not results_df.empty else 0,
        "all_passed": bool(not results_df.empty and (results_df["status"] == "pass").all()),
        "results": detailed_results,
    }
    return results_df, aggregate


def _compare_metric(actual: Any, expected: Any, tolerance: float) -> tuple[float | None, bool]:
    if isinstance(actual, bool) and isinstance(expected, bool):
        return None, actual == expected
    if isinstance(actual, (int, float)) and isinstance(expected, (int, float)):
        delta = float(actual) - float(expected)
        return delta, abs(delta) <= tolerance
    return None, actual == expected
