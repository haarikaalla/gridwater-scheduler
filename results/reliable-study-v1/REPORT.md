# GridWater Reliability Benchmark v1

Completed in 394.0 s. All fleet runs are **simulations** on 10 fresh paired seeds (`100–109`, 14 test days each). Lifecycle runs replay **archived official NESO Great Britain carbon snapshots** with the published Zeus V100 power curve; water coefficients and site capacities remain modeled scenarios.

## 1. Causal Forecaster Comparison (Mean across 10 seeds)

| Stress | Forecaster | Overall MAE | BG MAE | PUE MAE | WUE MAE | BG Bias |
|---|---|---:|---:|---:|---:|---:|
| base | seasonal_naive | 0.1441 | 0.3875 | 0.0167 | 0.0282 | 0.0008 |
| base | seasonal_mean | 0.1102 | 0.2970 | 0.0127 | 0.0210 | 0.0016 |
| base | seasonal_ewma | 0.1136 | 0.3059 | 0.0131 | 0.0218 | 0.0014 |
| base | residual_ar1 | 0.1136 | 0.3060 | 0.0131 | 0.0218 | 0.0013 |
| heatwave | seasonal_naive | 0.1506 | 0.3875 | 0.0252 | 0.0391 | 0.0008 |
| heatwave | seasonal_mean | 0.1375 | 0.2970 | 0.0487 | 0.0669 | 0.0016 |
| heatwave | seasonal_ewma | 0.1300 | 0.3059 | 0.0349 | 0.0493 | 0.0014 |
| heatwave | residual_ar1 | 0.1262 | 0.3060 | 0.0286 | 0.0440 | 0.0013 |
| demand-spike | seasonal_naive | 0.1568 | 0.4255 | 0.0167 | 0.0282 | -0.0629 |
| demand-spike | seasonal_mean | 0.1628 | 0.4546 | 0.0127 | 0.0210 | -0.2802 |
| demand-spike | seasonal_ewma | 0.1435 | 0.3958 | 0.0131 | 0.0218 | -0.1874 |
| demand-spike | residual_ar1 | 0.1426 | 0.3929 | 0.0131 | 0.0218 | -0.1822 |

## 2. Fleet Safety & Completion (10 seeds × 14 test days = 140 site-window days/scenario)

| Stress | Method | Completion % | Energy kWh | Water L | Joint Day Viol. % | Block Cov. % | Solver s |
|---|---|---:|---:|---:|---:|---:|---:|
| base | deterministic | 100.00 | 367.63 | 182.83 | 0.71 | 95.7 | 0.282 |
| base | variable-joint | 55.04 | 246.94 | 131.55 | 0.00 | 95.7 | 0.139 |
| base | constraint-joint | 60.89 | 261.10 | 137.73 | 0.00 | 98.6 | 0.155 |
| base | adaptive-ewma-aci | 99.11 | 365.43 | 182.43 | 0.00 | 96.1 | 0.302 |
| base | adaptive-ar1-aci | 99.11 | 365.42 | 182.43 | 0.00 | 96.1 | 0.342 |
| heatwave | deterministic | 100.00 | 413.36 | 253.17 | 0.71 | 88.6 | 0.278 |
| heatwave | variable-joint | 51.79 | 268.12 | 173.52 | 0.00 | 88.6 | 0.132 |
| heatwave | constraint-joint | 59.06 | 288.91 | 184.92 | 0.00 | 91.4 | 0.150 |
| heatwave | adaptive-ewma-aci | 3.62 | 148.15 | 103.48 | 0.00 | 95.0 | 0.062 |
| heatwave | adaptive-ar1-aci | 3.35 | 147.16 | 102.98 | 0.00 | 95.7 | 0.118 |
| demand-spike | deterministic | 100.00 | 367.56 | 183.08 | 13.57 | 89.3 | 0.278 |
| demand-spike | variable-joint | 3.04 | 129.93 | 77.89 | 0.00 | 89.3 | 0.024 |
| demand-spike | constraint-joint | 3.39 | 130.60 | 78.23 | 0.00 | 92.1 | 0.026 |
| demand-spike | adaptive-ewma-aci | 6.43 | 138.16 | 81.47 | 0.71 | 93.6 | 0.067 |
| demand-spike | adaptive-ar1-aci | 6.38 | 137.92 | 81.36 | 0.00 | 93.6 | 0.122 |
| forecast-bias | deterministic | 100.00 | 367.63 | 182.83 | 0.71 | 95.7 | 0.287 |
| forecast-bias | variable-joint | 97.37 | 359.80 | 180.29 | 0.00 | 95.7 | 0.269 |
| forecast-bias | constraint-joint | 98.12 | 361.93 | 181.01 | 0.00 | 98.6 | 0.277 |
| forecast-bias | adaptive-ewma-aci | 100.00 | 367.57 | 182.70 | 0.00 | 96.1 | 0.310 |
| forecast-bias | adaptive-ar1-aci | 100.00 | 367.57 | 182.70 | 0.00 | 96.1 | 0.352 |
| tight-water | deterministic | 99.78 | 367.03 | 182.59 | 1.43 | 95.7 | 0.284 |
| tight-water | variable-joint | 55.04 | 246.94 | 131.55 | 0.00 | 95.7 | 0.141 |
| tight-water | constraint-joint | 60.89 | 261.10 | 137.73 | 0.00 | 98.6 | 0.157 |
| tight-water | adaptive-ewma-aci | 99.06 | 365.21 | 182.27 | 0.00 | 96.1 | 0.302 |
| tight-water | adaptive-ar1-aci | 99.06 | 365.21 | 182.27 | 0.00 | 96.1 | 0.346 |
| regional-outage | deterministic | 97.68 | 361.92 | 180.53 | 7.86 | 95.7 | 0.276 |
| regional-outage | variable-joint | 52.50 | 241.92 | 129.31 | 7.14 | 95.7 | 0.134 |
| regional-outage | constraint-joint | 58.26 | 255.79 | 135.34 | 7.14 | 98.6 | 0.150 |
| regional-outage | adaptive-ewma-aci | 96.74 | 359.51 | 180.02 | 7.14 | 96.1 | 0.295 |
| regional-outage | adaptive-ar1-aci | 96.74 | 359.51 | 180.02 | 7.14 | 96.1 | 0.338 |

