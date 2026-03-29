"""Fault strategy implementations used by the simulation engine."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import ClassVar

from thermoshield.config.models import FaultConfig, SimulationConfig
from thermoshield.simulation.components import FaultEffects


def is_fault_active(fault: FaultConfig, time_s: float) -> bool:
    """Return True when a fault is active at a given simulation time."""

    if time_s < fault.start_time_s:
        return False
    if fault.duration_s is None:
        return True
    return time_s <= fault.start_time_s + fault.duration_s


def fault_progress(fault: FaultConfig, time_s: float) -> float:
    """Return a normalized activation progress value in the range [0, 1]."""

    if not is_fault_active(fault, time_s):
        return 0.0
    if fault.duration_s is None:
        return 1.0
    elapsed = max(0.0, time_s - fault.start_time_s)
    return min(1.0, elapsed / fault.duration_s)


class FaultStrategy(ABC):
    """Strategy interface for scenario fault models."""

    fault_type: ClassVar[str]

    @abstractmethod
    def apply(self, config: SimulationConfig, fault: FaultConfig, time_s: float) -> FaultEffects:
        """Return fault effects for the active time step."""


class PumpDegradationFault(FaultStrategy):
    """Reduces pump efficiency while the fault is active."""

    fault_type = "pump_degradation"

    def apply(self, config: SimulationConfig, fault: FaultConfig, time_s: float) -> FaultEffects:
        if not is_fault_active(fault, time_s):
            return FaultEffects()
        severity = min(fault.severity, 0.95)
        activation = fault_progress(fault, time_s) if fault.duration_s is not None else 1.0
        multiplier = max(0.05, 1.0 - severity * activation)
        return FaultEffects(
            pump_efficiency_multiplier=multiplier,
            active_faults=[self.fault_type],
        )


class SensorDriftFault(FaultStrategy):
    """Biases one or both temperature sensors over time."""

    fault_type = "sensor_drift"

    def apply(self, config: SimulationConfig, fault: FaultConfig, time_s: float) -> FaultEffects:
        if not is_fault_active(fault, time_s):
            return FaultEffects()

        activation = fault_progress(fault, time_s) if fault.duration_s is not None else 1.0
        drift_c = fault.severity * activation
        sensor_target = str(fault.parameters.get("sensor", "secondary"))
        effects = FaultEffects(active_faults=[self.fault_type])
        if sensor_target in {"primary", "both"}:
            effects.primary_sensor_bias_c = drift_c
        if sensor_target in {"secondary", "both"}:
            effects.secondary_sensor_bias_c = drift_c
        return effects


class HeatSpikeFault(FaultStrategy):
    """Adds a temporary step increase to thermal load."""

    fault_type = "heat_spike"

    def apply(self, config: SimulationConfig, fault: FaultConfig, time_s: float) -> FaultEffects:
        if not is_fault_active(fault, time_s):
            return FaultEffects()
        delta_kw = config.loop.nominal_heat_load_kw * fault.severity
        return FaultEffects(
            heat_load_delta_kw=delta_kw,
            active_faults=[self.fault_type],
        )


class CoolingEfficiencyFault(FaultStrategy):
    """Reduces the heat exchanger effectiveness."""

    fault_type = "cooling_efficiency_degradation"

    def apply(self, config: SimulationConfig, fault: FaultConfig, time_s: float) -> FaultEffects:
        if not is_fault_active(fault, time_s):
            return FaultEffects()
        severity = min(fault.severity, 0.95)
        activation = fault_progress(fault, time_s) if fault.duration_s is not None else 1.0
        multiplier = max(0.05, 1.0 - severity * activation)
        return FaultEffects(
            exchanger_efficiency_multiplier=multiplier,
            active_faults=[self.fault_type],
        )


class DelayedResponseFault(FaultStrategy):
    """Adds response delay to the cooling control loop."""

    fault_type = "delayed_response"

    def apply(self, config: SimulationConfig, fault: FaultConfig, time_s: float) -> FaultEffects:
        if not is_fault_active(fault, time_s):
            return FaultEffects()
        delay_s = float(fault.parameters.get("delay_s", fault.severity))
        return FaultEffects(
            additional_response_delay_s=delay_s,
            active_faults=[self.fault_type],
        )


FAULT_REGISTRY: dict[str, FaultStrategy] = {
    strategy.fault_type: strategy
    for strategy in (
        PumpDegradationFault(),
        SensorDriftFault(),
        HeatSpikeFault(),
        CoolingEfficiencyFault(),
        DelayedResponseFault(),
    )
}


def build_fault_effects(config: SimulationConfig, time_s: float) -> FaultEffects:
    """Combine effects from all active fault strategies."""

    combined = FaultEffects()
    for fault in config.faults:
        strategy = FAULT_REGISTRY[fault.type]
        combined.merge(strategy.apply(config, fault, time_s))
    return combined
