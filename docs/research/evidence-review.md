# Research evidence review — 20 December 2026

The earlier 108-run checkpoint is merged into main. This stage adds **119 executed simulations**, **17,585 distinct eligible public tasks across three contiguous arrival windows**, three 1,000-task synthetic base cases, five stress scenarios, 19 comparator configurations, six component configurations and nine dense/streaming scaling pairs. Ten new figure types are generated as PNG/SVG/PDF. These are simulated development results, not measured facility savings or a final held-out study.

## What the new implementation changes

`ConstraintCalibrator` calibrates background + PUE × IT load at the endpoints of a declared feasible IT-load interval, jointly with consumptive WUE. Its affine envelope respects correlation between background and cooling errors instead of independently maximizing both. Endpoint bounds imply an intermediate-load bound by linear interpolation. The scheduler explicitly enforces the calibrated domain, retains global grid/water constraints and never repairs infeasibility by loosening limits.

`streaming-cooperative` creates region/time/mode candidates for one pending job at a time. Regional bidders offer feasible placements; one coordinator reserves resources atomically. This avoids the dense all-jobs-by-all-resources matrix. These are deterministic controllers: there is no LLM, trained agent policy, live telemetry or production deployment.

## Results that matter

Same streaming coordinator, same offered work and limits:

| Development workload | Offered | Deterministic completed | Original joint completed | Combined-load joint completed |
|---|---:|---:|---:|---:|
| Small public replay | 48 | 48 | 0 | 48 |
| Public window 0 | 5,774 | 242 | 4 | 199 |
| Public window 1 | 4,762 | 222 | 8 | 212 |
| Public window 2 | 7,049 | 265 | 9 | 244 |
| Synthetic seed 30 | 1,000 | 357 | 68 | 91 |
| Synthetic seed 31 | 1,000 | 355 | 144 | 144 |
| Synthetic seed 32 | 1,000 | 356 | 81 | 82 |

The small public deterministic and combined-load runs complete exactly the same 48 tasks with identical **59.87394 kWh and 32.09338 L**. That is restored service, **not additional energy/water savings**. The original joint run only incurs idle operation. Large public completion remains below 5% because the original small hypothetical sites were kept fixed; these are overload studies, not evidence of deployment capacity.

The empirical calibrated-event coverage is only **2/4 blocks (50%)** for both calibration methods on the small public case, despite a nominal 95% target. Realized violation days are zero there, but the two-sided 95% independent-binomial upper limit is 60.24%. Time dependence further limits interpretation. The central claim of <=5% violations at matched completion remains **unproven**.

Across the three large synthetic seeds, combined-load calibration improves completion over original joint by an average 0.8 percentage points (descriptive paired-bootstrap interval 0 to 2.3 points; exact sign-flip p=0.5, Holm-adjusted p=1). This does not establish a statistically reliable general benefit. Both have zero observed violation days in those three base cases. The point scheduler has violations on two of four days for seeds 31 and 32; it also completes much more work. This is an unequal-service risk trade-off, not superiority at matched service.

All nine scaling pairs preserve exactly the same completed task sets and energy totals. At 1,000 jobs/12 regions, scheduler runtime changes from **16.662 s to 10.509 s**, a single-run ratio of **1.59×**. One small case is slower with streaming. These are host-specific timings without repeated-runtime intervals. Candidate memory is bounded per job, but complete output logs and simulation history are not constant-memory.

## Energy and water mechanisms

| Technique | Why it may help | What is supported here |
|---|---|---|
| Time/region placement | Choose lower cooling/electricity water intensity within deadlines | Executed simulations; not measured savings |
| Published power-cap profiles | Trade longer runtime against lower GPU power | Zeus-derived profile scenarios and ablations; unknown trace-task transfer remains assumed |
| Model caching | Avoid repeated loading and network energy | Synthetic known identities only; no fabricated reuse for public tasks |
| Water budgets and scarcity | Limit direct water and expose catchment stress | Verified station-proxy Aqueduct joins; budgets remain scenario allocations |
| Combined-load calibration | Avoid unnecessary rejection caused by separate worst cases | Development service recovery; nominal risk target not validated |
| Regional coordination | Share capacity across sites while reserving atomically | Executed centralized replay; independent-site ablation available |
| Replanning | Respond to arrived tasks and realized water use | Hourly versus four-hour sensitivity; not a guarantee of daily safety |

