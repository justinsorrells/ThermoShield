from thermoshield.config.models import SimulationConfig
from thermoshield.simulation.engine import SimulationEngine


def test_pump_degradation_reduces_minimum_flow() -> None:
    baseline = SimulationConfig(scenario_name="baseline-flow", duration_s=80, time_step_s=1)
    degraded = SimulationConfig.model_validate(
        {
            **baseline.model_dump(mode="json"),
            "scenario_name": "pump-fault",
            "faults": [
                {"type": "pump_degradation", "start_time_s": 10, "duration_s": 30, "severity": 0.4},
            ],
        }
    )
    baseline_flow = SimulationEngine(baseline).run().timeseries["flow_rate_kg_s"].min()
    degraded_flow = SimulationEngine(degraded).run().timeseries["flow_rate_kg_s"].min()
    assert degraded_flow < baseline_flow


def test_sensor_drift_increases_discrepancy() -> None:
    config = SimulationConfig.model_validate(
        {
            "scenario_name": "sensor-fault",
            "duration_s": 50,
            "time_step_s": 1,
            "faults": [
                {
                    "type": "sensor_drift",
                    "start_time_s": 5,
                    "duration_s": 20,
                    "severity": 4.0,
                    "parameters": {"sensor": "secondary"},
                }
            ],
        }
    )
    result = SimulationEngine(config).run()
    assert result.timeseries["sensor_discrepancy_c"].max() > config.thresholds.sensor_discrepancy_c / 2

