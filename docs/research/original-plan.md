# GridWater Scheduler — requirements and build plan

15 December 2026. This document maps every numbered section of the supplied brief to a deliverable and acceptance condition. Planned work is not completed work. The Phase 1 review is a scoping/decision package, with explicitly unresolved full-text and dataset validation tasks.

## All numbered requirements

| Brief section | Treatment | Completion evidence / next gate |
|---|---|---|
| 1. Working title | Recommend Joint-Risk-Constrained Energy–Water Scheduling for Flexible AI Workloads | Provisional; revise after novelty and experiments |
| 2. Research role | Evidence-led interdisciplinary review | No promise of Q1 acceptance |
| 3. Problem | Energy/water/cost/carbon conflicts and uncertainty retained | Explicit accounting boundaries and simulated budgets in review |
| 4. Central question | Narrow to joint grid/water risk with energy–water trade-offs | Select direction A/B/C |
| 5. Secondary questions | RQ1, RQ5–RQ9 in core; RQ2–RQ4 conditional extensions | All mapped below |
| 6. Hypotheses | Candidate falsifiable comparisons retained | Freeze numerical margins before final tests |
| 7. Literature review | Primary-source scoping review and search protocol delivered | Full-text/citation expansion still needed; not an exhaustive systematic review |
| 8. Gap matrix | 10 records × 25 columns delivered | Unknowns labelled; verify recent publisher-only methods before novelty claims |
| 9. Data/tools | Source/schema/licence/compatibility feasibility table delivered | Download and profile selected samples; lock coefficients and temporal joins |
| 10. Direction | A recommended; B/C compared with formulations and risks | User choice required by brief |
| 11. Architecture A–J | Proposed modules and acceptance tests below | Implementation after direction approval |
| 12. Simulation | Counterfactual trace-driven discrete-event model | Event/resource/energy conservation checks; no deployment claim |
| 13. Baselines | All 13 accounted for below | Common inputs, constraints, tuning and feasibility policies |
| 14. Metrics | Full metric contract below | Units, denominator and aggregation in output schema |
| 15. Experiments | E1–E20 mapped below | Preregister core vs exploratory outcomes |
| 16. Ablations | All eight proposed components tracked | Remove unjustified components; compare interactions selectively |
| 17. Statistics | Paired/block-aware design in review | Pilot then frozen replication count, intervals and correction |
| 18. Mathematics | Three design skeletons delivered | Final notation, pseudocode, assumptions, complexity and feasibility proof/checks pending |
| 19. Implementation | CPU-first modular Python design | Resource checks, dependency lock, meaningful unit/integration tests |
| 20. Figures | Output-driven figure plan below | Generate from real runs only; SVG/PDF plus underlying CSV |
| 21. Results review | Planned evidence and failure report | Approval checkpoint after completed experiments |
| 22. Repository | Proposed name gridwater-scheduler; private | No remote created/pushed; prepare validated local package first |
| Phase 4. Journal readiness | Scope suggestions only | Verify all listed journals, rankings and policies after results; manuscript requires explicit request |

## Research questions and hypotheses

| Question | Planned test | Hypothesis / failure interpretation |
|---|---|---|
| RQ1 uncertainty | Deterministic vs calibrated joint-risk at equal resources | H1 may fail under drift or model error |
| RQ2 coordination | Centralized vs independent vs cooperative, matched inputs | H2 concerns concentration and overhead; no claim of beating a global optimum |
| RQ3 cache | Cold/warm/eviction and locality-conflict scenarios | H3 may fail when transfer or cache retention costs dominate |
| RQ4 GPU power | Several published workload-specific profiles | H5 may fail through slowdown/idle overhead |
| RQ5 weather/cooling | Seasonal weather and cooling sensitivity | Report model uncertainty separately from observations |
| RQ6 adaptation | Causal rolling horizon vs fixed scheduling | H6 may fail when migration or rescheduling cost dominates |
| RQ7 trade-offs | Energy–water Pareto sweeps with carbon/cost/performance | H4 is not assumed; no guaranteed simultaneous improvement |
| RQ8 generalization | Held-out season, period, site and workload subset | Report failures and recalibration needs |
| RQ9 burden shifting | Maximum regional normalized burden and concentration | Fairness may raise total energy/water; report trade-off |

