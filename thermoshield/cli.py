"""Typer CLI for running ThermoShield scenarios and reports."""

from __future__ import annotations

from pathlib import Path

import typer

from thermoshield.analysis.anomaly import extract_anomalies
from thermoshield.analysis.comparison import compare_summaries, load_batch_summaries
from thermoshield.analysis.metrics import compute_run_summary
from thermoshield.config.loader import discover_configs, load_config, load_saved_config
from thermoshield.reporting.exporters import export_batch_artifacts, export_run_artifacts, load_run_artifacts
from thermoshield.reporting.plots import save_batch_plot, save_run_plots
from thermoshield.reporting.summaries import (
    build_comparison_report_markdown,
    build_run_report_markdown,
    format_run_summary,
)
from thermoshield.simulation.engine import SimulationEngine
from thermoshield.simulation.scenarios import (
    create_batch_directory,
    create_run_directory,
    expand_configurations,
    write_config_snapshot,
)
from thermoshield.utils.io import ensure_dir

app = typer.Typer(add_completion=False, no_args_is_help=True)


def _execute_run(config_path: Path, output_root: Path) -> Path:
    config = load_config(config_path)
    run_dir = create_run_directory(output_root, config.scenario_name)
    write_config_snapshot(run_dir, config)
    engine = SimulationEngine(config)
    result = engine.run()
    events = result.event_dicts()
    summary = compute_run_summary(config, result.timeseries, events)
    report = build_run_report_markdown(summary, extract_anomalies(events))
    export_run_artifacts(run_dir, result.timeseries, events, summary, report)
    save_run_plots(result.timeseries, config.thresholds, run_dir / "plots", config.scenario_name)
    typer.echo(format_run_summary(summary))
    typer.echo(f"Artifacts written to {run_dir}")
    return run_dir


@app.command("run-scenario")
def run_scenario(
    config: Path = typer.Option(..., exists=True, dir_okay=False, readable=True, help="Scenario YAML file."),
    output_dir: Path = typer.Option(Path("outputs"), help="Directory that will contain the run directory."),
) -> None:
    """Run a single scenario config."""

    _execute_run(config, ensure_dir(output_dir))


@app.command("run-batch")
def run_batch(
    config_dir: Path = typer.Option(..., exists=True, file_okay=False, readable=True, help="Config directory."),
    output_dir: Path = typer.Option(Path("outputs"), help="Directory for batch artifacts."),
    batch_name: str = typer.Option("batch-results", help="Batch folder prefix."),
) -> None:
    """Run all configs in a directory and expand any embedded sweeps."""

    batch_dir = create_batch_directory(output_dir, batch_name)
    for config_path in discover_configs(config_dir):
        config = load_config(config_path)
        expanded_configs = expand_configurations(config)
        for expanded_config in expanded_configs:
            run_dir = create_run_directory(batch_dir, expanded_config.scenario_name)
            write_config_snapshot(run_dir, expanded_config)
            engine = SimulationEngine(expanded_config)
            result = engine.run()
            events = result.event_dicts()
            summary = compute_run_summary(expanded_config, result.timeseries, events)
            report = build_run_report_markdown(summary, extract_anomalies(events))
            export_run_artifacts(run_dir, result.timeseries, events, summary, report)
            save_run_plots(
                result.timeseries,
                expanded_config.thresholds,
                run_dir / "plots",
                expanded_config.scenario_name,
            )
            typer.echo(f"Completed {expanded_config.scenario_name} -> {run_dir}")

    typer.echo(f"Batch artifacts written to {batch_dir}")


@app.command("compare")
def compare(
    input: Path = typer.Option(..., exists=True, help="Batch directory containing run subdirectories."),
    output_dir: Path | None = typer.Option(None, help="Directory for comparison outputs."),
) -> None:
    """Compare all run summaries in a batch directory."""

    summary_df = load_batch_summaries(input)
    comparison_df, aggregate = compare_summaries(summary_df)
    if comparison_df.empty:
        raise typer.Exit(code=1)

    destination = output_dir or input / "comparison"
    top_rows = comparison_df.head(5).to_dict(orient="records")
    report = build_comparison_report_markdown(aggregate, top_rows)
    export_batch_artifacts(destination, comparison_df, aggregate, report)
    save_batch_plot(comparison_df, Path(destination) / "comparison.png")
    typer.echo(report)
    typer.echo(f"Comparison artifacts written to {destination}")


@app.command("report")
def report(
    input: Path = typer.Option(..., exists=True, help="Run directory containing ThermoShield artifacts."),
) -> None:
    """Regenerate and print a single-run summary from persisted artifacts."""

    timeseries, events, summary = load_run_artifacts(input)
    config = load_saved_config(input / "config.json")
    report_markdown = build_run_report_markdown(summary, extract_anomalies(events))
    (input / "report.md").write_text(report_markdown)
    save_run_plots(
        timeseries,
        config.thresholds,
        input / "plots",
        summary["scenario_name"],
    )
    typer.echo(format_run_summary(summary))
    typer.echo(f"Report refreshed at {input / 'report.md'}")


if __name__ == "__main__":
    app()
