"""Provenance helpers for run and batch manifests."""

from __future__ import annotations

import hashlib
import json
import platform
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from thermoshield import __version__
from thermoshield.config.loader import dump_config
from thermoshield.config.models import SimulationConfig


def build_run_manifest(
    config: SimulationConfig,
    *,
    run_dir: str | Path,
    command: str,
    working_directory: str | Path,
    source_config: str | Path | None,
    batch_root: str | Path | None = None,
) -> dict[str, Any]:
    """Build provenance metadata for a single run."""

    run_path = Path(run_dir)
    source_path = Path(source_config).resolve() if source_config is not None else None
    batch_path = Path(batch_root).resolve() if batch_root is not None else None
    return {
        "artifact_type": "run_manifest",
        "schema_version": 1,
        "created_at_utc": _utc_timestamp(),
        "thermoshield_version": __version__,
        "python_version": platform.python_version(),
        "working_directory": Path(working_directory).resolve(),
        "command": command,
        "git_commit": resolve_git_commit(working_directory),
        "scenario_name": config.scenario_name,
        "description": config.description,
        "run_directory": run_path.resolve(),
        "source_config": source_path,
        "resolved_config_snapshot": (run_path / "config.json").resolve(),
        "random_seed": config.random_seed,
        "config_sha256": hash_config(config),
        "duration_s": config.duration_s,
        "time_step_s": config.time_step_s,
        "fault_count": len(config.faults),
        "fault_types": sorted({fault.type for fault in config.faults}),
        "batch_root": batch_path,
    }


def build_batch_manifest(
    *,
    batch_dir: str | Path,
    command: str,
    working_directory: str | Path,
    config_dir: str | Path,
    run_dirs: list[str | Path],
    scenario_names: list[str],
    source_configs: list[str | Path],
) -> dict[str, Any]:
    """Build provenance metadata for a batch run root."""

    return {
        "artifact_type": "batch_manifest",
        "schema_version": 1,
        "created_at_utc": _utc_timestamp(),
        "thermoshield_version": __version__,
        "python_version": platform.python_version(),
        "working_directory": Path(working_directory).resolve(),
        "command": command,
        "git_commit": resolve_git_commit(working_directory),
        "batch_directory": Path(batch_dir).resolve(),
        "input_config_dir": Path(config_dir).resolve(),
        "run_count": len(run_dirs),
        "source_configs": [Path(path).resolve() for path in source_configs],
        "run_directories": [Path(path).resolve() for path in run_dirs],
        "scenario_names": scenario_names,
    }


def build_comparison_manifest(
    *,
    input_dir: str | Path,
    output_dir: str | Path,
    command: str,
    working_directory: str | Path,
    comparison_df: pd.DataFrame,
    aggregate: dict[str, Any],
) -> dict[str, Any]:
    """Build provenance metadata for batch comparison artifacts."""

    return {
        "artifact_type": "comparison_manifest",
        "schema_version": 1,
        "created_at_utc": _utc_timestamp(),
        "thermoshield_version": __version__,
        "python_version": platform.python_version(),
        "working_directory": Path(working_directory).resolve(),
        "command": command,
        "git_commit": resolve_git_commit(working_directory),
        "input_batch_dir": Path(input_dir).resolve(),
        "comparison_directory": Path(output_dir).resolve(),
        "compared_run_count": int(len(comparison_df)),
        "baseline_scenario": aggregate.get("baseline", {}).get("scenario_name"),
        "worst_case_scenario": aggregate.get("worst_case", {}).get("scenario_name"),
    }


def build_regression_manifest(
    *,
    baseline_file: str | Path,
    output_dir: str | Path,
    command: str,
    working_directory: str | Path,
    aggregate: dict[str, Any],
) -> dict[str, Any]:
    """Build provenance metadata for regression-check artifacts."""

    return {
        "artifact_type": "regression_manifest",
        "schema_version": 1,
        "created_at_utc": _utc_timestamp(),
        "thermoshield_version": __version__,
        "python_version": platform.python_version(),
        "working_directory": Path(working_directory).resolve(),
        "command": command,
        "git_commit": resolve_git_commit(working_directory),
        "baseline_file": Path(baseline_file).resolve(),
        "output_directory": Path(output_dir).resolve(),
        "scenario_count": aggregate.get("scenario_count", 0),
        "failed_scenarios": aggregate.get("failed_scenarios", 0),
    }


def hash_config(config: SimulationConfig) -> str:
    """Return a stable hash for a resolved config."""

    payload = json.dumps(dump_config(config), sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def resolve_git_commit(working_directory: str | Path) -> str | None:
    """Return the current git commit hash when available."""

    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=Path(working_directory),
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip() or None


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()
