"""Discrete-time thermal loop simulation engine."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from thermoshield.config.models import SimulationConfig
from thermoshield.simulation.components import LoopRecord, SimulationEvent, SimulationResult
from thermoshield.simulation.faults import build_fault_effects
from thermoshield.simulation.monitors import BaseMonitor, build_monitors


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


class SimulationEngine:
    """Run a simplified thermal loop scenario with fault injection and monitors."""

    def __init__(
        self,
        config: SimulationConfig,
        *,
        monitors: list[BaseMonitor] | None = None,
    ) -> None:
        self.config = config
        self.monitors = monitors if monitors is not None else build_monitors()

    def run(self) -> SimulationResult:
        """Execute the configured scenario and return time-series artifacts."""

        rng = np.random.default_rng(self.config.random_seed)
        rows: list[dict[str, float | str]] = []
        events: list[SimulationEvent] = []
        history: list[LoopRecord] = []
        sensor_history: list[float] = []
        previous_faults: set[str] = set()

        temperature_c = self.config.loop.initial_temp_c
        dt = self.config.time_step_s

        for step in range(self.config.total_steps + 1):
            time_s = step * dt
            effects = build_fault_effects(self.config, time_s)
            active_faults = sorted(set(effects.active_faults))

            for fault_name in active_faults:
                if fault_name not in previous_faults:
                    events.append(
                        SimulationEvent(
                            time_s=time_s,
                            kind="fault_activated",
                            severity="info",
                            message=f"Fault active: {fault_name}",
                        )
                    )

            previous_faults = set(active_faults)

            primary_sensor_temp_c = temperature_c + effects.primary_sensor_bias_c + float(
                rng.normal(0.0, self.config.sensors.primary_noise_std_c)
            )
            secondary_sensor_temp_c = (
                temperature_c
                + self.config.sensors.secondary_bias_c
                + effects.secondary_sensor_bias_c
                + float(rng.normal(0.0, self.config.sensors.secondary_noise_std_c))
            )
            sensor_discrepancy_c = abs(primary_sensor_temp_c - secondary_sensor_temp_c)
            sensor_history.append(primary_sensor_temp_c)

            delay_steps = int(
                round(
                    (self.config.loop.response_delay_s + effects.additional_response_delay_s)
                    / self.config.time_step_s
                )
            )
            delayed_index = max(0, len(sensor_history) - 1 - delay_steps)
            delayed_temp_c = sensor_history[delayed_index]
            control_signal = _clamp(
                self.config.loop.control_gain * max(delayed_temp_c - self.config.loop.target_temp_c, 0.0),
                0.0,
                self.config.loop.max_control_signal,
            )

            pump_efficiency = _clamp(
                self.config.loop.pump_efficiency * effects.pump_efficiency_multiplier,
                0.05,
                1.5,
            )
            exchanger_efficiency = _clamp(
                self.config.loop.exchanger_efficiency * effects.exchanger_efficiency_multiplier,
                0.05,
                1.5,
            )
            flow_noise_multiplier = 1.0 + float(rng.normal(0.0, self.config.sensors.flow_noise_std_pct))
            flow_rate_kg_s = max(
                0.1,
                self.config.loop.base_flow_rate_kg_s * pump_efficiency * (1.0 + control_signal) * flow_noise_multiplier,
            )
            heat_load_kw = self.config.loop.nominal_heat_load_kw + effects.heat_load_delta_kw

            record = LoopRecord(
                time_s=time_s,
                coolant_temp_c=temperature_c,
                heat_load_kw=heat_load_kw,
                flow_rate_kg_s=flow_rate_kg_s,
                pump_efficiency=pump_efficiency,
                exchanger_efficiency=exchanger_efficiency,
                control_signal=control_signal,
                primary_sensor_temp_c=primary_sensor_temp_c,
                secondary_sensor_temp_c=secondary_sensor_temp_c,
                sensor_discrepancy_c=sensor_discrepancy_c,
                active_faults=",".join(active_faults),
            )

            previous = history[-1] if history else None
            for monitor in self.monitors:
                events.extend(monitor.observe(self.config, record, previous, history))

            history.append(record)
            rows.append(record.to_row())

            if step == self.config.total_steps:
                break

            temperature_c = self._advance_temperature(record, dt)

        return SimulationResult(
            config=self.config,
            timeseries=pd.DataFrame(rows),
            events=events,
        )

    def save_raw_timeseries(self, output_path: str | Path) -> Path:
        """Convenience method for quick engine-only exports."""

        result = self.run()
        path = Path(output_path)
        result.timeseries.to_csv(path, index=False)
        return path

    def _advance_temperature(self, record: LoopRecord, dt: float) -> float:
        loop = self.config.loop
        thermal_capacity = loop.coolant_mass_kg * loop.heat_capacity_j_per_kgk
        heat_gain_c = (record.heat_load_kw * 1000.0 * dt) / thermal_capacity

        delta_temp_c = max(record.coolant_temp_c - loop.ambient_temp_c, 0.0)
        cooling_power_kw = (
            record.exchanger_efficiency
            * record.flow_rate_kg_s
            * loop.heat_transfer_coeff_kw_per_c_kg_s
            * delta_temp_c
        )
        cooling_drop_c = (cooling_power_kw * 1000.0 * dt) / thermal_capacity
        ambient_relax_c = loop.ambient_coupling * (loop.ambient_temp_c - record.coolant_temp_c) * dt

        next_temp_c = record.coolant_temp_c + heat_gain_c - cooling_drop_c + ambient_relax_c
        return max(loop.ambient_temp_c, next_temp_c)

