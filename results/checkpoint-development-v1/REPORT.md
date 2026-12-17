# Steps 1–3 development checkpoint

96 primary development simulations plus 12 sourced-water sensitivity simulations. All values are simulated with public inputs or synthetic inputs. No locally measured GPU/facility data. No final held-out evaluation was performed.

## Central claim

**Not supported.** The risk methods do not match deterministic completion on the original-coefficient public development replay. No variant is promoted. Zero violations over four days gives a two-sided 95% binomial upper bound of 60.24%, even before accounting for serial dependence; it cannot establish a 5% limit.

## Actual development results

| Case | Variant | Completed / offered | Energy kWh | Water L | Joint daily violations |
|---|---|---:|---:|---:|---:|
| synthetic-20 | deterministic | 48 / 48 | 85.4530 | 42.4910 | 0.000 |
| synthetic-20 | joint | 27 / 48 | 60.2342 | 32.7242 | 0.000 |
| synthetic-20 | family-budgets | 27 / 48 | 60.2635 | 32.6070 | 0.000 |
| synthetic-20 | rolling-joint | 29 / 48 | 63.2630 | 33.5898 | 0.000 |
| synthetic-20 | score-cvar | 27 / 48 | 60.2487 | 32.6599 | 0.000 |
| synthetic-21 | deterministic | 48 / 48 | 89.5186 | 44.3595 | 0.000 |
| synthetic-21 | joint | 22 / 48 | 58.6938 | 32.2860 | 0.000 |
| synthetic-21 | family-budgets | 17 / 48 | 52.7873 | 29.6355 | 0.000 |
| synthetic-21 | rolling-joint | 22 / 48 | 58.6938 | 32.2860 | 0.000 |
| synthetic-21 | score-cvar | 17 / 48 | 52.7873 | 29.6355 | 0.000 |
| synthetic-22 | deterministic | 48 / 48 | 90.5954 | 46.5559 | 0.000 |
| synthetic-22 | joint | 24 / 48 | 60.1526 | 32.5588 | 0.000 |
| synthetic-22 | family-budgets | 22 / 48 | 58.1513 | 31.9264 | 0.000 |
| synthetic-22 | rolling-joint | 22 / 48 | 58.1513 | 31.9264 | 0.000 |
| synthetic-22 | score-cvar | 22 / 48 | 58.1513 | 31.9264 | 0.000 |
| public-development | deterministic | 48 / 48 | 59.8618 | 32.0606 | 0.000 |
| public-development | joint | 0 / 48 | 34.8703 | 20.0997 | 0.000 |
| public-development | family-budgets | 0 / 48 | 34.8703 | 20.0997 | 0.000 |
| public-development | rolling-joint | 0 / 48 | 34.8703 | 20.0997 | 0.000 |
| public-development | score-cvar | 0 / 48 | 34.8703 | 20.0997 | 0.000 |

## Diagnosis

The original implementation already uses a joint maximum score across time, regions and variables, without a union bound. Equal family budgets are a separate Bonferroni-style allocation and need more calibration blocks. The rolling variant updates scores only after observations arrive. Score-CVaR uses a conservative tail-score envelope; it is not a full CVaR MILP.

| Case / variant | Idle-only point envelope infeasible | Idle-only calibrated envelope infeasible | Origins | Grid forecast bias kW | Grid margin kW |
|---|---:|---:|---:|---:|---:|
| synthetic-20__deterministic__base__base | 0 | 0 | 96 | -0.0074 | 0.0000 |
| synthetic-20__joint__base__base | 0 | 66 | 96 | -0.0074 | 1.8968 |
| synthetic-20__family-budgets__base__base | 0 | 68 | 96 | -0.0074 | 1.9495 |
| synthetic-20__rolling-joint__base__base | 0 | 57 | 96 | -0.0074 | 1.7858 |
| synthetic-20__score-cvar__base__base | 0 | 68 | 96 | -0.0074 | 1.9233 |
| synthetic-21__deterministic__base__base | 0 | 0 | 96 | -0.0251 | 0.0000 |
| synthetic-21__joint__base__base | 0 | 63 | 96 | -0.0251 | 1.7510 |
| synthetic-21__family-budgets__base__base | 0 | 70 | 96 | -0.0251 | 1.8411 |
| synthetic-21__rolling-joint__base__base | 0 | 63 | 96 | -0.0251 | 1.7510 |
| synthetic-21__score-cvar__base__base | 0 | 70 | 96 | -0.0251 | 1.7984 |
| synthetic-22__deterministic__base__base | 0 | 0 | 96 | 0.0129 | 0.0000 |
| synthetic-22__joint__base__base | 0 | 53 | 96 | 0.0129 | 1.6620 |
| synthetic-22__family-budgets__base__base | 0 | 57 | 96 | 0.0129 | 1.7456 |
| synthetic-22__rolling-joint__base__base | 0 | 57 | 96 | 0.0129 | 1.7685 |
| synthetic-22__score-cvar__base__base | 0 | 57 | 96 | 0.0129 | 1.6939 |
| public-development__deterministic__base__base | 0 | 0 | 96 | -0.0170 | 0.0000 |
| public-development__joint__base__base | 0 | 96 | 96 | -0.0170 | 3.4796 |
| public-development__family-budgets__base__base | 0 | 96 | 96 | -0.0170 | 4.4045 |
| public-development__rolling-joint__base__base | 0 | 96 | 96 | -0.0170 | 4.2503 |
| public-development__score-cvar__base__base | 0 | 96 | 96 | -0.0170 | 4.0962 |

