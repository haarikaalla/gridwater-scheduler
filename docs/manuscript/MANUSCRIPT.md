# GridWater: Comparator-Relative Evaluation of Energy–Water Scheduling under Forecast Uncertainty

Haarika Alla

Research manuscript draft • 28 December 2026

Evidence snapshot: c9c0ff8a12d1137a6ec51269d1181fda0d6cf85f

## Abstract

Environmental scheduling can appear effective when it serves fewer jobs, compares against an inefficient power setting, or omits energy consumed while waiting. We investigate these confounders in GridWater, a simulator for joint grid-load, energy and water constraints. The evaluation combines public-input workload replay, synthetic stress tests, published GPU power profiles and comparator-relative accounting. A public task case recovers completion from 0/48 to 48/48 through combined-load calibration, but matches deterministic energy and water use rather than improving them. In a corrective synthetic study, adaptive calibration raises base-case completion from 60.89% to 99.11%, while heatwave completion falls to 3.35%; recovered tables lack the final raw execution archive. In 108 public-carbon device episodes, immediate power capping accounts for 33.67% modeled energy and water reduction relative to nominal execution. A separate, fully archived 252-episode comparison against immediate capping finds 3.44% average carbon reduction from a point-forecast guard, with carbon increases in 15 episodes. An uncertainty-box guard produces no additional savings and falls back in every episode. These findings do not establish the intended 5% joint-risk target at matched service. They support a narrower methodological conclusion: service matching, whole-reservation accounting and an efficient comparator are necessary to distinguish scheduling benefit from admission loss and existing power-management gains. All footprint outcomes are simulated; no measured facility savings or new statistical guarantee is claimed.

Keywords: sustainable computing; water-aware scheduling; forecast uncertainty; power capping; reproducibility; environmental accounting

## 1. Introduction

Flexible computing workloads can move across execution times, regions and power settings. Each decision changes more than the electricity carbon intensity experienced during execution. It may lengthen runtime, reserve an idle device, consume cooling water, displace other work or increase demand on a constrained grid. An environmentally attractive schedule must therefore be evaluated against the same useful service and a credible alternative action.

