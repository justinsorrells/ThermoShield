"""Pydantic configuration models for ThermoShield."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class LoopConfig(BaseModel):
    """Nominal thermal loop parameters."""

    nominal_heat_load_kw: float = Field(default=300.0, gt=0.0)
    ambient_temp_c: float = 25.0
    initial_temp_c: float = 57.0
    target_temp_c: float = 58.0
    coolant_mass_kg: float = Field(default=220.0, gt=1.0)
    heat_capacity_j_per_kgk: float = Field(default=4180.0, gt=1.0)
    base_flow_rate_kg_s: float = Field(default=6.0, gt=0.1)
    pump_efficiency: float = Field(default=1.0, gt=0.05, le=1.5)
    exchanger_efficiency: float = Field(default=0.92, gt=0.05, le=1.5)
    heat_transfer_coeff_kw_per_c_kg_s: float = Field(default=1.05, gt=0.01)
    ambient_coupling: float = Field(default=0.0015, ge=0.0, le=0.1)
    control_gain: float = Field(default=0.05, ge=0.0, le=1.0)
    max_control_signal: float = Field(default=1.2, ge=0.0, le=3.0)
    response_delay_s: float = Field(default=5.0, ge=0.0)


class SensorConfig(BaseModel):
    """Sensor behavior and default bias/noise settings."""

    primary_noise_std_c: float = Field(default=0.0, ge=0.0)
    secondary_noise_std_c: float = Field(default=0.0, ge=0.0)
    secondary_bias_c: float = 0.4
    flow_noise_std_pct: float = Field(default=0.0, ge=0.0, le=0.5)


class ThresholdConfig(BaseModel):
    """Monitoring thresholds used by safety-style checks."""

    temperature_warning_c: float = 68.0
    temperature_critical_c: float = 75.0
    low_flow_warning_kg_s: float = 4.0
    sensor_discrepancy_c: float = 5.0
    recovery_band_c: float = Field(default=3.0, gt=0.0)
    stable_window_s: float = Field(default=20.0, gt=0.0)
    stable_gradient_c_per_s: float = Field(default=0.025, gt=0.0)

    @model_validator(mode="after")
    def validate_threshold_order(self) -> "ThresholdConfig":
        if self.temperature_warning_c >= self.temperature_critical_c:
            raise ValueError("temperature_warning_c must be below temperature_critical_c")
        return self


class FaultConfig(BaseModel):
    """Fault definition used by the strategy-based fault injection layer."""

    type: Literal[
        "pump_degradation",
        "sensor_drift",
        "heat_spike",
        "cooling_efficiency_degradation",
        "delayed_response",
    ]
    start_time_s: float = Field(default=0.0, ge=0.0)
    duration_s: float | None = Field(default=None, gt=0.0)
    severity: float = Field(default=0.0, ge=0.0)
    parameters: dict[str, Any] = Field(default_factory=dict)


class SweepParameter(BaseModel):
    """Parameter path and numeric range for grid or Monte Carlo runs."""

    path: str
    min_value: float
    max_value: float
    steps: int | None = Field(default=None, ge=2)

    @field_validator("path")
    @classmethod
    def validate_path(cls, value: str) -> str:
        if "." not in value:
            raise ValueError("parameter paths must use dotted notation such as 'loop.nominal_heat_load_kw'")
        return value

    @model_validator(mode="after")
    def validate_bounds(self) -> "SweepParameter":
        if self.max_value < self.min_value:
            raise ValueError("max_value must be greater than or equal to min_value")
        return self


class BatchConfig(BaseModel):
    """Batch execution settings for parameter sweeps or Monte Carlo experiments."""

    mode: Literal["grid", "monte_carlo"] = "grid"
    runs: int | None = Field(default=None, ge=1)
    parameters: list[SweepParameter] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_batch(self) -> "BatchConfig":
        if not self.parameters:
            raise ValueError("batch.parameters must contain at least one parameter range")
        if self.mode == "grid" and any(parameter.steps is None for parameter in self.parameters):
            raise ValueError("grid batch mode requires steps for every parameter")
        if self.mode == "monte_carlo" and self.runs is None:
            raise ValueError("monte_carlo batch mode requires runs")
        return self


class SimulationConfig(BaseModel):
    """Top-level simulation scenario definition."""

    scenario_name: str
    description: str = ""
    duration_s: float = Field(default=180.0, gt=0.0)
    time_step_s: float = Field(default=1.0, gt=0.0)
    random_seed: int = 7
    loop: LoopConfig = Field(default_factory=LoopConfig)
    sensors: SensorConfig = Field(default_factory=SensorConfig)
    thresholds: ThresholdConfig = Field(default_factory=ThresholdConfig)
    faults: list[FaultConfig] = Field(default_factory=list)
    batch: BatchConfig | None = None

    @property
    def total_steps(self) -> int:
        return int(round(self.duration_s / self.time_step_s))