## 3. Terminal Day-End Water Reservation Ablation

| reserve_terminal_water | Mean Completion % | Mean Water Viol. % | Mean Water Excess L |
|---|---:|---:|---:|
| False | 86.67 | 0.00 | 0.0000 |
| True | 86.55 | 0.00 | 0.0000 |

## 4. Runtime Uncertainty & Overrun Stress Test

| Policy | Mean Buffer | Completion % | Overrun Jobs / Completed % | Actual Deadline Miss % | Water Viol. % |
|---|---:|---:|---:|---:|---:|
| no-buffer | 0.00 | 100.00 | 41.19 | 3.81 | 0.00 |
| buffer-1 | 1.00 | 100.00 | 19.05 | 3.10 | 0.00 |
| causal-q90-buffer | 2.00 | 100.00 | 0.00 | 0.00 | 0.00 |

## 5. Dedicated-Device Lifecycle Extension (108 Matched-Work Episodes, NESO GB Carbon)

| Method | Energy Red. % | Modeled Water Red. % | Carbon Red. % | Mean Delay h | Carbon Harm |
|---|---:|---:|---:|---:|---:|
| immediate-nominal | 0.000 | 0.000 | 0.000 | 0.00 | 0/108 |
| carbon-window-nominal | -54.722 | -54.722 | -46.119 | 2.67 | 54/108 |
| lifecycle-carbon-nominal | -2.423 | -2.423 | 0.778 | 1.12 | 12/108 |
| immediate-capped | 33.671 | 33.671 | 33.691 | 0.00 | 0/108 |
| joint-budget-persistence | 32.768 | 32.768 | 34.688 | 0.98 | 0/108 |
| joint-budget-damped-robust | 33.243 | 33.243 | 34.207 | 0.60 | 0/108 |
| joint-budget-ewma-robust | 33.053 | 33.053 | 34.160 | 0.58 | 0/108 |

### Non-proportional Diurnal WUE Trade-Off Scenario

| Weight Profile | Mean Carbon Red. % | Mean Water Red. % | Mean Energy Red. % |
|---|---:|---:|---:|
| carbon-focused | 34.38 | 30.84 | 33.48 |
| balanced-carbon-water | 31.88 | 34.11 | 33.67 |
| water-focused | 32.11 | 34.41 | 33.67 |

## 6. Repeated Scalability & Memory (3 repeats/cell)

All 9 dense/streaming cells matched completed job IDs: **True**.

## Evidence Boundaries

- Fleet outcomes are simulated on synthetic scenarios; real facility PUE/WUE measurements, real transmission congestion, and local GPU NVML measurements remain external prerequisites for operational deployment.
- Adaptive Conformal Inference (Gibbs & Candes 2021) is established prior art; this benchmark validates its engineering reliability and trade-offs, not algorithmic novelty claims.
- Paired bootstrap CIs, exact sign-flip tests, and Holm-Bonferroni corrections are reported in `tables/statistical_tests.csv`.