Direct consumption, indirect consumption and withdrawals remain separate. The rolling optimizer covers the current planning horizon; it does not provide a formal terminal/day-end water guarantee. This must be addressed before claiming operational safety. Electricity demand proxies do not measure transmission congestion. No local GPU was available for NVML measurements.

## Evidence locations

- [45 calibration/generalization/stress runs](../../results/constraint-development-v1/REPORT.md), [tables](../../results/constraint-development-v1/tables), [figures](../../results/constraint-development-v1/figures).
- [74 comparator/ablation/scaling runs](../../results/extended-development-v1/tables/main_results.csv), [figures](../../results/extended-development-v1/figures).
- [Paired statistics and service matching](../../results/development-analysis-v1/tables), [coverage/regional figures](../../results/development-analysis-v1/figures).
- Raw run IDs, placements, hourly accounting, missed tasks and solver outcomes are in each study's `records.tar.gz`. Per-record checksums are retained in its manifest.
- [WaterWise deviations](waterwise-deviations.md), [gap review](novelty-review.csv), [development protocol](constraint-development-protocol.md).

## Research decision

Retain combined-load calibration as an experimental option, not the default. Reject the claim that this stage proves the target joint risk or lower resource use at matched completion. The strongest current claim is: **joint calibration of combined grid load can reduce admission conservatism in documented public-input simulations, while a streaming coordinator reproduces dense greedy decisions with lower runtime in most tested settings.** General conformal decision optimization and agent coordination are prior art; novelty of this particular combination is not established.

The project now supports a reproducible exploratory methods/benchmark study. Q1 submission readiness remains unestablished. More plots alone will not resolve the gaps below.

## Remaining acceptance gates

- [ ] Establish a contribution beyond prior conformal optimization, WaterWise and GCOS; complete the closest-paper review, including restricted full texts. The gap table records partial inspection honestly.
- [ ] Validate the risk event under serial dependence, distribution shift and rolling decisions; add terminal daily-water accounting without removing hard limits.
- [ ] Tune any revised method only on a declared validation period, then freeze it. No newly inspected development period can become held-out later.
- [ ] Obtain realistic workload/site resource ratios, full multi-task job/dependency handling, independent environmental seasons and runtime uncertainty.
- [ ] Demonstrate risk/cost benefits at matched completion and comparable completed GPU work; publish failures and null results.
- [ ] Reproduce the native WaterWise artifact on compatible inputs. The strict-deadline comparator here is explicitly approximate.
- [ ] Replace remaining cooling/site/grid-water assumptions with applicable facility or regional evidence; validate scarcity-to-budget rules with an actual allocation basis.
- [ ] Freeze a final protocol with sufficient independent windows/seeds, power/effect-size rationale, paired tests and multiplicity correction. Run final held-out tests once, after the requested review checkpoint.
- [ ] Add repeated scalability timings, memory measurement, solver-gap distributions and fault-handling validation. A heuristic has no certified optimality gap.
- [ ] Before real deployment: read-only shadow integration with telemetry and an existing scheduler, hardware interlocks, measured task-power profiles and operator review. No deployment or real-world savings is claimed here.

## Rebuild and verification

```bash
python -m pip install -r requirements-research.lock
python scripts/rebuild_next_stage.py --output runs/next-stage-rebuild
```

This downloads missing pinned inputs, prepares the development scenario, runs the two experiment suites, creates figures/tables, audits/archives raw records and runs unit tests. Raw inputs remain outside Git. Rebuilds can differ in timing and solver tie choices; archived original results remain immutable. Final held-out runs are deliberately outside this command.

To audit the published runs without rerunning them:

```bash
python scripts/audit_development_study.py results/constraint-development-v1 results/extended-development-v1
PYTHONPATH=src python -m unittest discover -s tests -v
```
