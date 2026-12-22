# Extending EcoSchedAI with whole-run energy–water accounting

Prior work: [Alla, Madhura and Aladakatti, *A carbon aware job scheduling framework for data center sustainability using deep learning training*](https://doi.org/10.1007/s44163-026-02022-4), Discover Artificial Intelligence, 2026. The article presents carbon opportunity windows and compares immediate, rule-based and DQN scheduling. Sections 4.9 and 5.2 distinguish estimated energy/emissions, execution-time carbon intensity and absolute emissions including waiting. These motivate the extension; the earlier paper's reported percentages are not used as a directly comparable baseline here.

## Research question

**When does moving training into a lower-carbon window reduce the full allocated energy, water and carbon footprint, after accounting for waiting power and the power–runtime trade-off?**

GridWater retains its existing fleet scheduler, calibrated forecasts, regional bidding, caching, scarcity joins and archived experiments. The new `lifecycle` module adds a separate dedicated-device reservation model. A device is reserved from job arrival, consumes configurable standby power while waiting, trains at a published power-cap profile, and is released at completion. That allocation is not a claim about a facility that remains powered continuously. It must not be summed with the original fleet simulator's idle-energy term.

## What is implemented

- **Carbon-window comparator:** chooses the lowest predicted execution intensity with nominal power; ignores waiting in its objective.
- **Whole-run carbon comparator:** includes waiting carbon before selecting a nominal-power start.
- **Immediate power-cap comparator:** minimizes published-profile energy with no deferral. This identifies benefits from existing power management alone.
- **Joint-budget capped method:** enumerates feasible start/power options, enforces predicted energy, water and carbon no greater than immediate nominal execution, then minimizes predicted carbon. All options must meet the same deadline and nominal work requirement.
- **Causal public-data evaluation:** previous-day persistence is frozen at arrival. Future actual values are used only to score the selected decision. Retrospective provider forecasts are not treated as verified historical forecast vintages. Observation-time cutoffs are checked, but historical publication latency and later revisions of the actual series are not independently reconstructed; this is not an as-issued live replay.
- **Read-only measurement bridge:** optional NVML power sampling with timestamp validation, energy integration and explicit GPU-only scope. No power setting or workload is changed by the sampler.

This is a finite-candidate constrained optimizer, not a DQN, LLM or newly proven statistical method. A coordinator/controller architecture can be useful in a real system, but calling it agentic does not establish research novelty. There is no production actuator in this repository.

## Executed evidence

[The 540-run report](../../results/lifecycle-development-v1/REPORT.md) covers 108 matched-work episodes, each evaluated with five policies, using public Great Britain carbon estimates in January, April and July 2024. All complete within eight hours. Overlapping arrivals are not independent replications.

| Method | Mean energy reduction | Mean modeled water reduction | Mean carbon reduction |
|---|---:|---:|---:|
| Immediate nominal reference | 0% | 0% | 0% |
| Carbon-window nominal | −54.72% | −54.72% | −46.12% |
| Whole-run carbon nominal | −2.42% | −2.42% | 0.78% |
| Immediate power capping | 33.67% | 33.67% | 33.69% |
| Joint-budget capped | 32.77% | 32.77% | 34.69% |

Negative reduction means an increase. These are mean paired-episode percentages, not total facility savings. Most gains come from the published V100 power curve. The joint method adds about **1.00 percentage point** of mean carbon reduction compared with immediate capping, while giving up about **0.90 percentage point** of energy/water reduction. That modest incremental result must accompany the larger baseline-relative numbers.

Water is derived from constant published/transferred coefficients, so its reduction equals energy reduction in this model. It is **not an independent measurement or evidence of a realistic geographic water trade-off**. Dedicated-device standby, linear runtime scaling and applicability of the V100 profile remain assumptions. Three selected seasonal dates do not establish broad seasonal generalization or Q1 readiness. These exploratory results do not repair the earlier fleet experiment's 50% empirical forecast coverage.

## Evidence classes and boundaries

| Quantity | Class | Boundary |
|---|---|---|
| NESO historical `actual` carbon intensity | Published estimate from metered generation | Great Britain electricity; not facility emissions measurement |
| Zeus average V100 power and epoch time | Published hardware measurements | One workload/hardware profile; transfer to our workload is assumed |
| PUE 1.10 / consumptive WUE 1.15 | Published fleet values transferred to a scenario | Not measured GB site coefficients |
| Electricity-related water factor | Published NGCC technology scenario | Not verified GB generation mix or watershed impact |
| Standby 0 / 20 / 100 W | Assumed sensitivity values | Dedicated reservation only |
| Energy, water, carbon and completion in this study | Simulated/derived | Same nominal task per episode, with documented allocation |
| Local GPU power measurement | Unavailable in this environment | Failure/status recorded; no measured result substituted |

## Practical path and scientific gates

1. Run the read-only sampler during separately controlled workloads on available hardware. Record workload, model-quality target, repetitions and device identity locally. Measure CPU/host and facility boundaries separately if those claims are needed.
2. Compare capping curves across GPUs, models and batch sizes. Validate runtime extrapolation and equal useful work/model quality; do not assume the V100 curve transfers.
3. Add timestamped forecast snapshots with verified issuance/availability. Require region matching and reject stale/missing data before an eventual shadow scheduler proposes a start.
4. Obtain time-varying site water/cooling evidence and real utility allocation budgets. Evaluate water–energy trade-offs using those inputs rather than constant proportional coefficients.
5. Complete the prior-art gap review, independent validation and frozen final protocol. Keep public seasonal episodes here designated as development data forever. Do not promote the policy or claim deployment safety based on these results.

This extension strengthens the accounting, comparators and reproducibility of the research project. Its algorithmic novelty and suitability for a Q1 venue remain to be established; no journal acceptance is promised.