## Build sequence and module acceptance

1. **Resolve evidence and data contracts.** Complete remaining competitor full-text checks, obtain small source samples, verify licences/checksums and required columns. Record synthetic/estimated fields. Freeze the first geographical/time window and accounting units.
2. **Build deterministic simulation and accounting.** Jobs, queues, non-preemptive execution, heterogeneous resources, deadline/admission policy and cooling. Check conservation, zero-load/idle cases, overlapping-job capacity and kW/kWh conversion. All algorithms consume the same simulator interface.
3. **Add reference schedulers.** FCFS/EDF/round-robin and single-objective placement; deterministic joint MILP with a tiny enumerated instance used to validate feasibility/objective. Expose solver status and time limit.
4. **Forecast and calibrate.** Chronological features, naive/quantile forecast baselines, calibration, simultaneous path coverage and shift checks. Test that held-out observations cannot influence decisions.
5. **Add risk-constrained rolling horizon.** Capacity and cumulative water constraints, exogenous uncertainty sets, risk target, fixed in-progress jobs and explicit infeasibility. Validate exact small instances and intentionally impossible cases.
6. **Run pilot and freeze protocol.** Assess compute cost and variability; finalize repetitions, primary outcomes, practical margins and ablations without tuning on final tests.
7. **Evaluate optional extensions separately.** Cache, regional cooperation, GPU modes and fairness only when justified and identifiable. Do not mark a missing feature “implemented” merely because an interface exists.
8. **Run final experiments and audit results.** Reproduce from a fresh environment, retain all failures, compute uncertainty intervals and publish figures tied to run manifests.
9. **Present results for the brief's approval checkpoint.** Compare contributions to competitors and enumerate remaining limitations.
10. **Prepare and publish repository after authorization.** Clean source, attribution, documentation, tests, lockfile, run manifests and dataset scripts; remote write only when approved. Assess journals afterward; do not draft a manuscript without request.

Proposed package modules: data, forecasts, uncertainty, accounting, simulator, schedulers, baselines, evaluation and CLI. Optional modules: coordination, cache and power. Proposed directories also include tests, configs, docs, scripts and results manifests. These are design names; project code has not been created.

| Architecture component | Core or extension | Required verification |
|---|---|---|
| A. Environmental forecasts | Core | Lag-only features; chronology; compare naive/statistical/ML baselines |
| B. Uncertainty | Core | Marginal vs simultaneous coverage; width/pinball; dependence and shift |
| C. Cooperative agents | B/C extension | Actual regional decisions/messages; equal-information centralized comparison; latency/bytes |
| D. Cache | B/C extension | Compatible objects, capacity, eviction, expiry, transfer cost; no training KV-cache reuse |
| E. Optimization | Core | Feasibility, objectives, solver gap; joint event defined explicitly |
| F. Thermal/cooling | Core model with sensitivity | PUE/WUE denominators; weather dependence; direct/indirect water separation |
| G. GPU power | Conditional extension | Published compatible profiles; runtime slowdown; no linear-energy assumption |
| H. Adaptation | Core minimal rolling horizon; advanced recovery extension | Budget carryover; causal arrivals; migration/checkpoint costs |
| I. Regional fairness | Core reporting; optional constraint | Burden normalized by declared capacity/budget; max-region impact |
| J. Explanations | Core | Log selected region/start, objective components, binding constraints; rejected alternatives only if evaluated |

## Baseline inventory

