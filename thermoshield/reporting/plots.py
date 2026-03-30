"""Plot helpers for run- and batch-level visualizations."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

from thermoshield.config.models import ThresholdConfig
from thermoshield.utils.io import ensure_dir


def save_run_plots(
    timeseries: pd.DataFrame,
    thresholds: ThresholdConfig,
    output_dir: str | Path,
    title: str,
) -> list[Path]:
    """Generate the standard plots for a single simulation run."""

    plot_dir = ensure_dir(output_dir)
    paths = [
        _save_temperature_plot(timeseries, thresholds, plot_dir / "temperature_profile.png", title),
        _save_flow_plot(timeseries, thresholds, plot_dir / "flow_profile.png", title),
    ]
    return paths


def _save_temperature_plot(
    timeseries: pd.DataFrame,
    thresholds: ThresholdConfig,
    output_path: Path,
    title: str,
) -> Path:
    figure, axis = plt.subplots(figsize=(9, 5))
    axis.plot(timeseries["time_s"], timeseries["coolant_temp_c"], label="Coolant temperature", linewidth=2.0)
    axis.plot(
        timeseries["time_s"],
        timeseries["primary_sensor_temp_c"],
        label="Primary sensor",
        linestyle="--",
        alpha=0.8,
    )
    axis.plot(
        timeseries["time_s"],
        timeseries["secondary_sensor_temp_c"],
        label="Secondary sensor",
        linestyle=":",
        alpha=0.8,
    )
    axis.axhline(thresholds.temperature_warning_c, color="orange", linestyle="--", label="Warning threshold")
    axis.axhline(thresholds.temperature_critical_c, color="red", linestyle="--", label="Critical threshold")
    axis.set_title(f"{title}: Temperature profile")
    axis.set_xlabel("Time (s)")
    axis.set_ylabel("Temperature (C)")
    axis.legend(loc="best")
    axis.grid(alpha=0.3)
    figure.tight_layout()
    figure.savefig(output_path)
    plt.close(figure)
    return output_path


def _save_flow_plot(
    timeseries: pd.DataFrame,
    thresholds: ThresholdConfig,
    output_path: Path,
    title: str,
) -> Path:
    figure, axis = plt.subplots(figsize=(9, 5))
    axis.plot(timeseries["time_s"], timeseries["flow_rate_kg_s"], label="Flow rate", color="tab:blue", linewidth=2.0)
    axis.plot(
        timeseries["time_s"],
        timeseries["pump_efficiency"],
        label="Pump efficiency",
        color="tab:green",
        linestyle="--",
    )
    axis.plot(
        timeseries["time_s"],
        timeseries["exchanger_efficiency"],
        label="Exchanger efficiency",
        color="tab:purple",
        linestyle=":",
    )
    axis.axhline(thresholds.low_flow_warning_kg_s, color="red", linestyle="--", label="Low-flow threshold")
    axis.set_title(f"{title}: Flow and efficiency")
    axis.set_xlabel("Time (s)")
    axis.set_ylabel("Flow / efficiency")
    axis.legend(loc="best")
    axis.grid(alpha=0.3)
    figure.tight_layout()
    figure.savefig(output_path)
    plt.close(figure)
    return output_path


def save_batch_plot(comparison_df: pd.DataFrame, output_path: str | Path) -> Path:
    """Create a batch comparison plot with peak temperature and minimum flow."""

    figure, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    labels = comparison_df["scenario_name"]
    axes[0].bar(labels, comparison_df["peak_temp_c"], color="tab:red")
    axes[0].set_ylabel("Peak temp (C)")
    axes[0].set_title("Batch peak temperature ranking")
    axes[0].grid(axis="y", alpha=0.3)

    axes[1].bar(labels, comparison_df["min_flow_rate_kg_s"], color="tab:blue")
    axes[1].set_ylabel("Minimum flow (kg/s)")
    axes[1].set_title("Batch minimum flow")
    axes[1].grid(axis="y", alpha=0.3)
    axes[1].tick_params(axis="x", rotation=35)

    figure.tight_layout()
    final_path = Path(output_path)
    ensure_dir(final_path.parent)
    figure.savefig(final_path)
    plt.close(figure)
    return final_path


def save_batch_distribution_plot(comparison_df: pd.DataFrame, output_path: str | Path) -> Path:
    """Create histograms for peak temperature and safety margin."""

    figure, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    axes[0].hist(comparison_df["peak_temp_c"], bins=min(8, max(3, len(comparison_df))), color="tab:red", alpha=0.8)
    axes[0].set_title("Peak temperature distribution")
    axes[0].set_xlabel("Peak temp (C)")
    axes[0].set_ylabel("Run count")
    axes[0].grid(alpha=0.3)

    axes[1].hist(
        comparison_df["safety_margin_c"],
        bins=min(8, max(3, len(comparison_df))),
        color="tab:green",
        alpha=0.8,
    )
    axes[1].set_title("Safety margin distribution")
    axes[1].set_xlabel("Safety margin (C)")
    axes[1].set_ylabel("Run count")
    axes[1].grid(alpha=0.3)

    figure.tight_layout()
    final_path = Path(output_path)
    ensure_dir(final_path.parent)
    figure.savefig(final_path)
    plt.close(figure)
    return final_path


def save_batch_delta_plot(comparison_df: pd.DataFrame, output_path: str | Path) -> Path:
    """Create a delta-vs-baseline scatter plot for batch comparison."""

    figure, axis = plt.subplots(figsize=(8.5, 6))
    colors = comparison_df["critical_events"].gt(0).map({True: "tab:red", False: "tab:blue"})
    sizes = 70 + comparison_df["warning_events"].fillna(0) * 25
    axis.scatter(
        comparison_df["delta_peak_temp_c"],
        comparison_df["delta_min_flow_rate_kg_s"],
        c=colors,
        s=sizes,
        alpha=0.8,
    )
    axis.axvline(0.0, color="gray", linestyle="--", linewidth=1.0)
    axis.axhline(0.0, color="gray", linestyle="--", linewidth=1.0)

    for _, row in comparison_df.head(5).iterrows():
        axis.annotate(
            row["scenario_name"],
            (row["delta_peak_temp_c"], row["delta_min_flow_rate_kg_s"]),
            fontsize=8,
            xytext=(4, 4),
            textcoords="offset points",
        )

    axis.set_title("Delta vs baseline")
    axis.set_xlabel("Delta peak temp (C)")
    axis.set_ylabel("Delta minimum flow (kg/s)")
    axis.grid(alpha=0.3)

    figure.tight_layout()
    final_path = Path(output_path)
    ensure_dir(final_path.parent)
    figure.savefig(final_path)
    plt.close(figure)
    return final_path
