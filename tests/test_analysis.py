import pandas as pd

from thermoshield.analysis.comparison import compare_summaries
from thermoshield.analysis.metrics import compute_run_summary
from thermoshield.analysis.regression import run_regression_check
from thermoshield.config.models import SimulationConfig
from thermoshield.simulation.engine import SimulationEngine


def test_summary_metrics_capture_threshold_time() -> None:
    config = SimulationConfig.model_validate(
        {
            "scenario_name": "summary-run",
            "duration_s": 80,
            "time_step_s": 1,
            "faults": [
                {"type": "heat_spike", "start_time_s": 10, "duration_s": 20, "severity": 0.7},
            ],
        }
    )
    result = SimulationEngine(config).run()
    summary = compute_run_summary(config, result.timeseries, result.event_dicts())
    assert summary["peak_temp_c"] >= result.timeseries["coolant_temp_c"].iloc[0]
    assert summary["time_over_warning_s"] >= 0


def test_compare_summaries_identifies_worst_case() -> None:
    dataframe = pd.DataFrame(
        [
            {
                "scenario_name": "baseline",
                "peak_temp_c": 66.0,
                "min_flow_rate_kg_s": 5.5,
                "safety_margin_c": 9.0,
                "time_over_critical_s": 0.0,
                "warning_events": 0,
                "critical_events": 0,
            },
            {
                "scenario_name": "degraded",
                "peak_temp_c": 78.0,
                "min_flow_rate_kg_s": 3.8,
                "safety_margin_c": -3.0,
                "time_over_critical_s": 12.0,
                "warning_events": 2,
                "critical_events": 1,
            },
        ]
    )
    comparison, aggregate = compare_summaries(dataframe)
    assert aggregate["worst_case"]["scenario_name"] == "degraded"
    assert comparison.iloc[0]["scenario_name"] == "degraded"
    assert "risk_score" in comparison.columns
    assert aggregate["largest_peak_delta_c"] >= 0


def test_regression_baseline_passes_for_known_scenarios() -> None:
    results_df, aggregate = run_regression_check("configs/regression_baselines.json")
    assert not results_df.empty
    assert aggregate["all_passed"] is True
