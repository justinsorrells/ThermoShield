"""Scenario expansion and batch execution helpers."""

from __future__ import annotations

from copy import deepcopy
from itertools import product
from pathlib import Path
from typing import Iterable

import numpy as np

from thermoshield.config.loader import dump_config
from thermoshield.config.models import BatchConfig, SimulationConfig, SweepParameter
from thermoshield.simulation.engine import SimulationEngine
from thermoshield.utils.io import ensure_dir, slugify, unique_path, write_json


def _set_by_path(payload: dict, path: str, value: float) -> None:
    parts = path.split(".")
    cursor = payload
    for part in parts[:-1]:
        cursor = cursor[part]
    cursor[parts[-1]] = value


def _format_variant_name(base_name: str, overrides: dict[str, float], index: int) -> str:
    segments = [base_name, f"run-{index:03d}"]
    for path, value in overrides.items():
        parameter = path.split(".")[-1].replace("_", "-")
        segments.append(f"{parameter}-{value:.3f}".rstrip("0").rstrip("."))
    return "__".join(segments)


def apply_overrides(config: SimulationConfig, overrides: dict[str, float], scenario_name: str) -> SimulationConfig:
    """Clone a config and apply dotted-path parameter overrides."""

    payload = deepcopy(dump_config(config))
    payload["batch"] = None
    payload["scenario_name"] = scenario_name
    for path, value in overrides.items():
        _set_by_path(payload, path, value)
    return SimulationConfig.model_validate(payload)


def expand_configurations(config: SimulationConfig) -> list[SimulationConfig]:
    """Expand a scenario into grid or Monte Carlo variants when configured."""

    batch = config.batch
    if batch is None:
        return [config]

    if batch.mode == "grid":
        return list(_expand_grid(config, batch))

    return list(_expand_monte_carlo(config, batch))


def _expand_grid(config: SimulationConfig, batch: BatchConfig) -> Iterable[SimulationConfig]:
    parameter_values = [
        (
            parameter.path,
            np.linspace(parameter.min_value, parameter.max_value, parameter.steps or 2),
        )
        for parameter in batch.parameters
    ]

    for index, values in enumerate(product(*(values for _, values in parameter_values)), start=1):
        overrides = {
            parameter_path: float(value)
            for (parameter_path, _), value in zip(parameter_values, values, strict=True)
        }
        scenario_name = _format_variant_name(config.scenario_name, overrides, index)
        yield apply_overrides(config, overrides, scenario_name)


def _sample_parameter(rng: np.random.Generator, parameter: SweepParameter) -> float:
    return float(rng.uniform(parameter.min_value, parameter.max_value))


def _expand_monte_carlo(config: SimulationConfig, batch: BatchConfig) -> Iterable[SimulationConfig]:
    rng = np.random.default_rng(config.random_seed)
    for index in range(1, (batch.runs or 1) + 1):
        overrides = {parameter.path: _sample_parameter(rng, parameter) for parameter in batch.parameters}
        scenario_name = _format_variant_name(config.scenario_name, overrides, index)
        scenario = apply_overrides(config, overrides, scenario_name)
        yield scenario.model_copy(update={"random_seed": config.random_seed + index})


def create_run_directory(root: str | Path, scenario_name: str) -> Path:
    """Create a unique run directory for a scenario."""

    base = ensure_dir(root) / slugify(scenario_name)
    return ensure_dir(unique_path(base))


def create_batch_directory(root: str | Path, batch_name: str = "batch") -> Path:
    """Create a unique batch root directory."""

    return ensure_dir(unique_path(ensure_dir(root) / slugify(batch_name)))


def write_config_snapshot(run_dir: str | Path, config: SimulationConfig) -> Path:
    """Persist the resolved config alongside run artifacts."""

    return write_json(Path(run_dir) / "config.json", dump_config(config))


def run_config(config: SimulationConfig, output_root: str | Path) -> tuple[SimulationConfig, Path]:
    """Run a single resolved config and store the config snapshot."""

    run_dir = create_run_directory(output_root, config.scenario_name)
    write_config_snapshot(run_dir, config)
    return config, run_dir


def run_expanded_configs(config: SimulationConfig, output_root: str | Path) -> list[tuple[SimulationConfig, Path, SimulationEngine]]:
    """Resolve batch variants and prepare engines for execution."""

    prepared: list[tuple[SimulationConfig, Path, SimulationEngine]] = []
    for expanded_config in expand_configurations(config):
        _, run_dir = run_config(expanded_config, output_root)
        prepared.append((expanded_config, run_dir, SimulationEngine(expanded_config)))
    return prepared
