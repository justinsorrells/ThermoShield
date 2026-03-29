"""Observer-style monitors for threshold and recovery checks."""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import deque

import numpy as np

from thermoshield.config.models import SimulationConfig
from thermoshield.simulation.components import LoopRecord, SimulationEvent


class BaseMonitor(ABC):
    """Base monitor interface used by the engine."""

    @abstractmethod
    def observe(
        self,
        config: SimulationConfig,
        current: LoopRecord,
        previous: LoopRecord | None,
        history: list[LoopRecord],
    ) -> list[SimulationEvent]:
        """Inspect a step and return any emitted events."""


class ThresholdMonitor(BaseMonitor):
    """Helper monitor that emits only on rising-edge threshold crossings."""

    def __init__(self) -> None:
        self.active = False

    def edge_event(
        self,
        condition: bool,
        event: SimulationEvent,
    ) -> list[SimulationEvent]:
        """Emit on transition into the faulted state."""

        emitted: list[SimulationEvent] = []
        if condition and not self.active:
            emitted.append(event)
        self.active = condition
        return emitted


class OverTemperatureMonitor(ThresholdMonitor):
    """Warn when coolant exceeds the configured warning threshold."""

    def observe(
        self,
        config: SimulationConfig,
        current: LoopRecord,
        previous: LoopRecord | None,
        history: list[LoopRecord],
    ) -> list[SimulationEvent]:
        condition = current.coolant_temp_c >= config.thresholds.temperature_warning_c
        return self.edge_event(
            condition,
            SimulationEvent(
                time_s=current.time_s,
                kind="over_temperature",
                severity="warning",
                message="Coolant temperature exceeded warning threshold.",
                value=current.coolant_temp_c,
                limit=config.thresholds.temperature_warning_c,
            ),
        )


class CriticalTemperatureMonitor(ThresholdMonitor):
    """Emit a critical event when coolant exceeds the critical threshold."""

    def observe(
        self,
        config: SimulationConfig,
        current: LoopRecord,
        previous: LoopRecord | None,
        history: list[LoopRecord],
    ) -> list[SimulationEvent]:
        condition = current.coolant_temp_c >= config.thresholds.temperature_critical_c
        return self.edge_event(
            condition,
            SimulationEvent(
                time_s=current.time_s,
                kind="critical_temperature",
                severity="critical",
                message="Coolant temperature exceeded critical threshold.",
                value=current.coolant_temp_c,
                limit=config.thresholds.temperature_critical_c,
            ),
        )


class LowFlowMonitor(ThresholdMonitor):
    """Warn when coolant flow falls below the configured threshold."""

    def observe(
        self,
        config: SimulationConfig,
        current: LoopRecord,
        previous: LoopRecord | None,
        history: list[LoopRecord],
    ) -> list[SimulationEvent]:
        condition = current.flow_rate_kg_s <= config.thresholds.low_flow_warning_kg_s
        return self.edge_event(
            condition,
            SimulationEvent(
                time_s=current.time_s,
                kind="low_flow",
                severity="warning",
                message="Coolant flow dropped below warning threshold.",
                value=current.flow_rate_kg_s,
                limit=config.thresholds.low_flow_warning_kg_s,
            ),
        )


class SensorDiscrepancyMonitor(ThresholdMonitor):
    """Warn when the two temperature sensors disagree too much."""

    def observe(
        self,
        config: SimulationConfig,
        current: LoopRecord,
        previous: LoopRecord | None,
        history: list[LoopRecord],
    ) -> list[SimulationEvent]:
        condition = current.sensor_discrepancy_c >= config.thresholds.sensor_discrepancy_c
        return self.edge_event(
            condition,
            SimulationEvent(
                time_s=current.time_s,
                kind="sensor_discrepancy",
                severity="warning",
                message="Temperature sensor discrepancy exceeded threshold.",
                value=current.sensor_discrepancy_c,
                limit=config.thresholds.sensor_discrepancy_c,
            ),
        )


class RecoveryMonitor(BaseMonitor):
    """Emit an informational event when the loop appears recovered and stable."""

    def __init__(self) -> None:
        self.incident_seen = False
        self.recovered = False
        self.gradients: deque[float] = deque()

    def observe(
        self,
        config: SimulationConfig,
        current: LoopRecord,
        previous: LoopRecord | None,
        history: list[LoopRecord],
    ) -> list[SimulationEvent]:
        threshold_config = config.thresholds
        if previous is not None:
            dt = max(current.time_s - previous.time_s, 1e-9)
            gradient = abs(current.coolant_temp_c - previous.coolant_temp_c) / dt
            self.gradients.append(gradient)

        max_points = max(1, int(round(threshold_config.stable_window_s / config.time_step_s)))
        while len(self.gradients) > max_points:
            self.gradients.popleft()

        incident_now = (
            current.coolant_temp_c >= threshold_config.temperature_warning_c
            or current.flow_rate_kg_s <= threshold_config.low_flow_warning_kg_s
            or current.sensor_discrepancy_c >= threshold_config.sensor_discrepancy_c
        )
        self.incident_seen = self.incident_seen or incident_now

        if not self.incident_seen:
            return []

        stable_gradient = bool(self.gradients) and float(np.mean(self.gradients)) <= threshold_config.stable_gradient_c_per_s
        recovered_now = (
            current.coolant_temp_c <= threshold_config.temperature_warning_c - threshold_config.recovery_band_c
            and current.flow_rate_kg_s > threshold_config.low_flow_warning_kg_s
            and current.sensor_discrepancy_c < threshold_config.sensor_discrepancy_c
            and stable_gradient
        )

        if recovered_now and not self.recovered:
            self.recovered = True
            self.incident_seen = False
            self.gradients.clear()
            return [
                SimulationEvent(
                    time_s=current.time_s,
                    kind="recovered",
                    severity="info",
                    message="Loop conditions returned to stable monitored bounds.",
                )
            ]

        if incident_now:
            self.recovered = False

        return []


def build_monitors() -> list[BaseMonitor]:
    """Create the standard monitor set for a simulation run."""

    return [
        OverTemperatureMonitor(),
        CriticalTemperatureMonitor(),
        LowFlowMonitor(),
        SensorDiscrepancyMonitor(),
        RecoveryMonitor(),
    ]

