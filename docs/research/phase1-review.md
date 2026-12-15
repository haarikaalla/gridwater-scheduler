# GridWater Scheduler — research decision review

Review date: 15 December 2026. Status: Phase 1 decision package; no project implementation or experiments performed.

## Recommendation and repository name

Recommended repository name: **gridwater-scheduler**. Suggested private-repository description: “Reproducible research on uncertainty-aware AI workload scheduling for energy efficiency, water sustainability, and grid-load risk.” Name availability in your GitHub account has not been checked; no repository has been created.

Recommended working title: **Joint-Risk-Constrained Energy–Water Scheduling for Flexible AI Workloads**. This is a provisional research direction, not a claim of established novelty.

Choose Option A as the core. Keep cooperative scheduling, caching and GPU power management as separately justified extensions. Energy consumption and water consumption are explicit optimization objectives, not merely reported side effects. Carbon, cost and deadline performance remain part of the evaluation.

The broad original combination substantially overlaps existing work. The defensible question is narrower: can a joint environmental uncertainty set and an explicitly defined risk budget improve grid-load and direct-water-budget compliance without excessive energy, water, cost or completion penalties?

## Review scope and confidence

This is a structured scoping review suitable for selecting a direction. It is **not an exhaustive systematic review or proof that no equivalent method exists**. Searches used two web indexes to locate primary papers, official repositories and official dataset pages. Several publisher pages were discoverable through indexed abstracts but blocked direct opening. Those records are retained as overlap warnings, with full-text verification pending. No claim is made that subscription databases, Crossref, OpenAlex, Semantic Scholar or Google Scholar were each exhaustively searched.

Inclusion: relevant primary research on geographical/temporal workload scheduling, environmental constraints, uncertainty, caching, cooling or power control; mainly 2022–2026, plus foundational WACE. Include relevant preprints, distinctly labelled. Exclusion: generic promotional pages, unrelated cache work, duplicates, unverified personal projects as novelty evidence, and papers outside the research scope. Search-engine relative publication ages were not used as reliable dates.

The companion CSV records 10 deliberately selected relevant records; it is not a PRISMA total. “Unverified” means missing evidence, not absence of the feature. Full bibliographic dates and method details remain unresolved for some recent publisher-only records.

### Search log

The following exact representative queries were executed on the review date, with follow-up primary-source opens and citation chasing:

1. WaterWise water carbon aware scheduling geographically distributed data centers paper github
2. chance constrained water carbon data center scheduling uncertainty conformal prediction
3. cache aware carbon water workload scheduling data centers multi agent
4. "Green scheduling for LLM workloads" DOI authors
5. data center joint water grid chance constraints scheduling uncertainty
6. EIA hourly electric grid monitor data API reuse public domain
7. WRI Aqueduct 4.0 data license monthly baseline water stress
8. site.ncei.noaa.gov integrated surface database global hourly data temperature dew point use constraints
9. site.cds.climate.copernicus.eu ERA5 hourly single levels 1940 licence
10. site.github.com alibaba cluster-trace-gpu-v2020 license
11. site.usgs.gov water data public domain streamflow water use data
12. site.fao.org aquastat database license CC BY water withdrawal
13. site.open-power-system-data.org time series license hourly data
14. site.entsoe.eu transparency platform data reuse licence API registration
15. Zeus understanding optimizing GPU energy consumption deep learning training NSDI 2023 github
16. data center water scheduling fairness uncertainty joint risk water carbon scheduling 2026
17. "Exploiting Spatio-Temporal Diversity for Water Saving" DOI

Screening decisions: include WaterWise, WACE and uncertainty papers as direct comparators; include GCOS as a strong overlap warning for Option B; include electricity–water robust planning as an overlap warning for Option C; include Zeus as a power-model source rather than a geographical scheduling baseline. Personal GitHub schedulers and secondary bibliographic aggregators were excluded as proof of novelty. Recent tail-risk and multi-microgrid papers surfaced in screening remain a follow-up queue, not fully reviewed evidence.

