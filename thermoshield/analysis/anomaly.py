"""Anomaly and warning extraction."""

from __future__ import annotations

from typing import Any


def extract_anomalies(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return warning and critical events in chronological order."""

    return [event for event in events if event.get("severity") in {"warning", "critical"}]


def summarize_anomalies(events: list[dict[str, Any]]) -> dict[str, Any]:
    """Return anomaly counts grouped by event kind."""

    counts: dict[str, int] = {}
    for event in extract_anomalies(events):
        kind = str(event["kind"])
        counts[kind] = counts.get(kind, 0) + 1
    return {
        "total_anomalies": sum(counts.values()),
        "by_kind": counts,
    }

