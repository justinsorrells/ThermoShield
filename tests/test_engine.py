from thermoshield.config.models import SimulationConfig
from thermoshield.simulation.engine import SimulationEngine


def test_engine_produces_expected_number_of_steps() -> None:
    config = SimulationConfig(scenario_name="baseline-test", duration_s=20, time_step_s=1)
    result = SimulationEngine(config).run()
    assert len(result.timeseries) == 21


def test_heat_spike_increases_peak_temperature() -> None:
    baseline = SimulationConfig(scenario_name="baseline-test", duration_s=60, time_step_s=1)
    stressed = SimulationConfig.model_validate(
        {
            **baseline.model_dump(mode="json"),
            "scenario_name": "heat-spike-test",
            "faults": [
                {"type": "heat_spike", "start_time_s": 10, "duration_s": 20, "severity": 0.6},
            ],
        }
    )
    baseline_peak = SimulationEngine(baseline).run().timeseries["coolant_temp_c"].max()
    stressed_peak = SimulationEngine(stressed).run().timeseries["coolant_temp_c"].max()
    assert stressed_peak > baseline_peak