## Closest literature and implications

**P1 — WaterWise.** Yankai Jiang, Rohan Basu Roy, Raghavendra Kanakagiri and Devesh Tiwari; PPoPP 2025; DOI [10.1145/3710848.3710891](https://doi.org/10.1145/3710848.3710891). [Full text](https://arxiv.org/html/2501.17944v2), [code](https://github.com/LukeJYK/PPoPP25_WaterWise), [artifact](https://zenodo.org/records/14583915). MILP placement balances carbon and water, incorporates scarcity, transfer latency, history and slack management. Evaluation includes measured CPU-cluster execution and trace-driven workloads. It uses PuLP/GLPK; commercial solvers are not essential. Delay constraints can be softened, so claiming universal hard-deadline satisfaction would misrepresent it. The inspected formulation does not establish our proposed joint grid/water forecast-risk guarantee. Its CPU measurements cannot be relabelled as GPU measurements. Repository and archive licences differ in presentation: Apache-2.0 for repository code; CC BY 4.0 on the archive record. Check individual components before reuse.

**P2 — Uncertainty-Aware Decarbonization for Datacenters.** Amy Li, Sihang Liu and Yi Ding; 2024 HotCarbon workshop version identified in [full text](https://arxiv.org/html/2407.02390v2); arXiv DOI [10.48550/arXiv.2407.02390](https://doi.org/10.48550/arXiv.2407.02390). Quantifies carbon-forecast uncertainty using conformal prediction and studies temporal/spatial shifting. Therefore, “conformal prediction for green scheduling” is already established. A publisher DOI and official reproducible implementation were not verified in this review.

**P3 — A Conformal Prediction-Based Chance-Constrained Programming Approach for 24/7 Carbon-Free Data Center Operation Scheduling.** Yijie Yang, Jian Shi, Dan Wang, Chenye Wu and Zhu Han; 5 October 2025 preprint; [full text](https://arxiv.org/html/2510.04053v1), DOI [10.48550/arXiv.2510.04053](https://doi.org/10.48550/arXiv.2510.04053). Uses multivariable conformal quantile prediction and uncertainty-set-based chance-constrained scheduling for renewable uncertainty. This directly overlaps the proposed mathematical machinery. A distinction must concern the coupled grid/water event, policy selection and rolling-horizon evaluation, not merely replacing a carbon variable with a water variable. Its exchangeability conditions do not establish unconditional validity on arbitrary shifted time series. Peer-reviewed status and code were not verified.

**P4 — Green scheduling for LLM workloads with model and data reuse across geo-distributed data centers.** Hao Liu, Xiaonyu Hu, Ran Wang, Jie Hao, Qiang Wu and Hongke Zhang; publisher record in Digital Communications and Networks; DOI [10.1016/j.dcan.2025.11.006](https://doi.org/10.1016/j.dcan.2025.11.006). [Publisher](https://www.sciencedirect.com/science/article/pii/S2352864825001828). GCOS includes dual model/data caches, MACCS multi-agent reinforcement learning, cache migration and an execution-time predictor. Combining caching, multi-agent coordination, carbon and cost is therefore not a fresh contribution by itself. Indexed publisher abstract inspected; full text, precise publication date, code and dataset licences unverified. Treat the DOI's year as an identifier, not proof of final issue year.

**P5 — Carbon-Aware Computing for Data Centers with Probabilistic Performance Guarantees.** Sophie Hall, Francesco Micheli, Giuseppe Belgioioso, Ana Radovanović and Florian Dörfler; preprint initially 2024, version 3 dated 27 October 2025; [full text](https://arxiv.org/html/2410.21510v3), DOI [10.48550/arXiv.2410.21510](https://doi.org/10.48550/arXiv.2410.21510). Distributionally robust day-ahead load shaping and real-time placement already address risk-aware spatiotemporal scheduling. Google-load simulation is described. This is a stronger uncertainty comparator than a carbon-greedy rule alone. Final venue and code were not verified.

**P6 — Enhancing reliability of integrated electricity-water systems with data centers via decentralized robust planning considering decision-dependent uncertainties.** Chen Liang, Bo Zeng, Yueyi Lei, Zhu Wen and Jiayi Zhang; Applied Energy, 2026; DOI [10.1016/j.apenergy.2026.127574](https://doi.org/10.1016/j.apenergy.2026.127574). [Publisher](https://www.sciencedirect.com/science/article/pii/S0306261926002266). Indexed abstract describes tri-level robust infrastructure planning, coupled electricity/water systems and decentralized coordination. It makes “multi-agent electricity–water optimization under uncertainty” an unsafe novelty claim. Planning infrastructure differs from scheduling individual AI jobs, but the exact boundary requires full-text comparison. Code and data are unverified.

**P7 — WACE: Exploiting Spatio-Temporal Diversity for Water Saving in Geo-Distributed Data Centers.** Mohammad A. Islam, Kishwar Ahmed, Hong Xu, Nguyen H. Tran, Gang Quan and Shaolei Ren; IEEE Transactions on Cloud Computing; 2016 early-access DOI [10.1109/TCC.2016.2535201](https://doi.org/10.1109/TCC.2016.2535201), later issue year requires final publisher confirmation. [Author manuscript](https://nguyenhoangtran.github.io/papers/Atiqul_TCC_2015.pdf). Online geographic balancing/resource provisioning combines water, carbon and electricity cost under average-delay requirements and uses trace simulation. This foundational comparator rules out presenting joint water/carbon/cost optimization as new. Average delay is different from per-job deadlines. Source code not verified.

**P8 — Zeus: Understanding and Optimizing GPU Energy Consumption of DNN Training.** Jie You, Jae-Won Chung and Mosharaf Chowdhury; peer-reviewed NSDI 2023; [official paper page](https://www.usenix.org/conference/nsdi23/presentation/you), [official code](https://github.com/ml-energy/zeus), [research documentation](https://github.com/ml-energy/zeus/blob/master/docs/research_overview/zeus.md). Optimizes training configuration and GPU power with energy/time trade-offs. Supports workload-specific power modelling; it does not justify assuming that halving GPU power halves energy. A DOI was not verified. Profile artefact compatibility/licences must be checked before selection.

**P9–P10 — additional screening records.** [Chance-constrained electricity–computation co-optimization](https://doi.org/10.1016/j.apenergy.2025.126971) and [carbon-aware adaptive DRO](https://link.springer.com/article/10.1186/s13677-026-00904-7) reinforce overlap in risk and adaptive dispatch. Indexed publisher descriptions were found; full-text and author metadata remain pending. They cannot yet support detailed absence claims. See CSV.

**Gap verdict:** this review has not established a verified first-of-its-kind contribution. It establishes substantial overlap and a testable candidate gap: decision-safe joint grid-load/direct-water risk control for flexible AI jobs, with dependence-aware evaluation and explicit energy–water trade-offs. Generic conformal sets, union bounds, MILP, CVaR and agent decomposition are existing methods, not new inventions.

## Dataset feasibility and provenance

“Available” below means an official product/schema/download route was verified. No complete dataset has been downloaded, quality-audited or experimentally joined in this phase. Missing-value rates and exact overlap must be measured before experiments.

| Dataset | Variables, scale and period | Access/licence evidence | Proposed use and limits |
|---|---|---|---|
| [EIA-930](https://www.eia.gov/electricity/930-content/about.html) | Hourly lower-48 balancing-authority demand, forecasts, generation mix, interchange and estimated emissions; API history from 2019 | Downloadable files; API registration; [reuse policy](https://www.eia.gov/about/copyrights_reuse.php) permits reuse of EIA products with attribution, subject to protected third-party exceptions | Primary grid source. Load is not congestion or available reserve. Emissions are estimated, not facility measurements. No uniform electricity-price series in this product. |
| [WRI Aqueduct 4.0](https://www.wri.org/data/aqueduct-global-maps-40-data) | Global basin-scale annual and monthly baseline risk; seasonal climatology and future projections | Official download; [FAQ](https://www.wri.org/aqueduct/faq) states CC BY 4.0 with registration/attribution | Seasonal scarcity weighting. Not hourly water supply, facility water consumption or a legal withdrawal budget. Use a site's basin, not a balancing-authority average. |
| [ERA5 single levels](https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels?tab=download) | Global hourly reanalysis, 1940 onward; temperature/dew-point/pressure variables to select | CDS download/API account; page displays CC-BY licence; DOI 10.24381/cds.adbb2d47 | Preferred weather candidate with licence text/version to archive on download. Reanalysis is model-assimilated data; wet-bulb and cooling consumption remain derived. |
| [NOAA ISD](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database) | Station hourly/synoptic temperature, dew point, pressure and quality flags; historical coverage varies | HTTPS and API routes; selected-series reuse terms not fully audited | Observational weather alternative. Page currently warns of migration outages. Require station coverage checks and missingness handling. |
| [Alibaba GPU 2020](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-gpu-v2020/README.md) | July–August 2020 jobs/tasks/instances, resource requests, hardware, lifetime-averaged sensors and semantic tags | Official compressed files and checksums; [CC BY 4.0](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-gpu-v2020/LICENSE) | Primary flexible-AI workload candidate. Deadlines, measured GPU watts and geographical environmental joins are not provided as needed here. Group similarity does not establish cache compatibility. |
| [Google Borg](https://github.com/google/cluster-data) | May 2011 and May 2019 cluster traces; 2019 power-domain trace also listed | Official access documentation; selected-release licence not fully verified | External workload-shape validation. Not automatically a GPU workload. Power domains cannot be treated as per-job GPU power. |
| [Azure LLM inference 2023](https://github.com/Azure/AzurePublicDataset/blob/master/AzureLLMInferenceDataset2023.md) | 11 November 2023 sample: invocation time, context tokens and generated tokens | Linked files; CC-BY attribution licence and Splitwise citation | Inference extension. Prompt content is unavailable; prefix-cache hit ground truth cannot be reconstructed from token counts. Do not impose hourly delays on interactive requests. |
| [USGS](https://api.waterdata.usgs.gov/) | Site-specific streamflow/time series; [water-use products](https://www.usgs.gov/mission-areas/water-resources/science/accessing-water-use-data/) have different resolutions | Official APIs/downloads; product-specific provenance to archive | Hydrological sensitivity only after basin mapping. Flow is not discretionary cooling-water availability; withdrawal and consumption differ. |
| [FAO AQUASTAT](https://www.fao.org/land-water/resources/tools/databases/aquastat/en) | Country-level water resources/use indicators from 1960, varying reporting coverage | Free portal; exact selected-product licence unresolved | Context only; reject as an hourly scheduling input. Do not infer licence from another FAO dataset. |
| [OPSD time series](https://data.open-power-system-data.org/time_series/2020-10-06/) | European load/renewable series; hourly and some finer resolutions; versioned 2020 release | CSV/package downloads; upstream series rights need checking | Possible European replication. Code's MIT licence is not a blanket data licence. Exact dates vary by column. |
| [ENTSO-E](https://transparencyplatform.zendesk.com/hc/en-us/articles/12845911031188-How-to-get-security-token) | European grid series, geography/time resolution depends on endpoint | Registered API token route; selected-data reuse terms unresolved | Optional alternative. Not required for first US experiment. No API token or paid service dependency in the core. |

### Proposed join and data-quality procedure

Use a fixed US study period such as 2022–2024 only after coverage validation. Select three documented hypothetical sites within distinct balancing authorities and map each coordinate to one watershed and weather grid cell. Candidate balancing authorities are CISO, ERCO and ISNE, with exact sites still to be chosen. Do not imply these are Alibaba's original locations.

Replay Alibaba workload arrivals into the environmental period using several fixed offsets. Label this as counterfactual trace-driven simulation: it is not a contemporaneous observed infrastructure dataset. Synthetic deadlines use preregistered slack factors; actual completion times must not become future-known runtime features. Fit runtime estimates only on earlier jobs; preserve actual durations solely for simulator outcomes or a separately labelled oracle.

Convert all timestamps to UTC; document interval beginnings/endings, daylight-saving conversion, MW-to-kW and seconds-to-hours conversions. Reject impossible negative durations, preserve failure events, report deduplication. Fit imputers/scalers/normalizers only on training data. No interpolation through a held-out boundary. Report missingness per variable/region/month; a proposed exclusion rule is more than 5% missing critical hourly observations per evaluation window, with sensitivity to that threshold. Never invent water observations to fill a gap.

Maintain one manifest per source: official URL, release, retrieval time, licence, checksum, original columns, transformations, geography, period, missingness, and measured/estimated/simulated classification. Pin water/cooling coefficients with units and denominators. Price data and defensible indirect-water coefficients remain unresolved inputs: use explicitly assumed tariffs/coefficient ranges for exploratory simulation, or obtain an attributable public source before making cost or indirect-water empirical claims.

## Three research directions

| | A — focused joint risk | B — cooperative and cache-aware | C — adaptive orchestration |
|---|---|---|---|
| Candidate contribution | Decision-safe joint grid/water uncertainty with measured conservatism–energy–water trade-off | Shared environmental budget coordination when warm-cache placement competes with environmental limits | Rolling-horizon risk allocation with disturbances, physical power profiles and bounded regional burden |
| Established overlap | P1, P2, P3, P5, P7 | P1, P4, P6 | P3, P5, P6, P9, P10 |
| Gap status | Plausible; not proven novel | Strong overlap; novelty harder | Strong overlap and broad scope |
| Data feasibility | Best: EIA + weather + Aqueduct + GPU arrivals; budgets and deadlines simulated | Requires cache identities, capacities, transfer measurements; existing trace fields insufficient for full realism | Requires all A/B data plus compatible power, cooling, migration/failure models |
| Complexity | Moderate | High | Very high |
| Proposed compute envelope | CPU, 8–16 GB RAM for streamed subsets; benchmark before expansion | CPU simulation; more memory/scenario runs; GPU profiling optional but needed for stronger claims | Potentially substantial CPU-hours; hardware validation desirable |
| Evaluation | Deterministic/robust/joint-risk comparisons; matched objectives; seasonal and held-out regions | Centralized/independent/cooperative at equal information; cold/warm cache ablations and communication cost | Failure/shift recovery, migration overhead, risk drift, power/fairness ablations |
| Main failure risk | Conservative method misses deadlines or fails calibration under shift; mathematical novelty insufficient | Gain comes from unfair information or invented reuse; cannot beat centralized optimization under identical full information | Too many assumptions obscure contribution; solver too slow; risk guarantee not maintained online |
| Potential journals, subject to completed evidence | IEEE Transactions on Sustainable Computing; Energy and AI | IEEE Transactions on Cloud Computing; Future Generation Computer Systems | Applied Energy; Sustainable Energy, Grids and Networks; IEEE TSUSC |

These compute envelopes are planning estimates, not measured runtime results. Current workspace reports 9 logical CPUs, approximately 9.7 GiB RAM and 18.3 GiB free disk; sustained CPU allocation and GPU availability were not validated. Stream workload subsets and avoid full uncompressed trace replication initially.

Journal recommendations are provisional fit judgments. IEEE's [sustainability scope](https://www.computer.org/digital-library/journals/su/cfp-sustainable-computing/) supports the core topic. Direct Elsevier scope-page retrieval failed in this review. No current quartile is asserted. Phase 4 must verify ranking system, subject category and year for all eight journals in the brief. Information Fusion is only plausible if information-fusion methodology becomes a substantive contribution.

### Option A: proposed mathematical skeleton

This is a design proposal, not an implemented algorithm or new theorem.

Let j index jobs, r sites, t execution slots, s candidate start slots and h horizon slots. Let x[j,r,s] be binary start assignments and q[j] an explicitly recorded unserved-job indicator. Admitted feasible jobs satisfy sum(x[j,r,s]) = 1; in admission-control experiments sum(x[j,r,s]) + q[j] = 1, with the same admission policy for every method. Starts must follow release times and finish before deadlines. Runtime assumptions and conservative occupancy must be explicit. GPU/CPU/memory usage is summed across all overlapping job intervals, not only at start times. Fix running non-preemptive jobs in later solves.

Define IT power P_it in kW, facility energy E_fac = PUE × P_it × slot_hours in kWh, direct water W_direct = WUE_it × E_it in litres, indirect water W_indirect = grid_water_intensity × E_fac in litres, and operational carbon C = carbon_intensity × E_fac. If a WUE coefficient instead uses facility kWh, change the denominator accordingly. Never apply PUE twice. Include idle and transfer energy in a documented system boundary.

Optimize a Pareto family of **energy and water** objectives: normalized expected E_fac and W_direct + W_indirect, with scarcity-weighted impact reported separately. Add carbon/cost/delay through fixed limits or preregistered weights. For example minimize E[E_fac] subject to E[W_total] ≤ water_target and performance constraints, sweeping water_target. This epsilon-constraint formulation avoids hiding the energy–water frontier inside one arbitrary score. Infeasible targets are reported.

Let D[r,t] be background demand and K[r,t] a stated grid-load cap. If K is synthetic, call the outcome a scenario load-cap violation, not physical congestion. Do not double-count an existing facility within D: model added hypothetical demand or explicitly subtract a known baseline.

Define the horizon-level failure event V as any D[r,t] + P_fac[r,t] > K[r,t], OR any sum_t W_direct[r,t] > B[r] across the sites in the horizon. B is an explicit direct-water budget for that horizon, not an Aqueduct score and not total indirect water. Track calendar-day budget balances across rolling horizons so repeated re-solving cannot reset water consumption.

Target Pr(V) ≤ alpha. Start with a standard union-bound risk allocation as a reference. Investigate a simultaneous path uncertainty set U calibrated using blockwise maxima of scaled forecast residuals over variables, regions and the horizon. Solve robustly for all environmental paths in U. If path coverage is at least 1−alpha and the model is correct and robust feasibility holds, the deterministic implication from set containment to safety gives the corresponding event bound. This implication is standard. Marginal conformal coverage alone does not prove conditional safety, long-run online safety or coverage under arbitrary shift. Temporal blocks require explicit assumptions or an empirical-only claim.

Decision-dependent residual calibration is particularly risky: selecting a schedule after observing calibration errors can invalidate a pointwise argument. Prefer uncertainty sets defined over the exogenous environmental path and uniformly enforced across feasible decisions; otherwise use independent policy-validation data. Account separately for model misspecification in cooling/power coefficients. A verified contribution would require a new justified mechanism or substantive evidence about when existing mechanisms succeed/fail, not just the displayed formulation.

### Option B: additional formulation

Add cache state z[m,r,t] with sum_m size[m] z[m,r,t] ≤ cache_capacity[r]. A hit requires version-compatible, permission-compatible residency before execution. Model loading consumes transfer time, bandwidth and energy; eviction/invalidation changes future state. Training datasets/checkpoints and inference KV/prefix caches are distinct objects. Cross-tenant cache sharing must not be assumed.

Regional schedulers minimize local objective f_r under assigned power/water budgets b_r, with sum_r b_r ≤ global_budget. A coordinator updates feasible reservations or prices and reconciles discrete placements. Distributed convergence does not automatically hold for integer decisions. Compare objective gap and latency to a centralized solve using the same feasible set and inputs. Demonstrate value under communication/privacy/scaling constraints, not an unsupported claim that agents outperform a full-information global optimum.

### Option C: additional formulation

Extend A/B with finite power modes p, workload-specific runtime tau[j,r,p], nonzero checkpoint/migration overhead, and causal recourse decisions. Optimize expected environmental cost plus a CVaR penalty for normalized constraint excess; CVaR is a tail-risk surrogate and does not automatically replace a joint chance guarantee. Add bounds on max_r burden[r]/reference_capacity[r], with fixed normalization. Retain executed decisions and remaining budgets at every update. If no feasible schedule exists, record which constraints conflict and use the declared admission/fallback policy.

## Pre-experiment evaluation plan

Primary endpoint: fraction of non-overlapping evaluation horizons with any grid or direct-water violation. Also report each constraint separately, violated region-hours, exceedance magnitude (kW and litres), and horizon length. Compare paired methods on identical jobs/environmental paths. “Below alpha” requires uncertainty intervals and sufficient independent evidence; repeated seeds over the same weather period do not create independent climate samples.

Co-primary practical checks: total kWh and litres for matched offered load, completed-job count, and deadline miss rate including unserved work. Never improve sustainability by quietly dropping difficult jobs. Report both total and per-completed-job quantities with rejection rates. Select acceptable performance margins on validation data before touching test results.

Use chronological train/validation/calibration/test blocks with a horizon-length purge gap. Fit model/normalization on training; choose hyperparameters on validation; calibrate after model choice; freeze final tests. A proposed 2022/2023/2024 split needs actual missingness and seasonal coverage checks before dates are finalized. Use a separate held-out region, explicitly marking zero-shot vs local recalibration experiments.

Compare persistence and seasonal-naive forecasts to lightweight quantile regression/gradient boosting. Report MAE, pinball loss, interval width, marginal coverage and simultaneous path coverage. Start with alpha values 0.01, 0.05 and 0.10; sample size may make the 0.01 target unverifiable. Do not report an unobservable rare-event guarantee.

For stochastic simulation, begin an exploratory pilot with 10 paired seeds, then determine final replication from variability and meaningful effect size. Use day/week block bootstrap for dependent observations, paired effect-size intervals, and Holm correction for multiple confirmatory comparisons. Zero failures do not mean zero risk; the approximate independent-binomial upper bound 3/n is only applicable when independence is defensible. Record solver timeouts, infeasibility, admission failures and all attempted runs.

Baselines: FCFS, EDF, round-robin, cost-only, carbon-only, water-only, grid-only, deterministic joint, standard robust and perfect-environment-forecast variants. Add independent/cooperative and cache-only variants for B; reproduce WaterWise/WACE where source and assumptions permit. Clearly label adaptations, especially GPU substitution and shared hard constraints. An oracle changes future environmental information only; objectives, capacities, deadlines and admission rules remain identical. It is not automatically a global bound if it also uses rolling-horizon heuristics or solver timeouts.

## Decision log and exit conditions

- D01: Scope recommendation is A because P4 and P6 weaken novelty claims for the original broad combination.
- D02: Electricity consumption and water consumption remain explicit competing objectives.
- D03: Use a single accountable scheduler first; agent decomposition is a comparative research extension.
- D04: Prefer real environmental observations and workload arrivals; label the facility, deadlines, budgets and counterfactual placement as simulated.
- D05: No inferred prefix reuse from token counts; no inferred measured watts from GPU utilization.
- D06: No manuscript or experimental figures during Phase 1. No remote repository creation or push.
- D07: Before final novelty language, retrieve full text for P4/P6/P9/P10, perform backward/forward citation screening and check the newly surfaced 2026 risk literature.
- D08: Before final experiments, confirm sample downloads, selected licences, timestamp alignment, cooling coefficients, pricing and trace-runtime assumptions. This review is not data validation.

The review supports choosing a research direction, but bibliographic and data-validation limitations remain explicit. Approval of A/B/C authorizes the selected implementation scope; it does not certify novelty, experimental success or journal readiness. The separate requirements map tracks all subsequent work and the later approval checkpoints from your brief.
