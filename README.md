# ThermoShield

ThermoShield is a Python-based engineering simulation and safety analysis toolkit for a simplified thermal loop. It is designed as portfolio-quality software tooling practice for simulation support, scenario management, fault injection, monitoring, batch experimentation, and analysis workflows that feel adjacent to mechanical, electrical, and reactor-adjacent engineering environments.

The physics are intentionally simplified. ThermoShield is not reactor software, not a validated plant model, and not suitable for safety-critical decisions. The value of the project is the software architecture, analysis pipeline, and engineering-tooling workflow.

## Why this project is relevant

- Simulates a configurable thermal control loop under nominal and degraded operating conditions.
- Supports YAML-driven scenarios, batch execution, and Monte Carlo-style parameter variation.
- Produces engineering-style outputs: threshold violations, event logs, manifests, comparison summaries, plots, and markdown reports.
- Uses modular Python package design, typed config models, CLI tooling, and tests.
- Tracks run provenance and supports regression checking for key reference scenarios.

## Architecture

```text
thermoshield/
  config/       Pydantic scenario models and loaders
  simulation/   Engine, fault strategies, monitors, batch expansion
  analysis/     Metrics, anomaly extraction, scenario comparison
  reporting/    CSV/JSON/Markdown exports and plots
  utils/        I/O and logging helpers
configs/        Example YAML scenarios
tests/          Pytest suite
outputs/        Generated run and comparison artifacts
```

### Design choices

- `FaultStrategy` pattern in `thermoshield/simulation/faults.py` keeps fault behavior modular and easy to extend.
- Observer-style monitors in `thermoshield/simulation/monitors.py` decouple simulation stepping from threshold logic.
- Saved artifacts allow `compare` and `report` commands to operate on persisted outputs instead of requiring reruns.
- Provenance manifests capture config hashes, seeds, CLI invocation, timestamps, and available git metadata for reproducibility.
- Regression baselines provide a repeatable way to detect simulation drift in key scenarios.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## CLI usage

Run one scenario:

```bash
python -m thermoshield.cli run-scenario --config configs/baseline.yaml --output-dir outputs
```

Run all configs in a folder, including Monte Carlo expansion:

```bash
python -m thermoshield.cli run-batch --config-dir configs --output-dir outputs
```

Compare all runs in a batch directory:

```bash
python -m thermoshield.cli compare --input outputs/batch-results
```

Refresh a report from a saved run:

```bash
python -m thermoshield.cli report --input outputs/baseline
```

Run the built-in regression validation:

```bash
python -m thermoshield.cli check-regression --baseline-file configs/regression_baselines.json
```

## Output artifacts

Each run writes:

- `timeseries.csv`
- `events.json`
- `summary.json`
- `manifest.json`
- `report.md`
- `plots/temperature_profile.png`
- `plots/flow_profile.png`

Batch comparison writes:

- `comparison.csv`
- `comparison.json`
- `comparison.md`
- `comparison.png`
- `comparison_distribution.png`
- `comparison_deltas.png`
- `manifest.json`

Batch roots also include:

- `batch_manifest.json`

Regression validation writes:

- `regression_results.csv`
- `regression_results.json`
- `regression_report.md`
- `manifest.json`

Sample artifacts generated from the included scenarios are checked in under `outputs/samples/`.

## Testing

```bash
pytest
```

## Example analyses

- Compare baseline operation against pump degradation and heat-spike scenarios.
- Use `sensor_drift.yaml` to demonstrate monitoring and discrepancy detection.
- Use `monte_carlo.yaml` to generate a small stress-test batch and rank worst-case cases.
- Use `check-regression` to verify that the reference scenarios still match expected summary behavior.

## Future improvements

- Add more detailed controller models and actuator saturation behavior.
- Support richer parameter sweeps and sensitivity analysis exports.
- Add optional C++ or Rust-backed kernels for higher-performance batch execution.