A negative fixed-load resource bound makes the entire joint plan infeasible because candidate load coefficients are nonnegative. The added presolve records this condition and returns no assignments without relaxing the limit. Idle diagnostics isolate the forecast envelope; they are not a claim that every missed job has a unique causal explanation.

## Coefficients and sensitivity

See parameters_sources.csv. Published PUE 1.10 and consumptive WUE 1.15 are used as constant scenarios; neither validates hourly site-specific curves. Zeus contributes actual published average-power and epoch-time pairs, but assigning them to unknown trace tasks remains an assumption. The supplemental water study uses Macknick 2012 Table 2 NGCC tower factors 130/205/300 US gal/MWh converted to L/kWh; those are technology scenarios, not verified regional electricity mixes.

Withdrawal is estimated separately from consumption only when a fraction is specified. Unknown indirect withdrawals remain missing. They are not added to consumptive totals. Published direct water values and assumed hourly dynamics can materially change feasibility, so coefficient uncertainty is not a minor reporting issue.

## Scarcity

Official WRI Aqueduct 4.0 polygons uniquely cover all three NOAA station proxies. Licence: CC BY 4.0. Station coordinates represent hypothetical facilities, not the entire electricity balancing authority or actual data centers. Fixed, reciprocal and linear budget rules derive from an assumed 10 L/day reference. The budgets are scenarios, not hydrologically validated allocations. Stress-score-weighted direct litres are a screening metric, not a volumetric footprint; no watershed weighting is assigned to indirect water without generation geography.

## Strongest honest narrower claim

This simulator exposes how joint forecast envelopes and uncertain cooling coefficients can make fixed background operation appear infeasible, reducing service even when point-forecast scheduling completes the workload. Published coefficients and watershed joins make those modeling choices traceable; they do not establish real-world savings or superiority of risk-aware scheduling.

## Gate status and remaining weaknesses

- Step 1: diagnosis and development comparisons implemented; no successful variant retained. Full CVaR optimization, adaptive error-rate control, service-matching optimization and independent held-out validation remain.
- Step 2: source register, published-coefficient alternatives, measured-in-literature power profiles and sensitivities implemented. Site-specific cooling curves, regional generation water factors, idle/network measurements and fully sourced coefficients remain unresolved; this scientific gate is not passed.
- Step 3: verified catchment join and alternative budget experiments implemented. Real utility allocations, facility coordinates and generating-watershed joins remain unresolved; budget validity is conditional.
- Steps 4–9: not executed at this checkpoint. Thousands of tasks, independent seasons, full comparator review, novelty, final frozen protocol, ablations and scalability are still required.
- The prior conversation’s 135-run follow-up is not in upstream main and is not silently reconstructed.
- Current evidence supports an exploratory simulation/benchmark study or workshop contribution. It does not support a journal-readiness or Q1 claim.

## Reproduction and evidence

Raw run records, hourly accounting, unserved job IDs and solver outcomes are in run-records.tar.gz and supplement-run-records.json.gz. Configs, source/input hashes, plotted data and captions accompany them. Main records are immutable; the supplement manifest inventories added artifacts. Figures are static products of executed simulations, not a live data-center dashboard.

Pause here for the user’s requested Steps 1–3 approval before Step 4.
