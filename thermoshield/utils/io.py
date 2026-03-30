"""Filesystem and serialization helpers."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any


def ensure_dir(path: str | Path) -> Path:
    """Create a directory if needed and return it."""

    directory = Path(path)
    directory.mkdir(parents=True, exist_ok=True)
    return directory


def slugify(value: str) -> str:
    """Convert a label into a filesystem-friendly slug."""

    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or "run"


def unique_path(path: str | Path) -> Path:
    """Return a unique path by appending a counter when required."""

    candidate = Path(path)
    if not candidate.exists():
        return candidate

    stem = candidate.name
    counter = 2
    while True:
        trial = candidate.with_name(f"{stem}-{counter}")
        if not trial.exists():
            return trial
        counter += 1


def write_json(path: str | Path, payload: Any) -> Path:
    """Write JSON with stable formatting."""

    output_path = Path(path)
    output_path.write_text(json.dumps(sanitize_for_json(payload), indent=2, sort_keys=True, allow_nan=False))
    return output_path


def read_json(path: str | Path) -> Any:
    """Read JSON content from disk."""

    return json.loads(Path(path).read_text())


def collect_run_dirs(root: str | Path) -> list[Path]:
    """Return run directories that contain a summary artifact."""

    root_path = Path(root)
    if (root_path / "summary.json").exists():
        return [root_path]
    return sorted(path for path in root_path.iterdir() if (path / "summary.json").exists())


def sanitize_for_json(payload: Any) -> Any:
    """Convert NaN and inf values into JSON-safe nulls recursively."""

    if isinstance(payload, Path):
        return str(payload)
    if isinstance(payload, dict):
        return {key: sanitize_for_json(value) for key, value in payload.items()}
    if isinstance(payload, list):
        return [sanitize_for_json(value) for value in payload]
    if isinstance(payload, tuple):
        return [sanitize_for_json(value) for value in payload]
    if isinstance(payload, float) and (math.isnan(payload) or math.isinf(payload)):
        return None
    return payload
