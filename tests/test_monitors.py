from thermoshield.analysis.metrics import compute_run_summary
from thermoshield.config.models import SimulationConfig
from thermoshield.simulation.engine import SimulationEngine


def test_critical_temperature_monitor_triggers() -> None:
    config = SimulationConfig.model_validate(
        {
            "scenario_name": "critical-run",
            "duration_s": 90,
            "time_step_s": 1,
            "loop": {
                "nominal_heat_load_kw": 390,
                "base_flow_rate_kg_s": 4.9,
                "pump_efficiency": 0.85,
            },
            "thresholds": {
                "temperature_warning_c": 68,
                "temperature_critical_c": 72,
                "low_flow_warning_kg_s": 4.0,
                "sensor_discrepancy_c": 5.0,
                "recovery_band_c": 3.0,
                "stable_window_s": 20,
                "stable_gradient_c_per_s": 0.025,
            },
            "faults": [
                {"type": "heat_spike", "start_time_s": 10, "duration_s": 30, "severity": 1.0},
                {"type": "delayed_response", "start_time_s": 10, "duration_s": 30, "severity": 18},
            ],
        }
    )
    result = SimulationEngine(config).run()
    events = result.event_dicts()
    assert any(event["kind"] == "critical_temperature" for event in events)


def test_recovery_event_can_be_recorded() -> None:
    config = SimulationConfig.model_validate(
        {
            "scenario_name": "recovering-run",
            "duration_s": 120,
            "time_step_s": 1,
            "faults": [
                {"type": "heat_spike", "start_time_s": 10, "duration_s": 10, "severity": 0.3},
            ],
        }
    )
    result = SimulationEngine(config).run()
    summary = compute_run_summary(config, result.timeseries, result.event_dicts())
    assert "recovered" in summary
