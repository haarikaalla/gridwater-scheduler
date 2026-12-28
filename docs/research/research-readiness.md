# Evidence review after the correctness and comparator extension

## What is complete

The repository has a runnable simulation pipeline with forecasting, calibration, scheduling, water/energy accounting, public-input replay, comparator experiments, tests, source hashes and figures. Earlier archives are preserved. The corrected reliability archive was recovered from saved per-stage tables after workspace restarts; its final raw hourly/placement records are unavailable. Its validation is limited to table consistency. The public comparator archive retains complete records and passed its raw audit. The latest corrective study fixes test-job leakage in runtime buffer calibration and evaluates deliberately biased forecasts through their actual issued wrapper. It also distinguishes execution extending past the observation window from completed work.

The new public comparator study evaluates 1,260 reservations across three 28-day GB carbon windows with disjoint historical prefixes and seven-day evaluation portions. It compares identical nominal work against immediate power capping. All methods complete 252/252 episodes within deadlines. These are development simulations, not facility measurements or final confirmatory tests.

## What the new evidence establishes

The point guard preserves modeled energy and water relative to immediate capping and averages 3.435% lower carbon, but carbon increases in 15/252 episodes. The uncertainty-box guard produces no additional carbon savings and falls back in all 252 episodes. The existing nominal-budget scheduler averages 3.248% lower carbon than capping but increases energy/water by 0.706% on average, with carbon harm in 18/252 episodes.

These results do not establish that a robust method outperforms immediate capping. The strongest current statement is that explicit comparator-relative accounting exposes when apparent environmental gains are attributable to power capping and when forecast-based shifting introduces harm. The full-box guard is too conservative on these inputs. Its conditional algebraic bound is valid for the specified set, but no new statistical guarantee or novelty claim follows.

## Remaining research gates

| Gate | Status and required evidence |
|---|---|
| Central <=5% risk claim at matched completion | Not established. Heatwave and demand-spike service collapse and outage violations remain important failure cases. Separate infeasibility under idle/background load from failures induced by scheduling; preserve both in reporting. |
| New scientific contribution | Not established. ACI, robust interval counterparts, power capping and carbon/water scheduling are prior art. Complete the existing full-text gap review and identify a contribution beyond integrating these methods. |
| Public generalization of improved fleet calibration | Pending. The corrected fleet suite is synthetic; public carbon microbenchmarks are one geographic grid and do not replace public multi-region workload tests. |
| Physical coefficient validation | Partial. Published profiles are transferred to hypothetical workloads; water coefficients and diurnal WUE scenarios are not observed site telemetry. Measure or validate these against independent data. |
| Equal useful work | Nominal service is matched in the device study. Actual training-quality equivalence and comparable served task mixes in fleet tests remain to be demonstrated. |
| Comparator fidelity | WaterWise remains an approximation. Native artifact reproduction and equal information/tuning/resources remain necessary for a strong comparative claim. |
| Final protocol | Pending review. The current correction and public guard runs are exploratory. Freeze endpoints, windows, tuning budget, dependence-aware inference and success/failure criteria before final runs. |
| Deployment | Not claimed. A read-only GPU sampler exists, but no measured facility savings or production control is demonstrated. |

## Limits of the reliability implementation

- Terminal water reservation extrapolates a forecast margin beyond the calibrated decision horizon; it is not a proven day-end safety guarantee.
- ACI uses clipped adaptive alpha and a finite maximum on saturated quantiles. The original ACI theorem cannot automatically be asserted for this implementation.
- The common coverage diagnostic requests joint upper bounds from each issued calibrator wrapper, including the deterministic comparator; deterministic scheduling itself uses point forecasts. Daily violation events combine all modeled sites (fleet-days), not independent site-days.
- Binomial day-level intervals assume independence; serial dependence requires different inference. The paired synthetic seed analyses have ten independent generator seeds, not ten independent real climates. Holm correction is currently within each scenario's declared comparison family.
- Runtime execution is simulated with realized durations in internal reservation arrays after dispatch. This is an idealized overrun model, not a validated online duration-observation system. The new historical calibration fix does not remove this separate modeling limitation.
- The terminal-water ablation has not demonstrated a meaningful benefit in the recorded v1 scenarios. Keep it as an engineering option, not a headline contribution.

## Next scientific decision

Do not add an agent framework merely to create a novelty label. Prioritize identifying uncertainty structure that permits useful environmental improvement at a fixed service target, and evaluate it on independent public workloads with defensible physical models. A future comparator-relative method must improve on both the point guard's harmful episodes and the interval guard's complete fallback; tune on validation data only.

The evidence currently supports an exploratory simulation and methodological trade-off study. It does not justify declaring the project Q1-ready. A Q1 submission would require a convincing original contribution, stronger generalization and the reviewed final evaluation. Journal acceptance cannot be guaranteed by completing code or increasing the number of plots.