EcoSchedAI introduced carbon opportunity windows for deep-learning job scheduling using observed and predicted carbon intensity. [ecosched](https://doi.org/10.1007/s44163-026-02022-4) GridWater extends this research question to energy, consumptive water, admission conservatism and the incremental value of scheduling beyond power capping. It is a separate simulation study, not a reanalysis of EcoSchedAI's reported savings. Percentages from the two projects are not directly comparable because their workloads, allocation boundaries and references differ.

The motivating hypothesis is that calibrated, risk-aware joint scheduling can maintain grid-load and water-budget violations below a chosen rate, such as 5%, at a completion rate and cost comparable to simpler schedulers. A scheduler that attains zero violations by rejecting nearly all work does not satisfy that hypothesis. Nor does improvement over nominal power establish an advantage over immediate execution at an efficient power cap.

The contributions are an empirical diagnosis of conservative admission, an explicit separation of power-cap and shifting benefits, and a reproducible record of positive, negative and corrected findings. The central hypothesis remains unsupported. The strongest finding is that apparent environmental gains change materially when service, waiting energy and baseline efficiency are controlled. This is an evaluation and methodological contribution; a first-of-its-kind scheduling algorithm is not established.

## 2. Related work and research positioning

WaterWise already co-optimizes carbon and water through temporal and geographic flexibility, a mixed-integer formulation, scarcity weighting and delay/slack management. [waterwise](https://arxiv.org/html/2501.17944v2) Consequently, joint carbon–water optimization and scarcity weighting are not new contributions here. GridWater's strict-deadline comparator is an approximation: it changes normalization, workload profiles and queue handling and omits the history learner and embodied inventory. It cannot establish superiority over native WaterWise.

Li, Liu and Ding study temporal and spatial uncertainty in carbon forecasts and use sequential conformal intervals in load-shifting case studies. [uncertainty](https://arxiv.org/html/2407.02390v2) Uncertainty-aware carbon scheduling therefore also predates GridWater. The distinctive evaluation question here concerns the interaction of service admission, water budgets, grid-load limits and whole-reservation footprints relative to an efficient comparator; broader validation is still required.

Zeus optimizes GPU energy and runtime through power and job configuration. Its published measurements provide a hardware-grounded input profile, but transferring that profile is not a new measurement of GridWater workloads. [zeus](https://www.usenix.org/conference/nsdi23/presentation/you) Adaptive conformal inference is established prior art. [aci](https://proceedings.neurips.cc/paper/2021/hash/0d441de75945e5acbc865406fc9a2559-Abstract.html) Clipping adaptive error levels and saturating quantiles in an implementation does not automatically preserve the original theoretical guarantees. Conformal contextual robust optimization also addresses conservatism through richer uncertainty regions; uncertainty-set geometry alone is not a sufficient novelty claim. [cpo](https://proceedings.mlr.press/v238/patel24a.html)

Table 1. Research positioning relative to prior work.

| Work | Established scope | Boundary for GridWater |
| --- | --- | --- |
| EcoSchedAI (2026) | Carbon opportunity windows | Extend accounting; no direct cross-paper comparison |
| WaterWise (2025) | Carbon/water placement, scarcity and slack | Approximate comparator; no superiority claim |
| Li et al. (2024) | Sequential carbon uncertainty | Uncertainty-aware shifting is prior art |
| Zeus (2023) | GPU power/runtime optimization | Published profile; workload transfer assumed |
| Gibbs and Candès (2021) | Adaptive conformal inference | Modified implementation needs separate validation |
| Patel et al. (2024) | Conformal robust optimization | Conservatism reduction is established research |

The broader repository literature matrix includes WACE, probabilistic carbon-aware computing, 24/7 carbon-free scheduling, GCOS and coupled electricity–water planning. Review depth varies and is retained in the supplement. Restricted or partially inspected full texts remain a limitation. This is a targeted narrative review, not a systematic review or exhaustive novelty clearance. The next research contribution must be distinguished from this prior art before a stronger novelty statement is made.

## 3. System and environmental accounting

### 3.1 Fleet scheduling and combined-load calibration

Jobs have arrivals, resource requirements, durations and deadlines. Candidate placements select a region, start and operating mode. Forecasting modules estimate environmental quantities; calibration constructs bounds; regional evaluators and a coordinator enforce shared reservations. These are deterministic software controllers, not LLM agents or a trained multi-agent reinforcement-learning policy.

Let I(r,t) denote IT power, PUE(r,t) the facility-to-IT power ratio and B(r,t) background grid demand. Combined load is G(r,t) = B(r,t) + PUE(r,t) I(r,t). Candidates must respect capacity, deadlines and declared grid and water limits. Public electricity demand is a grid-pressure proxy, not transmission-congestion telemetry.

Separate worst-case bounds for background demand and PUE can combine extremes that do not occur together. Combined-load calibration instead evaluates the affine expression B + PUE I at the endpoints of a declared feasible IT-load interval, jointly with water intensity. It can reduce conservatism, but both empirical coverage and service must be assessed. Replanning and overlapping decisions mean forecast-block coverage does not automatically imply a fleet-day risk guarantee.

![Figure 1. Archived GridWater architecture. Forecasts, uncertainty bounds, regional scheduling and coordination form a research simulation pipeline; no production controller is demonstrated.](../../results/checkpoint-development-v1/figures/architecture.png)

Figure 1. Archived GridWater architecture. Forecasts, uncertainty bounds, regional scheduling and coordination form a research simulation pipeline; no production controller is demonstrated.

### 3.2 Energy, carbon and water boundaries

With interval duration Δt, facility energy is Σ PUE(r,t) I(r,t) Δt. Direct cooling-water consumption is Σ WUE(r,t) I(r,t) Δt. Electricity-related consumption is Σ EWIF(r,t) PUE(r,t) I(r,t) Δt. Carbon is the sum of facility energy multiplied by the corresponding electricity carbon intensity, with units converted to kilograms. PUE already includes non-IT overhead; adding cooling energy again would double count it.

Withdrawal and consumption are separate quantities and are never added together. Scarcity-weighted water impact is also distinct from physical litres. A catchment stress index is not an hourly allocation of available water. The data-center catchment cannot be assumed to locate the watersheds of all electricity generators supplying it.

Table 2 distinguishes published values from their assumed transfer to hypothetical sites. The indirect water factor is derived from a technology-specific literature estimate, not the actual Great Britain generation mix. [macknick](https://doi.org/10.1088/1748-9326/7/4/045802) Historical assumed coefficients remain archived as baselines. Analyst-selected sensitivity endpoints are not described as published confidence intervals.

Table 2. Physical inputs. Full source URLs and sensitivity endpoints: evidence/parameters.json.

| Quantity | Value / unit | Evidence and boundary |
| --- | --- | --- |
| PUE | 1.10 facility kWh/IT kWh | Published Google fleet value; site transfer assumed |
| Consumptive WUE | 1.15 L/IT kWh | Published Google supporting-facility average; hourly site transfer assumed |
| Indirect water | 0.776009 L/facility kWh | Derived: 205 US gal/MWh × 3.785411784/1000; NGCC scenario |
| NGCC sensitivity | 0.492104–1.135624 L/kWh | Published 130–300 US gal/MWh; not GB mix |
| Standby | 0 / 20 / 100 W | Assumed dedicated-device scenarios |
| GPU curve | Seven V100 power modes | Published Zeus measurements; transfer assumed |
| Outcomes | kWh, L, carbon kg | Simulated/derived; no local facility measurements |

### 3.3 Dedicated-device reservation model

The device experiments use a separate accounting boundary. A device is reserved from arrival until completion, consumes standby power while waiting, executes at a chosen power profile, and is then released. With waiting time w, standby power P_idle, active power P_active and duration τ, allocated IT energy is P_idle w + P_active τ. This allocation must not be added to the fleet simulator's existing idle accounting.

The seven-mode published V100 curve is transferred to one hour of nominal work, an eight-hour deadline, up to six hours of delay and half-hour candidate steps. Standby scenarios are 0, 20 and 100 W. Equal nominal work is enforced; equal model accuracy or training utility is not measured. Hardware, model and batch-size transfer remain assumptions.

### 3.4 Comparator-relative carbon guard

The reference is immediate execution at the energy-minimizing power cap. Let e_t and e⁰_t be candidate and reference facility energy in bin t, and d_t = e_t − e⁰_t. For a single shared carbon realization c_t in [l_t,u_t], the exact interval-box upper bound on the carbon difference is:

U(d) = Σ[t: d_t ≥ 0] d_t u_t + Σ[t: d_t < 0] d_t l_t.     (1)

Each linear term is maximized at its upper endpoint for a nonnegative coefficient and its lower endpoint for a negative coefficient. Therefore, if U(d) ≤ 0 and the actual carbon vector lies inside the box, the candidate cannot increase modeled carbon relative to the reference. Energy and water must also remain at or below the reference, and deadlines are unchanged. This is elementary interval optimization, not a new statistical theorem.

The point guard sets the radius to zero. The box guard estimates it from completed, non-overlapping historical eight-hour error blocks, using only observations before arrival. Insufficient quantile rank triggers fallback. Rank correction alone does not establish coverage under dependence or distribution shift. Protection is conditional on the supplied carbon set and physical model being valid.

## 4. Experimental design and provenance

### 4.1 Development evidence

Table 3. Evidence map. Stages overlap; counts are not independent replication totals.

| Archive | Scope | Status |
| --- | --- | --- |
| checkpoint-development-v1 | 108 development runs | Historical diagnosis, sensitivity, scarcity |
| constraint + extended development | 119 runs; 17,585 eligible tasks | Development; unequal service and scenario capacity |
| lifecycle-development-v1 | 108 episodes × 5 policies = 540 | Public GB carbon, 2024; modeled device |
| reliable-study-v1 | 300 fleet runs plus extensions | Historical; some diagnostics superseded |
| reliable-study-v2-corrected | 300 fleet rows; 756 lifecycle rows | Recovered tables; final raw archive unavailable |
| comparator-guard-v1 | 252 episodes × 5 = 1,260 | Complete archived decisions; audited replay |
| pilot-validated / public-trace | Earlier pilot results | Historical context, not final confirmation |

Stages reuse inputs and sometimes seeds; their counts must not be added and interpreted as independent replications. No final untouched confirmatory study is reported. Corrective replay repairs existing evaluations; previously inspected periods remain development data.

Public fleet replay transforms eligible successful single-instance Alibaba GPU2020 tasks and combines them with EIA electricity and NOAA weather inputs for hypothetical sites. Three windows contain 17,585 eligible tasks. These are not complete dependency-aware jobs or three independent environmental seasons. Capacity, inferred deadlines and station-to-site mappings are scenario choices.

Aqueduct 4.0 supplies annual catchment stress for station-proxy joins; its CC BY 4.0 source and methodology are recorded. [aqueduct](https://www.wri.org/research/aqueduct-40-updated-decision-relevant-global-water-risk-indicators) Alternative scarcity-to-budget rules are sensitivity scenarios, not verified utility allocations. EIA and NOAA attribution, Alibaba's directory-specific CC BY 4.0 attribution, the Zeus licence and source hashes are preserved. External raw trace archives are not redistributed in the manuscript bundle.

The first device study uses Great Britain carbon estimates for January, April and July 2024. The later comparator study uses three 28-day windows starting in January, April and July 2025, each with 21 historical days followed by seven evaluation days. Four arrivals per evaluation day and three standby values yield 252 matched-work episodes; five policies yield 1,260 simulations. This is one-grid public-input replay, not live forecast-vintage reconstruction or multi-region facility measurement. Historical publication latency and revisions are not independently reconstructed.

### 4.2 Metrics and inference

Completion is completed/offered work and accompanies resource outcomes. Equal fleet task counts do not ensure equal completed task mix or GPU work. A joint violation day has at least one modeled region violating the grid or water limit; it is not a site-day, individual forecast error or 12-hour coverage event.

Device reductions are mean paired-episode percentages, 100(1 − X_method/X_reference), with the comparator identified in every table. They are not ratios of aggregate totals. Negative reduction means an increase. Carbon-harm counts preserve episodes with higher carbon even when the mean improves.

The corrected synthetic suite uses ten paired seeds, 100–109, with 14 test days each. Archived paired bootstrap intervals, exact sign-flip tests and Holm corrections use the declared within-scenario family. These quantify synthetic-seed variability, not uncertainty across real climates. Binomial day-level intervals require independent days and are descriptive for serial traces. Overlapping public episodes are dependent; independent-episode confidence intervals and p-values are not asserted.

### 4.3 Corrections and audit boundaries

Corrected runtime buffers use disjoint historical jobs completed before evaluation instead of test-job residuals. Coverage is evaluated through the actual biased wrapper at a common horizon. Executions extending beyond the observation window are not silently counted as completed, and actual deadline misses remain recorded.

The corrected reliability archive was recovered from saved per-stage tables after workspace interruptions. Its final raw hourly and placement archive is unavailable, so only table-consistency checks are possible. Scalability reuses v1 values. By contrast, the public comparator archive preserves compressed decision records, source snapshots, hashes and numerical tables; its accounting audit passed. These evidence classes are not interchangeable.

## 5. Results

### 5.1 Admission recovery does not establish resource saving

In the small public case, the original variable-joint method completes 0/48 tasks; combined-load calibration and deterministic scheduling both complete 48/48 using 59.874 kWh and 32.093 L. This is service recovery, not an energy or water advantage at matched service.

Across three large public windows, combined-load calibration completes 199, 212 and 244 tasks, compared with 4, 8 and 9 for variable-joint and 242, 222 and 265 for deterministic scheduling. Offered task counts are 5,774, 4,762 and 7,049. Raw resource differences cannot be interpreted as savings without controlling the substantial service mismatch. Small-public coverage of 2/4 blocks also does not support nominal 95% coverage.

![Figure 2. Public-window outcomes. Differences in admitted work prevent interpreting raw resource reductions as matched-service savings. Original tables and run identifiers are retained in the supplement.](../../results/constraint-development-v1/figures/public_windows.png)

Figure 2. Public-window outcomes. Differences in admitted work prevent interpreting raw resource reductions as matched-service savings. Original tables and run identifiers are retained in the supplement.

### 5.2 Adaptive calibration: base-case gain and stress failures

Table 4. Corrected synthetic means. C: constraint-joint; A: adaptive AR1–ACI. Ten paired seeds, table-only provenance.

| Stress | C done % | A done % | A viol. % | A kWh | A water L |
| --- | --- | --- | --- | --- | --- |
| base | 60.89 | 99.11 | 0.00 | 365.42 | 182.43 |
| heatwave | 59.06 | 3.35 | 0.00 | 147.16 | 102.98 |
| demand-spike | 3.39 | 6.38 | 0.00 | 137.92 | 81.36 |
| forecast-bias | 98.12 | 100.00 | 0.00 | 367.57 | 182.70 |
| tight-water | 60.89 | 99.06 | 0.00 | 365.21 | 182.27 |
| regional-outage | 58.26 | 96.74 | 7.14 | 359.51 | 180.02 |

Adaptive AR1–ACI raises base-case completion by 38.214 percentage points relative to constraint-joint; the archived seed-bootstrap 95% interval is 32.945–43.751 points, with Holm-adjusted p = 0.015625. This supports a substantial admission improvement under the base synthetic model, not universal robustness.

Heatwave completion falls to 3.35%, versus 59.06% for constraint-joint, despite 95.7% diagnostic block coverage. Under demand spikes, adaptive completion is 6.38%, whereas deterministic scheduling completes all work with 13.57% joint-day violations. Zero observed adaptive violations do not establish a benefit at matched completion. During outages, adaptive violations reach 7.14%, exceeding the 5% target. Idle/background infeasibility remains in the event definition.

Corrected forecast-bias coverage is 47.14% for adaptive AR1–ACI. Earlier values obtained without evaluating the biased wrapper are superseded. High completion or zero observed violations cannot validate a miscalibrated prediction interval. The central claim is therefore not supported across these conditions.

![Figure 3. Corrected synthetic fleet safety and completion. These recovered tables lack final raw execution records. The embedded “fresh seeds” label is inherited from v1; corrective evaluation reused the seeds. Low resource use with low completion is not equal-service efficiency.](../../results/reliable-study-v2-corrected/figures/fleet_safety_completion.png)

Figure 3. Corrected synthetic fleet safety and completion. These recovered tables lack final raw execution records. The embedded “fresh seeds” label is inherited from v1; corrective evaluation reused the seeds. Low resource use with low completion is not equal-service efficiency.

### 5.3 Whole-reservation accounting changes the conclusion

All 108 lifecycle episodes satisfy the same nominal-work deadline. Selecting a low predicted execution-intensity window while ignoring waiting increases average allocated energy/water by 54.72% and carbon by 46.12% relative to immediate nominal execution. Carbon increases in 54/108 episodes. Including waiting in the objective reduces the damage but still raises energy/water by 2.42%, with 0.78% mean carbon reduction and 12 harmful episodes.

Table 5. Mean paired reductions against immediate nominal execution. Negative values mean increases.

| Method | Done % | Energy % | Water % | Carbon % | Harm |
| --- | --- | --- | --- | --- | --- |
| immediate-nominal | 100.00 | 0.00 | 0.00 | 0.00 | 0/108 |
| carbon-window-nominal | 100.00 | -54.72 | -54.72 | -46.12 | 54/108 |
| lifecycle-carbon-nominal | 100.00 | -2.42 | -2.42 | 0.78 | 12/108 |
| immediate-capped | 100.00 | 33.67 | 33.67 | 33.69 | 0/108 |
| joint-budget-capped | 100.00 | 32.77 | 32.77 | 34.69 | 0/108 |

Immediate capping yields 33.67% modeled energy/water and 33.69% carbon reduction. Joint-budget capped scheduling yields 32.77%, 32.77% and 34.69%. Against their common nominal baseline, shifting adds approximately 1.00 percentage point of carbon reduction while surrendering about 0.90 point of energy/water reduction. Most apparent benefit is attributable to the published power curve, not scheduling.

![Figure 4. Whole-reservation reductions against immediate nominal execution; all 108 episodes complete. Constant coefficients make energy and water percentage reductions identical, so they are not independent validations.](../../results/lifecycle-development-v1/figures/energy_water_carbon.png)

Figure 4. Whole-reservation reductions against immediate nominal execution; all 108 episodes complete. Constant coefficients make energy and water percentage reductions identical, so they are not independent validations.

### 5.4 Incremental benefit beyond capping is limited

Table 6. Public comparator study: mean paired reductions against immediate capping. No independent-episode confidence interval claimed.

| Method | Done % | Energy % | Water % | Carbon % | Harm |
| --- | --- | --- | --- | --- | --- |
| immediate-nominal | 100.00 | -50.76 | -50.76 | -50.83 | 252/252 |
| immediate-capped | 100.00 | 0.00 | 0.00 | 0.00 | 0/252 |
| joint-nominal-budget | 100.00 | -0.71 | -0.71 | 3.25 | 18/252 |
| point-comparator-guard | 100.00 | 0.00 | 0.00 | 3.44 | 15/252 |
| box-comparator-guard | 100.00 | 0.00 | 0.00 | 0.00 | 0/252 |

All five methods complete 252/252 episodes in the public comparator experiment. The point guard preserves modeled energy and water and reduces carbon by 3.435% on average, but increases carbon in 15/252 episodes. The nominal-budget method reduces carbon by 3.248% while increasing energy/water by 0.706%, with 18 harmful episodes.

The box guard returns immediate capping in all 252 episodes, giving zero additional savings and zero harm. Observed eight-hour error-box coverage is 80/81 complete horizons. Three partial end-of-source horizons are excluded only from the coverage denominator, not scheduling outcomes. This dependent diagnostic and complete fallback do not demonstrate a useful 95% risk-controlled improvement.

A structural explanation is that constant PUE/water factors and energy-minimizing immediate capping leave little room for extra waiting energy. Positive standby power can exhaust the energy budget; at zero standby, uncertainty can still prevent a certified advantageous shift. This interpretation motivates better uncertainty and physical models but does not establish their future effectiveness.

![Figure 5. Incremental reductions against immediate capping at 100% nominal-work completion. The point guard's average benefit coexists with harmful episodes; the box guard provides no additional improvement. Full decision records are archived.](../../results/comparator-guard-v1/figures/incremental_footprints.png)

Figure 5. Incremental reductions against immediate capping at 100% nominal-work completion. The point guard's average benefit coexists with harmful episodes; the box guard provides no additional improvement. Full decision records are archived.

### 5.5 Water trade-offs, sensitivity and scarcity

Fixed water coefficients make water proportional to energy in the main device experiments. The 33.67% water reduction is therefore derived from the energy change, not an independent validation of a cooling intervention. Published alternatives for PUE, WUE and electricity-water intensity change resource estimates and feasibility in the earlier sensitivity study. All parameter and sensitivity tables are included in the supplement.

A synthetic diurnal-WUE experiment breaks proportionality. Carbon-focused weighting reports 34.38% carbon, 30.84% water and 33.48% energy reduction. Balanced weighting gives 31.88%, 34.11% and 33.67%; water-focused weighting gives 32.11%, 34.41% and 33.67%. These illustrate objective trade-offs, not measured hourly cooling or a validated Pareto frontier. Scarcity impact also depends on location and budget rules; no scenario allocation is established as a real watershed entitlement.

### 5.6 Runtime, ablation, scalability and failure accounting

The corrected historical q90 buffer gives zero recorded overruns and deadline misses at 100% completion, compared with 3.81% actual deadline misses without buffering and 3.10% with a unit buffer. This remains a simulated-duration experiment with table-only corrected provenance. The internal reservation model uses realized durations and does not validate a production observation/dispatch mechanism.

Terminal-water reservation gives 86.67% completion without the reserve and 86.55% with it, with zero water violations in both; a meaningful benefit is not demonstrated. Earlier ablations also examine calibration, risk constraints, coordination, caching, capping and replanning. Public tasks do not receive fabricated cache identities. The evidence does not support claiming every component is necessary.

Repeated dense/streaming scaling covers 100, 300 and 600 jobs, 3, 6 and 12 regions, and three repeats per cell. All nine cells match completed job IDs. These are reused v1 host-specific timings. An earlier single-run 1,000-job, 12-region comparison changes runtime from 16.662 to 10.509 seconds, a 1.59× ratio, not a repeated-runtime estimate. Greedy scheduling has no certified optimization gap; bounded candidate memory does not imply bounded history or output storage.

Recovered fleet tables retain 35,488 non-optimal/non-heuristic solve statuses. This aggregate is not automatically a count of numerical crashes, but absent raw logs it cannot be fully diagnosed. Failures, infeasible cases and status fields remain in the bundle rather than being silently removed.

## 6. Discussion: practical energy and water preservation

The results support a practical evaluation order: establish an efficient power configuration and useful-work target; account for the entire reservation; then assess shifting against that efficient reference. Report harmful episodes alongside averages. For water, validate time-varying consumptive coefficients and operational allocations before interpreting a proportional model as an independent optimization result.

At fleet level, safety and admission are inseparable. Better forecast coverage is insufficient if service collapses during heatwaves or demand spikes; high completion likewise cannot excuse hard-limit violations. A useful future method must show a service–risk improvement on the same workload and resources, including periods where background load is infeasible.

Operational integration should begin in read-only shadow mode with an existing scheduler, timestamped forecast vintages, measured task profiles, completion-quality targets, site cooling telemetry and operator-approved budgets. The optional read-only NVML bridge's recorded local attempt failed because pynvml was unavailable. No local GPU measurement or production actuation is demonstrated.

## 7. Limitations and confirmatory research requirements

Public task transformations omit full multi-task dependencies. Corrected adaptive fleet evidence is synthetic; the strongest archived device comparison covers one grid and one transferred power curve. Published fleet coefficients become assumptions at hypothetical sites. Annual scarcity is spatially approximate, indirect generation watersheds are unknown, and embodied impacts and causal facility savings are outside scope.

Forecast coverage, joint daily feasibility and comparator-relative harm are distinct events. Serial dependence, adaptive choices and modified calibration logic prevent direct transfer of nominal guarantees. Corrective seeds and inspected windows remain development data. Missing raw corrective records limit reproducibility. The approximate WaterWise comparator and incomplete full-text review of neighboring work prevent strong superiority or novelty claims.

Before final evaluation, freeze primary outcomes, matched-service criteria, new public windows, comparator resources, tuning budgets, dependence-aware inference and multiplicity families. Evaluate new periods once. Reproduce native WaterWise on compatible inputs, validate coefficients across independent sites, measure multiple hardware/workload profiles and preserve complete per-decision archives. Promote a component as a contribution only if its ablation demonstrates a meaningful benefit.

## 8. Conclusion

GridWater provides an end-to-end research simulator and explicit accounting for sustainable workload scheduling. Combined-load calibration recovers service in some cases but does not resolve stress robustness. Published-profile capping explains most modeled energy and water reduction. Scheduling beyond capping offers modest average carbon benefit with harmful episodes; the tested uncertainty box removes both harm and additional savings by falling back completely.

The defensible contribution is a reproducible evaluation of these trade-offs and failure modes. The intended joint-risk claim at matched service remains unproven. Progress toward operational energy and water preservation requires independent public validation, realistic site/workload measurements and uncertainty control that remains useful rather than merely conservative.

## Data availability and declarations

Code, configurations, source registers, archived results and reproduction scripts are available at https://github.com/haarikaalla/gridwater-scheduler. The title page identifies the evidence snapshot. The accompanying inventory records SHA-256 hashes. The complete supplement preserves every CSV table and figure panel, with original vector variants and recorded evidence in the ZIP. Corrected table-only reliability evidence is distinguished from fully archived comparator records. No new simulation was executed to manufacture a manuscript result.

Author affiliation, corresponding-author contact, funding, conflicts of interest, contributions and any required AI-assistance disclosure must be confirmed before submission. No coauthors, institution, funding award or ethics approval is inferred. This is a research draft for scientific review, not a declaration of journal acceptance or completed Q1 readiness.

## References

Alla, Haarika, K. Madhura, and Shweta S. Aladakatti. ‘A carbon aware job scheduling framework for data center sustainability using deep learning training.’ Discover Artificial Intelligence 6 (2026), article 813. https://doi.org/10.1007/s44163-026-02022-4.

Jiang, Yankai, Rohan Basu Roy, Raghavendra Kanakagiri, and Devesh Tiwari. ‘WaterWise: Co-optimizing Carbon- and Water-Footprint Toward Environmentally Sustainable Cloud Computing.’ PPoPP (2025). https://doi.org/10.1145/3710848.3710891.

Li, Amy, Sihang Liu, and Yi Ding. ‘Uncertainty-Aware Decarbonization for Datacenters.’ HotCarbon (2024). https://arxiv.org/abs/2407.02390.

You, Jie, Jae-Won Chung, and Mosharaf Chowdhury. ‘Zeus: Understanding and Optimizing GPU Energy Consumption of DNN Training.’ NSDI (2023), 119–139. https://www.usenix.org/conference/nsdi23/presentation/you.

Gibbs, Isaac, and Emmanuel Candès. ‘Adaptive Conformal Inference Under Distribution Shift.’ Advances in Neural Information Processing Systems 34 (2021). https://proceedings.neurips.cc/paper/2021/hash/0d441de75945e5acbc865406fc9a2559-Abstract.html.

Patel, Yash P., Sahana Rayan, and Ambuj Tewari. ‘Conformal Contextual Robust Optimization.’ Proceedings of Machine Learning Research 238 (2024), 2485–2493. https://proceedings.mlr.press/v238/patel24a.html.

Macknick, J., R. Newmark, G. Heath, and K. C. Hallett. ‘Operational water consumption and withdrawal factors for electricity generating technologies: a review of existing literature.’ Environmental Research Letters 7 (2012), 045802. https://doi.org/10.1088/1748-9326/7/4/045802.

Kuzma, S., et al. ‘Aqueduct 4.0: Updated Decision-Relevant Global Water Risk Indicators.’ World Resources Institute (2023). https://doi.org/10.46830/writn.23.00061.