| # | Baseline | Scope / qualification |
|---|---|---|
| 1 | FCFS | Common feasible placement and queue policy |
| 2 | EDF | Common resource/deadline semantics |
| 3 | Round robin | Skip infeasible placements explicitly |
| 4 | Electricity cost | Real verified tariff or clearly labelled assumed price scenario |
| 5 | Carbon | Same footprint boundary as joint method |
| 6 | Water | Separate total-water and scarcity-weighted objective variants |
| 7 | Grid | Declared load-cap/headroom proxy; no congestion claim |
| 8 | Cache | Conditional on cache extension and comparable reuse evidence |
| 9 | Deterministic joint | Same objectives/resources with point forecasts |
| 10 | Robust without agents | Standard uncertainty set; same risk/performance comparison |
| 11 | Independent regional | Fixed admission/routing rules; no hidden global information disadvantage |
| 12 | Published | WaterWise, WACE and suitable risk comparator; record every adaptation |
| 13 | Perfect environmental forecast | Identical objective/resources, future environmental truth only; solver limits still reported |

## Metric contract

| Family | Metric definitions required in implementation |
|---|---|
| Energy | Sum facility kWh; separate IT/cooling/network kWh; peak coincident kW at declared sampling interval |
| Grid | Background-plus-facility load/cap ratio; violated region-hours / eligible region-hours; positive excess kW and integrated excess kWh; joint horizon failure indicator |
| Water | Direct litres; indirect litres with generation accounting boundary; sum of basin-weight × litres as an explicitly indexed impact (not physical litres); exceeded budget litres and frequency per region-horizon |
| Carbon | Sum kWh × consistent kg CO2 or kg CO2e/kWh; do not call CO2-only coefficients CO2e |
| Regional burden | Per-site water/energy/excess; max normalized burden; workload-share concentration with normalization fixed before tests |
| Performance | Release-to-completion mean/median/p95/p99; queue delay; deadline misses / offered jobs including unserved; completed jobs per hour; resource-time utilization; SLA failures |
| Migration | Checkpoint/transfer/restart seconds, bytes and incremental energy; count both attempted and successful migrations |
| Cache | Hits / eligible requests; evictions per request or object event (label); loading seconds; transferred bytes; avoided recomputation only with valid compatible reuse; paired energy difference with/without cache |
| Economics | Energy and network cost under declared prices; sum operational cost; cost/completed job alongside rejected count; no unmeasured capital-cost claim |
| Algorithms | Wall-clock solver/coordination time; certified gap if available; infeasible fraction; peak process memory; messages/bytes; reschedules/hour; scaling with regions/jobs/horizon |
| Uncertainty | MAE; quantile pinball loss; empirical marginal/path coverage; interval width in each variable's units; observed-minus-target coverage; joint violation probability with dependence-aware interval; tail excess/CVaR |

No metric should be plotted without a documented denominator and evaluation population. Conservation checks must include idle consumption and whether transfer energy falls inside or outside the facility boundary.

## Experiments E1–E20

| ID | Experiment | Scope and deliverable |
|---|---|---|
| E1 | Overall baseline comparison | Core table with paired effects, runtime and infeasibility |
| E2 | Calibration | Core marginal/path coverage and width by horizon |
| E3 | Single vs joint objectives | Core energy–water/cost/carbon frontier |
| E4 | Coordination | B/C; centralized/independent/cooperative plus communication |
| E5 | Cache | B/C; cache-off/on under identical capacities and jobs |
| E6 | Power caps | Extension after profile verification; peak vs energy vs delay |
| E7 | Seasons/weather | Core; all available seasons, cooling sensitivity |
| E8 | Demand spikes | Core; controlled replay multiplier/burst with explicit synthetic labels |
| E9 | Forecast shift | Core; out-of-time plus labelled perturbation scenarios |
| E10 | Regional constraints | Core; grid and water budget sweeps; record synthetic limits |
| E11 | Failure/recovery | Extension; outage duration and recovery overhead declared |
| E12 | Scalability | Core; job/site/horizon/scenario scaling and timeouts |
| E13 | Fairness | Core reporting; optional constraints compared at equal demand |
| E14 | Oracle | Core; future environmental truth, matched policy/solver |
| E15 | Pareto frontier | Core; feasible and infeasible target ranges retained |
| E16 | Sensitivity | Core; alpha, horizons, slack, water coefficients and cooling |
| E17 | Repetitions/statistics | Core; pilot-based final repetition, paired block intervals |
| E18 | Generalization | Core; unseen period/site/workload; distinguish recalibration |
| E19 | Locality conflicts | B/C; warm-cache region vs greener/cooler region |
| E20 | Infeasibility | Core; impossible load/deadline/budget tests and explicit fallback |

