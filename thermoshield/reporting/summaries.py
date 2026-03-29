"""Human-readable terminal and markdown summary helpers."""

from __future__ import annotations

from typing import Any


def format_run_summary(summary: dict[str, Any]) -> str:
    """Render a concise terminal summary for a single run."""

    faults = ", ".join(summary.get("active_faults", [])) or "none"
    recovery = (
        f"{summary['recovery_time_s']:.1f}s"
        if summary.get("recovery_time_s") is not None
        else "not recovered"
    )
    return (
        f"Scenario: {summary['scenario_name']}\n"
        f"Peak temp: {summary['peak_temp_c']:.2f} C | "
        f"Min flow: {summary['min_flow_rate_kg_s']:.2f} kg/s | "
        f"Safety margin: {summary['safety_margin_c']:.2f} C\n"
        f"Warnings: {summary['warning_events']} | Criticals: {summary['critical_events']} | "
        f"Recovery: {recovery}\n"
        f"Faults: {faults}"
    )


def build_run_report_markdown(
    summary: dict[str, Any],
    anomalies: list[dict[str, Any]],
) -> str:
    """Build a markdown report for a single run."""

    anomaly_lines = [
        f"- t={event['time_s']:.1f}s [{event['severity']}] {event['kind']}: {event['message']}"
        for event in anomalies
    ]
    anomaly_block = "\n".join(anomaly_lines) if anomaly_lines else "- No warning or critical anomalies detected."
    faults = ", ".join(summary.get("active_faults", [])) or "none"
    recovery = summary.get("recovery_time_s")
    recovery_text = f"{recovery:.1f}s" if recovery is not None else "not recovered"

    return (
        f"# ThermoShield Run Report\n\n"
        f"## Scenario\n\n"
        f"- Name: {summary['scenario_name']}\n"
        f"- Description: {summary['description']}\n"
        f"- Active faults: {faults}\n\n"
        f"## Key Metrics\n\n"
        f"- Peak coolant temperature: {summary['peak_temp_c']:.2f} C\n"
        f"- Minimum flow rate: {summary['min_flow_rate_kg_s']:.2f} kg/s\n"
        f"- Time over warning threshold: {summary['time_over_warning_s']:.1f} s\n"
        f"- Time over critical threshold: {summary['time_over_critical_s']:.1f} s\n"
        f"- Maximum sensor discrepancy: {summary['max_sensor_discrepancy_c']:.2f} C\n"
        f"- Stability score: {summary['stability_score']:.2f}\n"
        f"- Recovery time: {recovery_text}\n\n"
        f"## Anomalies\n\n"
        f"{anomaly_block}\n"
    )


def build_comparison_report_markdown(
    aggregate: dict[str, Any],
    top_rows: list[dict[str, Any]],
) -> str:
    """Build a markdown batch comparison summary."""

    baseline = aggregate.get("baseline")
    worst_case = aggregate.get("worst_case")
    rows = [
        f"- {row['scenario_name']}: peak {row['peak_temp_c']:.2f} C, min flow {row['min_flow_rate_kg_s']:.2f} kg/s, "
        f"safety margin {row['safety_margin_c']:.2f} C"
        for row in top_rows
    ]
    ranking = "\n".join(rows) if rows else "- No runs available."
    baseline_name = baseline["scenario_name"] if baseline else "n/a"
    worst_case_name = worst_case["scenario_name"] if worst_case else "n/a"
    return (
        f"# ThermoShield Batch Comparison\n\n"
        f"- Baseline: {baseline_name}\n"
        f"- Worst case: {worst_case_name}\n"
        f"- Run count: {aggregate.get('run_count', 0)}\n"
        f"- Runs with warnings: {aggregate.get('warning_run_count', 0)}\n"
        f"- Runs with critical events: {aggregate.get('critical_run_count', 0)}\n\n"
        f"## Ranked Scenarios\n\n"
        f"{ranking}\n"
    )
