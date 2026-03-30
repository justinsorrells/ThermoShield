"""Artifact exporters for runs and comparisons."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from thermoshield.utils.io import ensure_dir, read_json, write_json


def export_run_artifacts(
    run_dir: str | Path,
    timeseries: pd.DataFrame,
    events: list[dict[str, Any]],
    summary: dict[str, Any],
    report_markdown: str,
    manifest: dict[str, Any] | None = None,
) -> None:
    """Write all primary artifacts for a single run."""

    directory = ensure_dir(run_dir)
    timeseries.to_csv(directory / "timeseries.csv", index=False)
    write_json(directory / "events.json", events)
    write_json(directory / "summary.json", summary)
    (directory / "report.md").write_text(report_markdown)
    if manifest is not None:
        write_json(directory / "manifest.json", manifest)


def export_batch_artifacts(
    output_dir: str | Path,
    comparison_df: pd.DataFrame,
    aggregate: dict[str, Any],
    report_markdown: str,
    manifest: dict[str, Any] | None = None,
) -> None:
    """Write comparison artifacts for a batch analysis."""

    directory = ensure_dir(output_dir)
    comparison_df.to_csv(directory / "comparison.csv", index=False)
    write_json(directory / "comparison.json", aggregate)
    (directory / "comparison.md").write_text(report_markdown)
    if manifest is not None:
        write_json(directory / "manifest.json", manifest)


def export_regression_artifacts(
    output_dir: str | Path,
    results_df: pd.DataFrame,
    aggregate: dict[str, Any],
    report_markdown: str,
    manifest: dict[str, Any] | None = None,
) -> None:
    """Write regression check artifacts."""

    directory = ensure_dir(output_dir)
    results_df.to_csv(directory / "regression_results.csv", index=False)
    write_json(directory / "regression_results.json", aggregate)
    (directory / "regression_report.md").write_text(report_markdown)
    if manifest is not None:
        write_json(directory / "manifest.json", manifest)


def load_run_artifacts(run_dir: str | Path) -> tuple[pd.DataFrame, list[dict[str, Any]], dict[str, Any]]:
    """Load persisted run artifacts from disk."""

    directory = Path(run_dir)
    timeseries = pd.read_csv(directory / "timeseries.csv")
    events = read_json(directory / "events.json")
    summary = read_json(directory / "summary.json")
    return timeseries, events, summary
