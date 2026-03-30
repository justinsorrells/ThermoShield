"""Typer CLI for running ThermoShield scenarios and reports."""

from __future__ import annotations

import shlex
from pathlib import Path

import typer

from thermoshield.analysis.anomaly import extract_anomalies
from thermoshield.analysis.comparison import compare_summaries, load_batch_summaries
from thermoshield.analysis.metrics import compute_run_summary
from thermoshield.analysis.regression import run_regression_check
from thermoshield.config.loader import discover_configs, load_config, load_saved_config
from thermoshield.config.models import SimulationConfig
from thermoshield.reporting.exporters import (
    export_batch_artifacts,
    export_regression_artifacts,
    export_run_artifacts,
    load_run_artifacts,
)
from thermoshield.reporting.plots import (
    save_batch_delta_plot,
    save_batch_distribution_plot,
    save_batch_plot,
    save_run_plots,
)
from thermoshield.reporting.provenance import (
    build_batch_manifest,
    build_comparison_manifest,
    build_regression_manifest,
    build_run_manifest,
)
from thermoshield.reporting.summaries import (
    build_comparison_report_markdown,
    build_regression_report_markdown,
    build_run_report_markdown,
    format_regression_summary,
    format_run_summary,
)
from thermoshield.simulation.engine import SimulationEngine
from thermoshield.simulation.scenarios import (
    create_batch_directory,
    create_run_directory,
    expand_configurations,
    write_config_snapshot,
)
from thermoshield.utils.io import ensure_dir, write_json

app = typer.Typer(add_completion=False, no_args_is_help=True)


def _build_command(command_name: str, **options: str | Path | None) -> str:
    parts = ["python", "-m", "thermoshield.cli", command_name]
    for key, value in options.items():
        if value is None:
            continue
        parts.extend([f"--{key.replace('_', '-')}", str(value)])
    return " ".join(shlex.quote(part) for part in parts)


def _execute_config(
    config: SimulationConfig,
    *,
    source_config_path: Path,
    output_root: Path,
    command: str,
    batch_root: Path | None = None,
) -> Path:
    run_dir = create_run_directory(output_root, config.scenario_name)
    write_config_snapshot(run_dir, config)
    engine = SimulationEngine(config)
    result = engine.run()
    events = result.event_dicts()
    summary = compute_run_summary(config, result.timeseries, events)
    report = build_run_report_markdown(summary, extract_anomalies(events))
    manifest = build_run_manifest(
        config,
        run_dir=run_dir,
        command=command,
        working_directory=Path.cwd(),
        source_config=source_config_path,
        batch_root=batch_root,
    )
    export_run_artifacts(run_dir, result.timeseries, events, summary, report, manifest=manifest)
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

    loaded_config = load_config(config)
    command = _build_command("run-scenario", config=config, output_dir=output_dir)
    _execute_config(
        loaded_config,
        source_config_path=config,
        output_root=ensure_dir(output_dir),
        command=command,
    )


@app.command("run-batch")
def run_batch(
    config_dir: Path = typer.Option(..., exists=True, file_okay=False, readable=True, help="Config directory."),
    output_dir: Path = typer.Option(Path("outputs"), help="Directory for batch artifacts."),
    batch_name: str = typer.Option("batch-results", help="Batch folder prefix."),
) -> None:
    """Run all configs in a directory and expand any embedded sweeps."""

    batch_dir = create_batch_directory(output_dir, batch_name)
    command = _build_command("run-batch", config_dir=config_dir, output_dir=output_dir, batch_name=batch_name)
    run_dirs: list[Path] = []
    scenario_names: list[str] = []
    source_configs: list[Path] = []
    for config_path in discover_configs(config_dir):
        config = load_config(config_path)
        expanded_configs = expand_configurations(config)
        for expanded_config in expanded_configs:
            run_dir = _execute_config(
                expanded_config,
                source_config_path=config_path,
                output_root=batch_dir,
                command=command,
                batch_root=batch_dir,
            )
            run_dirs.append(run_dir)
            scenario_names.append(expanded_config.scenario_name)
            source_configs.append(config_path)
            typer.echo(f"Completed {expanded_config.scenario_name} -> {run_dir}")

    batch_manifest = build_batch_manifest(
        batch_dir=batch_dir,
        command=command,
        working_directory=Path.cwd(),
        config_dir=config_dir,
        run_dirs=run_dirs,
        scenario_names=scenario_names,
        source_configs=source_configs,
    )
    write_json(batch_dir / "batch_manifest.json", batch_manifest)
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
    command = _build_command("compare", input=input, output_dir=output_dir)
    manifest = build_comparison_manifest(
        input_dir=input,
        output_dir=destination,
        command=command,
        working_directory=Path.cwd(),
        comparison_df=comparison_df,
        aggregate=aggregate,
    )
    export_batch_artifacts(destination, comparison_df, aggregate, report, manifest=manifest)
    save_batch_plot(comparison_df, Path(destination) / "comparison.png")
    save_batch_distribution_plot(comparison_df, Path(destination) / "comparison_distribution.png")
    save_batch_delta_plot(comparison_df, Path(destination) / "comparison_deltas.png")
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


@app.command("check-regression")
def check_regression(
    baseline_file: Path = typer.Option(
        Path("configs/regression_baselines.json"),
        exists=True,
        dir_okay=False,
        readable=True,
        help="Regression baseline JSON file.",
    ),
    output_dir: Path = typer.Option(
        Path("outputs/regression-check"),
        help="Directory for regression validation artifacts.",
    ),
) -> None:
    """Run regression checks against stored summary baselines."""

    results_df, aggregate = run_regression_check(baseline_file)
    command = _build_command("check-regression", baseline_file=baseline_file, output_dir=output_dir)
    manifest = build_regression_manifest(
        baseline_file=baseline_file,
        output_dir=output_dir,
        command=command,
        working_directory=Path.cwd(),
        aggregate=aggregate,
    )
    report = build_regression_report_markdown(aggregate)
    export_regression_artifacts(output_dir, results_df, aggregate, report, manifest=manifest)
    typer.echo(format_regression_summary(aggregate))
    typer.echo(f"Regression artifacts written to {output_dir}")
    if not aggregate["all_passed"]:
        raise typer.Exit(code=1)


if __name__ == "__main__":
    app()
