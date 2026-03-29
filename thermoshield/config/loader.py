"""Scenario loading and config discovery helpers."""

from __future__ import annotations

from pathlib import Path
from typing import Iterable

import yaml

from thermoshield.config.models import SimulationConfig


def load_config(path: str | Path) -> SimulationConfig:
    """Load and validate a single YAML config file."""

    config_path = Path(path)
    raw_data = yaml.safe_load(config_path.read_text()) or {}
    raw_data.setdefault("scenario_name", config_path.stem.replace("_", "-"))
    raw_data.setdefault("description", f"Scenario loaded from {config_path.name}")
    return SimulationConfig.model_validate(raw_data)


def discover_configs(config_dir: str | Path) -> list[Path]:
    """Return YAML configs in a directory, sorted by path."""

    directory = Path(config_dir)
    return sorted(
        path
        for path in directory.iterdir()
        if path.is_file() and path.suffix.lower() in {".yaml", ".yml"}
    )


def load_configs(config_dir: str | Path) -> list[SimulationConfig]:
    """Load all configs from a directory."""

    return [load_config(path) for path in discover_configs(config_dir)]


def dump_config(config: SimulationConfig) -> dict:
    """Serialize config for artifact output."""

    return config.model_dump(mode="json")


def load_saved_config(path: str | Path) -> SimulationConfig:
    """Load a persisted config snapshot from JSON or YAML."""

    config_path = Path(path)
    raw_data = yaml.safe_load(config_path.read_text()) or {}
    return SimulationConfig.model_validate(raw_data)


def flatten_paths(data: dict, parent: str = "") -> Iterable[str]:
    """Yield dotted keys from a nested mapping."""

    for key, value in data.items():
        dotted = f"{parent}.{key}" if parent else key
        if isinstance(value, dict):
            yield from flatten_paths(value, dotted)
        else:
            yield dotted
