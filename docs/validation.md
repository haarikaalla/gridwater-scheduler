# Validation and first experimental findings

Recorded 15 December 2026. These are actual executed **simulation** outputs, not invented performance targets or measured facility savings.

## Software validation

- Clean virtual-environment editable installation succeeded with locked dependencies.
- 20 unit/integration tests passed: quantile rank/sample size, causal forecast access, simultaneous calibration, LRU size/isolation, cache loading timing, accounting units, overlap/deadlines, daily budget carryover and day boundaries, infeasible-grid fallback, a small exact MILP check, cooperative reservations, power slowdown, regional cap, empty-load accounting, scenario tamper detection, statistics and serialization of violation events.
- An offline smoke run exercised six policies.
- The complete synthetic pilot executed **170 runs**: 17 policies × 10 paired seeds, three evaluation days and 48 offered jobs per seed. No run exceptions remained.
- The public-data replay executed **8 runs** over the same 48 selected tasks and four evaluation days. No run exceptions remained.
- Every optimization invocation retains status and available solver gap. An infeasible planning problem is a logged scientific outcome, distinct from a software exception.

The original development pilot had four output-serialization failures (NumPy booleans on violated-day events). That defect was fixed, regression-tested and the whole pilot rerun in a new directory. NOAA's deprecated download address produced HTML, so the importer was hardened and official NODD CSVs were used. No failed attempt was relabelled as a successful experiment.

## Synthetic pilot — selected means

| Policy | Completed / 48 | Energy kWh | Water L | Deadline miss fraction | Joint daily violation fraction |
|---|---:|---:|---:|---:|---:|
| deterministic | 48.0000 | 79.0865 | 39.1514 | 0.0000 | 0.0000 |
| robust | 21.4000 | 48.5377 | 26.5145 | 0.5542 | 0.0000 |
| joint-risk | 34.3000 | 63.0035 | 32.7444 | 0.2854 | 0.0000 |
| joint-cache | 34.8000 | 62.6255 | 32.2785 | 0.2750 | 0.0000 |
| cooperative | 35.3000 | 63.3847 | 32.6930 | 0.2646 | 0.0000 |
| adaptive-power | 34.8000 | 62.6197 | 32.2715 | 0.2750 | 0.0000 |
| oracle | 48.0000 | 78.9714 | 38.9910 | 0.0000 | 0.0000 |

Source: [summary CSV](../results/pilot-validated/summary.csv). All baseline rows, [paired exploratory intervals](../results/pilot-validated/paired_effects.json), [daily events](../results/pilot-validated/daily-events.csv) and [solver diagnostics](../results/pilot-validated/solver-log.csv) are retained.

**Interpretation:** the risk method is overly conservative in this scenario. Its apparent energy reduction comes with substantial unserved work and must not be called an efficiency gain. The deterministic joint method already has no observed joint daily violations in this small pilot. Therefore this experiment does not support H1 as an improvement over that baseline. The cache/coordination improvements are small and do not establish novelty or generalized effectiveness. The assumed power mode provides essentially no material benefit here.

## Public-source replay

| Policy | Completed / 48 | Energy kWh | Water L | Deadline miss fraction | Joint daily violation fraction |
|---|---:|---:|---:|---:|---:|
| edf | 48.0000 | 58.8129 | 29.2980 | 0.0000 | 0.0000 |
| deterministic | 48.0000 | 58.7653 | 29.0630 | 0.0000 | 0.0000 |
| robust | 0.0000 | 34.0957 | 17.7757 | 1.0000 | 0.0000 |
| joint-risk | 46.0000 | 57.7656 | 28.8882 | 0.0417 | 0.0000 |
| cooperative | 46.0000 | 57.7605 | 28.8699 | 0.0417 | 0.0000 |
| oracle | 48.0000 | 58.6944 | 28.5977 | 0.0000 | 0.0000 |

Source: [summary CSV](../results/public-trace/summary.csv), [source manifest](../results/public-trace/source-manifest.json), [scenario assumptions](../results/public-trace/scenario-metadata.json). Downloaded sources pass the recorded checksum checks. No raw datasets are committed.

This replay uses measured grid demand and weather plus trace task timing, but its facility energy/water outputs are simulated. The robust method completes no tasks because its envelope makes fixed load infeasible repeatedly; its remaining consumption is idle operation. That is an adverse result, not an environmental improvement.

## Calibration

The target block coverage is 0.90. Public replay observed coverage of all four test blocks, which is far too small a sample to certify 90% coverage. In synthetic seed 0, simultaneous coverage was only 2/3 despite near-perfect individual-variable coverage. See all [synthetic coverage records](../results/pilot-validated/coverage.json). This demonstrates why marginal coverage cannot be presented as joint scheduling safety.

## Next scientific decision

Keep deterministic joint optimization as the practical reference. Retain calibrated risk, cache, coordination and power as selectable experimental policies rather than claiming the most complex policy is best. A stronger contribution requires a tighter dependence-aware uncertainty model or explicit allocation of avoidable versus background risk, with service-level-matched evaluation. Do not tune the same pilot until it looks positive and call that a held-out result.

The code is ready for further experiments. The research is **not submission-ready**: site-specific coefficients, real scarcity mapping, exact published baselines, additional seasons/regions, and a frozen confirmatory protocol remain required.
