# ThermoShield Batch Comparison

- Baseline: baseline
- Worst case: monte-carlo-thermal-stress__run-001__nominal-heat-load-kw-324.697__pump-efficiency-0.935__exchanger-efficiency-0.803
- Run count: 10
- Runs with warnings: 1
- Runs with critical events: 0
- Mean peak temperature: 63.91 C
- 95th percentile peak temperature: 65.81 C
- Mean minimum flow: 5.64 kg/s
- Minimum safety margin: 8.90 C

## Fault Frequency

- heat_spike: 7 runs
- cooling_efficiency_degradation: 1 runs
- pump_degradation: 1 runs
- delayed_response: 1 runs
- sensor_drift: 1 runs

## Ranked Scenarios

- monte-carlo-thermal-stress__run-001__nominal-heat-load-kw-324.697__pump-efficiency-0.935__exchanger-efficiency-0.803: risk 34.2, peak 66.10 C, delta peak 5.67 C, min flow 5.61 kg/s, safety margin 8.90 C
- monte-carlo-thermal-stress__run-004__nominal-heat-load-kw-313.535__pump-efficiency-0.895__exchanger-efficiency-0.843: risk 33.5, peak 65.46 C, delta peak 5.03 C, min flow 5.37 kg/s, safety margin 9.54 C
- pump-degradation: risk 32.0, peak 64.98 C, delta peak 4.55 C, min flow 5.27 kg/s, safety margin 10.02 C
- monte-carlo-thermal-stress__run-003__nominal-heat-load-kw-300.089__pump-efficiency-0.859__exchanger-efficiency-0.909: risk 30.2, peak 64.38 C, delta peak 3.95 C, min flow 5.16 kg/s, safety margin 10.62 C
- monte-carlo-thermal-stress__run-005__nominal-heat-load-kw-293.193__pump-efficiency-0.902__exchanger-efficiency-0.834: risk 27.6, peak 64.37 C, delta peak 3.94 C, min flow 5.41 kg/s, safety margin 10.63 C