## Ablation and figure checklist

Remove uncertainty calibration, risk constraints, cooperation, cache awareness, thermal awareness, GPU capping, adaptation and fairness constraints one at a time where present. Core A does not need all extensions merely to tick a box; excluded components must be reported as out of selected scope with the decision rationale. Use selected pairwise interactions, especially uncertainty × cooling and cache × migration, if affordable.

Required figure families: architecture/workflow; agent interaction only if implemented; optimization process; marginal and joint calibration; energy/water and violation comparisons; regional distribution; cache hits when valid; power/performance trade-offs when profiled; seasons; Pareto frontiers; ablations; scalability; intervals and failed scenarios. Architecture figures are design diagrams; result figures must be generated from experiment outputs. Store SVG/PDF, numeric CSV, caption, units, source/run IDs and generation command. No invented live deployment or study results.

## Reproducibility and phase approvals

The future repository must include source and implemented modules, baselines, configs, dataset download/preprocessing scripts, tests, figures and tables, mathematical formulation, architecture, README, environment specification, lockfile, CITATION.cff, data attribution, reproduction guide and limitations. A single smoke command must work without credentials using clearly labelled test fixtures. The full command must validate required datasets and fail clearly when unavailable; it must never silently substitute generated data for real experiments.

Run manifests must record config/hash, seed, data checksums, source revision, package versions, hardware, timings, solver status/gap, offered/completed jobs and all failures. Pin each experiment configuration. Keep raw restricted data and secrets out of Git. Respect upstream licences independently of the repository's code licence.

Phase 2 entry requires selection of A/B/C as requested in the uploaded brief. Phase 2 exit requires a results review and approval. Phase 3 allows preparation of a reviewable repository package, followed by the remote-creation/push approval required by the brief. The user may create the private repository after choosing the direction and share its URL. Do not infer permission to publish from preparation alone.

Phase 4 assesses Applied Energy, Energy and AI, IEEE Transactions on Sustainable Computing, IEEE Transactions on Cloud Computing, Future Generation Computer Systems, Sustainable Computing: Informatics and Systems, Sustainable Energy, Grids and Networks, and Information Fusion. For every recommendation record current scope, recent comparators, data/code policy and quartile with ranking system/category/year. Do not interchange SJR and JCR quartiles. No quartile or submission readiness has been established yet.

## Non-negotiable rules audit

| Rule | Enforcement |
|---|---|
| 1. No fabrication | No experiments/results created in this phase; future run provenance mandatory |
| 2. No unsupported novelty | Candidate gap explicitly provisional; unresolved competitors listed |
| 3. No acceptance guarantee | No Q1/acceptance claim |
| 4. Label simulation | Counterfactual replay, budgets, deadlines and derived coefficients identified |
| 5. Assumptions/limits | Review and per-run manifests |
| 6. Negative outcomes | Include failed hypotheses and adverse scenarios |
| 7. Leakage | Chronology, horizon purge, frozen test, no future runtime feature |
| 8. Fair baselines | Common inputs, feasibility, resources and tuning |
| 9. Avoid unnecessary complexity | A first; justified extensions only |
| 10. Licences/provenance | Selected-source manifest; unresolved data not approved for redistribution |
| 11. No concealed failures | Failed-run index and solver status |
| 12. No secrets | Environment credentials excluded; no raw secrets in logs |
| 13. No manuscript yet | Research planning documents only |
| 14. Phase gates | Direction/results/remote approval preserved |
| 15. Decision log | D01–D08 in review; append implementation decisions |
| 16. Traceable results | Data/config/code/run IDs on every output |
| 17. Hypotheses vs conclusions | Explicit separation in results report |
| 18. Focused contribution | Narrow joint-risk energy–water question recommended |
