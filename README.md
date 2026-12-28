<div align="center">

# GridWater Scheduler

**Schedule flexible AI workloads with energy, water and grid-load limits in view.**

A reproducible Python research simulator for comparing environmental scheduling policies under forecast uncertainty.

[Quick start](#quick-start) · [How it works](docs/method.md) · [Reproduce experiments](docs/reproduction.md) · [Evidence and limitations](docs/limitations.md)

</div>

## Research scope and manuscript

**Research question:** Can forecast-aware scheduling reduce energy, water and grid pressure while preserving useful work—and does it add value beyond immediate power capping?

GridWater is an end-to-end **research simulation project**: public-input preparation, forecasting, calibration, constrained scheduling, whole-reservation footprint accounting, comparator evaluation and archived evidence. Its contribution is presently an empirical study of service, safety and environmental trade-offs, not a proven new risk guarantee or a deployed agentic framework.

[Research manuscript](docs/manuscript/MANUSCRIPT.md) · [Complete evidence inventory](docs/manuscript/artifact_inventory.csv) · [Document rebuild and supplement](docs/manuscript/README.md) · [Literature and novelty boundaries](docs/research/novelty-review.csv)

The manuscript includes **six main tables and five key figures**; its complete supplement preserves **62 CSV tables, 29,461 data rows and 37 figure panels** with original files and provenance. Counts include historical and corrected variants, not independent replications. EcoSchedAI is cited as prior work. All existing results remain available; no negative result is removed.

**Evidence-backed conclusion:** capping explains most modeled energy/water gains; shifting adds modest average carbon benefit with some harmful episodes, while the tested uncertainty-box guard falls back completely. The central 5% risk claim at matched completion and Q1 submission readiness remain unestablished.

## Main results

**All results below are simulations.** Public inputs do not turn modeled device or facility footprints into measured savings. Compare methods at the stated service level and baseline.

| Research question | Recorded result | Interpretation / evidence boundary |
|---|---|---|
| Does power capping reduce the modeled footprint? | Earlier 108-episode comparison: **33.67% energy/water and 33.69% carbon reduction** vs immediate nominal execution; 100% completion | Published power-profile transfer, fixed water coefficients; much of the benefit is existing power-capping technology |
| Does scheduling add value beyond immediate capping? | New point guard: **3.44% average carbon reduction**, no modeled energy/water increase; **15/252 carbon-harm episodes**, 100% completion | Complete records audited; benefits are not uniformly safe |
| Does the uncertainty guard improve on that baseline? | **0% additional savings**, **252/252 fallbacks**, 100% completion | Negative result: the tested box is too conservative |
| Does adaptive calibration restore service? | Synthetic base case: **99.11% completion vs 60.89%** for constraint-joint; zero observed daily violations | Recovered table-level evidence; full corrective raw archive unavailable |
| Does it remain useful under stress? | Heatwave completion **3.35%**; demand-spike completion **6.38%**; outage violation rate **7.14%** | The central risk-at-matched-service claim is not established |
| Does the corrected bias test attain 95% coverage? | Adaptive issued-bound diagnostic coverage **47.14%** | Corrects the earlier unperturbed-forecast figure; not a valid 95% guarantee |

**Main evidence:** [audited public comparator report](results/comparator-guard-v1/REPORT.md), [per-run public results](results/comparator-guard-v1/tables/runs.csv), [paired summary](results/comparator-guard-v1/tables/summary.csv), [recovered reliability tables](results/reliable-study-v2-corrected/REPORT.md), and [research-readiness assessment](docs/research/research-readiness.md).

The recovered fleet tables report **35,488 non-optimal/non-heuristic solve statuses**. They are retained rather than excluded; missing raw logs prevent a complete status-by-status diagnosis. The repeated scalability results are reused from the archived v1 study and are not new measurements. The public guard's 1,260 records were independently checked, and four numerical tables reproduced byte-for-byte from archived inputs.

## Current evidence: correctness fixes and comparator-relative scheduling

The latest extension preserves all earlier results and adds a [corrected reliability replay](results/reliable-study-v2-corrected/REPORT.md) and **1,260 public-input simulations** of an explicit guard against immediate power-capped execution. These are exploratory results, not final held-out evidence or measured facility savings.

**Corrections:** runtime calibration now uses disjoint historical jobs completed before evaluation; forecast-bias coverage evaluates the actual issued wrapper on a common diagnostic horizon; jobs still running at the observation cutoff are not counted as completed. The corrected per-stage tables survived workspace restoration, but the final raw archive did not; that archive supports table-level checks only. The separate public comparator study retains complete audited records. Historical v1 runtime/coverage claims below must be interpreted with these corrections; the old archive remains available for traceability. In particular, adaptive forecast-bias diagnostic coverage is **47.14%** after evaluating the biased wrapper, versus the historical unperturbed 96.1% figure. The disjoint-history runtime buffer still produces zero deadline misses in the bounded synthetic overrun scenario; this is not a general guarantee.

| Method, compared with immediate capping | Mean energy/water reduction | Mean carbon reduction | Carbon-harm episodes | Completion |
|---|---:|---:|---:|---:|
| Existing nominal-budget scheduling | −0.706% | 3.248% | 18/252 | 100% |
| Point-forecast comparator guard | approximately 0% | 3.435% | 15/252 | 100% |
| Uncertainty-box comparator guard | 0% | 0% | 0/252 | 100% |

The uncertainty guard falls back to immediate capping in every episode. **This is a negative result: no incremental robust scheduling benefit is established.** Water is proportional to energy under the fixed scenario coefficients. The conditional paired-carbon bound is an interval-optimization property, not a new conformal guarantee. Sources cover January, April and July 2025 in Great Britain, with 21 days of history followed by seven development days per window.

[Public results and figure](results/comparator-guard-v1/REPORT.md) · [Method and limits](docs/research/paired-guard-method.md) · [Remaining research gates](docs/research/research-readiness.md) · [Registered development protocol](docs/research/correctness-extension-protocol.md)

```bash
python scripts/rebuild_evidence_upgrade.py --output runs/evidence-upgrade-rebuild
PYTHONPATH=src python -m unittest discover -s tests -v
```

The rebuild uses bundled public carbon snapshots, executes fresh studies and audits their raw accounting, deadlines, source hashes and comparator constraints. The recovered archived reliability tables themselves cannot receive a raw-record audit. Install the existing research requirements first. The simulation pipeline is end to end; **novelty, the central risk/service claim, real deployment and Q1 readiness remain unestablished**.

## End-to-end reliability upgrade (v1)

> Historical archive: this section is preserved for traceability. Its runtime-calibration procedure and forecast-bias coverage are superseded by [corrected v2](results/reliable-study-v2-corrected/REPORT.md). Use the manuscript and corrected report for current interpretation; v2 itself has table-only provenance.

This release completes the core reliability engineering gaps identified in the earlier development checkpoints while keeping all prior archives untouched:

- **Pluggable strictly causal forecasters** (`src/gridwater/forecasting.py`): `seasonal_naive`, `seasonal_mean`, `seasonal_ewma`, and damped `residual_ar1` (verified poison-immune). On 10 fresh paired seeds (`100–109`, 14 test days each), `seasonal_mean` cuts base MAE by **23.5%** (`0.1441 → 0.1102`), while `residual_ar1` is best under `heatwave` (**−16.2% MAE**) and `demand-spike` (**−9.1% MAE**).
- **Stateless Adaptive Conformal Inference (ACI) combined-load calibrator** (`src/gridwater/adaptive_calibration.py`): combines affine endpoint envelopes with causal ACI (Gibbs & Candès 2021, prior art), horizon-matched calibration blocks (`12h`), and sliding windows.
- **Terminal day-end water reservation** (`Policy.reserve_terminal_water=True` in `scheduler.py` / `coordination.py`): reserves forecast idle + running water through the end of each touched calendar day so early jobs cannot steal late-day idle budgets.
- **Runtime uncertainty & overrun handling** (`Job.actual_duration`, `Policy.runtime_buffer_slots`, `stats.causal_runtime_buffer`): non-preemptive overrun simulation without billing unused buffer energy. A causal q90 buffer reduced overruns from **336/840 → 0/840** and actual deadline misses from **3.8% → 0.0%** with zero grid/water violations.
- **Robust whole-run lifecycle optimizer & non-proportional WUE trade-off** (`src/gridwater/lifecycle.py`): damped persistence / EWMA hybrid + causal upper residual margin on the 108 archived NESO Great Britain episodes achieves **+33.24% energy / +34.21% carbon**, **0/108 carbon harm**, and **39% lower mean delay** (`0.98 h → 0.60 h`) than legacy persistence.
- **Paired statistical suite** (`src/gridwater/stats.py`): paired bootstrap 95% CIs, exact sign-flip permutation tests, Holm–Bonferroni correction, and Clopper–Pearson binomial intervals.

| Scenario (10 seeds × 14 days) | `constraint-joint` completion / viol. | `adaptive-ar1-aci` completion / viol. | Δ Completion (Holm `p`) | Block cov. (`ar1-aci` vs `constraint`) |
|---|---:|---:|---:|---:|
| `base` | 60.89% / 0.00% | **99.11% / 0.00%** | **+38.21 pp** (`p=0.0156`) | **96.1%** vs 98.6% |
| `tight-water` | 60.89% / 0.00% | **99.06% / 0.00%** | **+38.17 pp** (`p=0.0156`) | **96.1%** vs 98.6% |
| `regional-outage` | 58.26% / 7.14% | **96.74% / 7.14%** | **+38.48 pp** (`p=0.0156`) | **96.1%** vs 98.6% |
| `forecast-bias` | 98.13% / 0.00% | **100.00% / 0.00%** | +1.88 pp (`p=0.1875`) | **96.1%** vs 98.6% |
| `demand-spike` | 3.39% / 0.00% | **6.38% / 0.00%** | **+2.99 pp** (`p=0.0293`) | **93.6%** vs 92.1% |
| `heatwave` (honest trade-off) | 59.06% / 0.00% | 3.35% / 0.00% | −55.71 pp (`p=0.0156`) | **95.7%** vs 91.4% |

Under sustained `heatwave` (+0.15 PUE shift), ACI accurately holds 95.7% block coverage (vs 91.4%) at the cost of heavy admission conservatism — reported explicitly as an open trade-off. All fleet results are simulated; real facility cooling/water measurements, transmission congestion, and local GPU NVML traces remain external prerequisites for deployment claims.

[Reliability report](results/reliable-study-v1/REPORT.md) · [Tables](results/reliable-study-v1/tables) · [Figures](results/reliable-study-v1/figures) · [Statistics](results/reliable-study-v1/tables/statistical_tests.csv)

![Fleet safety and completion across stress scenarios](results/reliable-study-v1/figures/fleet_safety_completion.png)

Reproduce & audit:

```bash
python scripts/run_reliable_study.py --config configs/reliable_study.json --output runs/reliable-rebuild
python scripts/audit_reliable_study.py results/reliable-study-v1
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Whole-run energy, water and carbon research extension

GridWater extends the questions in [EcoSchedAI, Alla et al. (2026)](https://doi.org/10.1007/s44163-026-02022-4): **does a lower-carbon execution window still help after counting waiting energy, cooling water and the power–runtime trade-off?** Existing fleet algorithms and result archives are retained.

**540 additional matched-work simulations** compare five methods across public Great Britain carbon windows in January, April and July 2024. Each method completes every episode within its deadline. The new optional measurement bridge supports read-only NVIDIA power sampling; no local hardware savings measurement has been obtained.

| Method | Mean energy reduction | Mean modeled water reduction | Mean carbon reduction |
|---|---:|---:|---:|
| Carbon-window delay, nominal power | −54.72% | −54.72% | −46.12% |
| Whole-run carbon scheduling, nominal power | −2.42% | −2.42% | 0.78% |
| Immediate power capping | 33.67% | 33.67% | 33.69% |
| Joint-budget scheduling with power capping | 32.77% | 32.77% | 34.69% |

Reference: immediate nominal execution. Negative reduction means an increase. These are **simulated allocated-device outcomes**, not measured data-center savings. Most gains come from a published V100 power-cap profile. Constant water coefficients make water proportional to energy; they do not validate a real geographic water trade-off. The joint method adds only about **1.00 percentage point** of carbon reduction over immediate capping, with slightly higher energy/water. Novelty, broad generalization and Q1 readiness remain unestablished.

[Research rationale and evidence boundaries](docs/research/ecoschedai-extension.md) · [Generated report](results/lifecycle-development-v1/REPORT.md) · [Results tables](results/lifecycle-development-v1/tables) · [Figures](results/lifecycle-development-v1/figures) · [Measurement guide](docs/measurement/README.md) · [Protocol](docs/research/lifecycle-protocol.md)

![Matched-work energy, water and carbon comparison](results/lifecycle-development-v1/figures/energy_water_carbon.png)

Rebuild from the archived public source snapshots (after installing `requirements-research.lock`):

```bash
python scripts/rebuild_lifecycle_study.py --source-root results/lifecycle-development-v1/sources --output runs/lifecycle-rebuild
```

The command verifies/downloads the pinned published power profile, executes the replays, creates CSV/LaTeX and PNG/SVG/PDF outputs, then audits source integrity, deadlines, equal nominal work and causal decisions. It never runs a final held-out study. Regional coordination and the new budget checks are deterministic optimization modules; adding an agent framework is not treated as scientific novelty.

## Latest development: combined-load calibration and larger replays

**119 additional simulations are complete**, including three public windows with **17,585 eligible tasks**, five stress scenarios, 19 comparator configurations, component ablations and scaling up to **1,000 jobs / 12 regions**. Ten new figure types have PNG, SVG and PDF versions. The original 108-run checkpoint remains below.

The new combined-load calibration restores **48/48 completions versus 0/48** for the old joint bounds in the small public replay, with unchanged limits. Its energy and water totals equal the deterministic streaming baseline; this is service recovery, not additional savings. Empirical public block coverage is only **50% versus a nominal 95%**. The target joint-risk claim and Q1 readiness are **not established**.

[Evidence review and remaining gates](docs/research/evidence-review.md) · [Main results](results/constraint-development-v1/REPORT.md) · [Comparators and ablations](results/extended-development-v1/tables/main_results.csv) · [Statistics](results/development-analysis-v1/tables/statistical_tests.csv) · [Novelty review](docs/research/novelty-review.csv)

![Completion under identical limits](results/constraint-development-v1/figures/completion_calibration.png)

![Controlled scheduler scaling](results/extended-development-v1/figures/controlled_scaling.png)

```bash
python -m pip install -r requirements-research.lock
python scripts/rebuild_next_stage.py --output runs/next-stage-rebuild
```

All new runs are exploratory. Regional bidders are deterministic controllers, not LLM agents. WaterWise is an explicitly documented approximation. No final held-out evaluation or facility measurement is claimed.

## Research checkpoint: diagnosis, coefficients and scarcity

The [Steps 1–3 checkpoint](docs/checkpoint-1.md) adds **108 executed development simulations**, a sourced parameter register, published GPU power profiles, verified watershed joins, sensitivity tables and **11 figures in PNG, SVG and PDF**. Existing pilot records are preserved.

**Current finding:** no uncertainty variant demonstrated a matched-service benefit on both synthetic and public development data. The public scenario's conservative bounds rejected all 48 jobs while deterministic scheduling completed them. Published-coefficient alternatives materially changed feasibility, demonstrating model sensitivity rather than proving savings. These are development results, not final held-out evidence.

[Generated results and failure analysis](results/checkpoint-development-v1/REPORT.md) · [Tables](results/checkpoint-development-v1/tables) · [Figures](results/checkpoint-development-v1/figures) · [Parameter sources](evidence/README.md)

![Public development completion, energy and water](results/checkpoint-development-v1/figures/public_comparison.png)

![Verified watershed scores and assumed budget rules](results/checkpoint-development-v1/figures/scarcity_budgets.png)

After installing `requirements-research.lock`, rebuild this checkpoint with:

```bash
python scripts/rebuild_research.py --output results/checkpoint-rebuild
```

This historical checkpoint stopped at Step 3. The later development stage above proceeds with the user’s authorization; scientific gates and final held-out approval remain outstanding.

## What it does

Moving compute to another time or region can lower electricity use or carbon emissions while increasing water consumption. GridWater makes those trade-offs explicit. It forecasts environmental conditions, allocates flexible tasks to available resources, and evaluates the resulting energy, water, deadline and risk outcomes against realized conditions.

This is a **research simulator**, with an offline synthetic demo and a separate public-trace replay. It is not an operational data-center controller, a reproduction of WaterWise, or a claim of a new statistical guarantee.

## Implemented

| Layer | Capabilities |
|---|---|
| **A · Environmental scheduling** | Causal seasonal forecasts, simultaneous block calibration, deterministic/robust/risk-aware MILP, resource and deadline constraints, cumulative daily water budgets, explicit energy–water objectives |
| **B · Locality and coordination** | Tenant/version-aware bounded LRU model cache, loading and transfer costs, local regional bids with atomic coordinator reservations, independent-region comparison |
| **C · Adaptive control** | Rolling replanning, fixed running tasks, optional power/slowdown profiles, per-region compute-energy caps, explicit unserved jobs and infeasibility reporting |
| **Evaluation** | Matched baselines, environmental oracle, paired seed intervals, block-bootstrap utility, raw decisions, metrics, manifests and vector plots |
| **Data** | Verified-download manifests, EIA demand/NOAA weather import, Alibaba task replay, strict input validation and no generated-data fallback |

Power profiles and cooling coefficients in the examples are **assumed scenarios**. Cache reuse is tested synthetically; the public trace uses unique task identities. Regional bidders are ordinary mathematical software modules, not LLMs or a distributed production service.

## Quick start

Python 3.12 is the validated environment. No paid APIs, commercial solver or GPU is required.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
gridwater smoke --output runs/my-smoke
```

On Windows, activate with `.venv\Scripts\activate`.

Run the tests:

```bash
python -m unittest discover -s tests -v
```

The smoke command runs a small **synthetic** scenario and writes decisions, hourly accounting, summary CSVs, calibration diagnostics, a software/source manifest and comparison figures. Use a fresh output directory for each experiment; existing runs are never overwritten.

## How it works

```mermaid
flowchart TD
  D["Observed history and arrived tasks"] --> F["Causal forecast"]
  F --> U["Calibrated environmental bounds"]
  U --> S["Resource and budget constrained scheduler"]
  C["Cache, running tasks and spent water"] --> S
  S --> E["Commit current starts"]
  E --> R["Replay realized conditions"]
  R --> C
  R --> M["Metrics and provenance"]
```

Every scheduling step sees only arrived tasks and past environmental observations. A perfect-environment-forecast variant is explicitly labelled. Future tentative starts are replanned; started tasks keep their reservations. Daily water consumption is carried forward, including idle consumption.

The optimization first prioritizes schedulable task count, then minimizes configurable energy/water/carbon/cost/completion penalties. All policies report offered work and unserved tasks so reducing completed work cannot masquerade as environmental efficiency.

## Reproduce the experiments

Synthetic paired pilot:

```bash
gridwater run --config configs/pilot.json --output runs/pilot
```

Public-source replay:

```bash
python scripts/download_public_data.py
python scripts/prepare_public_data.py
gridwater run --config configs/public_trace.json \
  --scenario data/processed/public --output runs/public-trace
```

The public replay combines observed EIA demand, NOAA temperature and Alibaba task timings in **hypothetical facilities**. Grid caps, cooling, water budgets, power and tariffs are model assumptions. Task service times are known to all schedulers in this idealized replay. The data is not evidence of measured water savings, physical grid congestion or production deployment.

Read [the reproduction guide](docs/reproduction.md) for schema, source licences, configuration, data limitations and interpretation. Downloaded datasets are excluded from Git.

## Research status

The implementation supports an exploratory study. It does **not** establish novelty or journal readiness. Current pilot results and their interpretation are in [the validation report](docs/validation.md). In particular, conservative forecasts can reject otherwise feasible work; compare completion rates before interpreting energy differences.

| Next research gate | Why it matters |
|---|---|
| Validate site-specific cooling/power and water coefficients | Water and energy estimates depend on model accuracy |
| Add verified watershed scarcity joins | A scarcity index is not an hourly water budget |
| Evaluate multiple seasons, regions and workload windows | One replay cannot establish generalization |
| Implement and validate published comparators | Generic baselines are not exact reproductions |
| Resolve remaining full-text novelty checks | Combining existing methods alone is insufficient |
| Freeze a confirmatory protocol | Pilot comparisons are exploratory |

## Project layout

- `src/gridwater/` — models, forecasting, cache, scheduling, simulation, data and evaluation.
- `configs/` — versioned experiment settings.
- `scripts/` — public-data preparation and experiment sweeps.
- `tests/` — accounting, causality, feasibility and integration checks.
- `docs/` — formulation, provenance, limitations and validation.
- `results/` — compact recorded validation outputs; full runs remain in `runs/`.

## Related work

GridWater is informed by [WaterWise](https://doi.org/10.1145/3710848.3710891), [WACE](https://doi.org/10.1109/TCC.2016.2535201), [uncertainty-aware decarbonization](https://arxiv.org/abs/2407.02390), [conformal chance-constrained operation](https://arxiv.org/abs/2510.04053), [probabilistic carbon-aware scheduling](https://arxiv.org/abs/2410.21510), [GCOS](https://doi.org/10.1016/j.dcan.2025.11.006) and [Zeus](https://www.usenix.org/conference/nsdi23/presentation/you). See [research decisions](docs/decisions.md) and the literature matrix for scope and attribution.

## Conclusion: toward sustainable data-center workloads

The goal is to complete useful AI work while reducing facility energy use, water consumption and grid pressure. GridWater chooses **when and where to start flexible jobs**, subject to deadlines, compute capacity and environmental limits.

| Implemented technique | How it can help | What must be checked |
|---|---|---|
| Joint energy–water optimization | Selects time/region assignments using both energy and direct plus electricity-related water costs, rather than optimizing either resource alone. | Lower water use can require more energy; report both metrics for comparable completed work. |
| Cooling-aware time and region selection | Uses forecast facility overhead (PUE) and direct water intensity (WUE) to prefer lower-consumption operating conditions. | Cooling coefficients are assumed scenarios, not measured facility efficiencies. |
| Calibrated uncertainty bounds | Adds simultaneous forecast bounds to grid-load and daily direct-water constraints. | Wide bounds can reject useful jobs; empirical coverage and violations must be reported alongside completion. |
| Rolling replanning | Revises pending-job placements as new observations arrive, while preserving running-task reservations and water already spent. | It does not migrate running jobs, and cannot make infeasible environmental limits feasible. |
| Model-cache reuse | Avoids repeated cold-load latency, transfers and associated energy when the exact tenant/model/version is cached. | Reuse benefits are tested synthetically; the public replay supplies no evidence of cache savings. |
| Optional power modes and regional coordination | Explores power–duration trade-offs and feasible placement across regions. | Lower power can increase runtime and total energy; these extensions have not established material generalized savings. |

**What the recorded evidence shows.** In the current [public-source replay](docs/validation.md#public-source-replay), deterministic joint optimization and earliest-deadline-first scheduling both complete all 48 jobs. Reported energy changes from 58.8129 to 58.7653 kWh (about **0.081% lower**) and water from 29.2980 to 29.0630 L (about **0.802% lower**), with no observed joint daily violations for either policy. These are small, scenario-specific simulated differences using public input traces, not measured data-center savings or a statistically established general benefit.

The risk-aware policy completes fewer jobs in that replay. Its lower total consumption therefore cannot be interpreted as an efficiency improvement. The follow-up analysis discussed for this project likewise found that improving synthetic completion did not establish resource savings and did not transfer successfully to the public replay. That follow-up's full run records must accompany any numerical claims added to this repository; the existing pilot above is a separate experiment.

A defensible sustainability conclusion must report energy (kWh), direct and indirect water (L), completed workload, deadline misses, grid/water violations and solver failures together. Compare equivalent service and workload composition, retain idle and transfer accounting, and distinguish synthetic experiments from public-input simulations. Tune on validation data only, keep environmental limits fixed, and evaluate a frozen final method once on held-out data.

**Project takeaway:** GridWater implements and tests techniques for balancing energy, water and grid demand. The current evidence supports a small modeled energy–water improvement for one matched-service baseline comparison and exposes important uncertainty-related failure cases; it does not yet establish reliable savings across real data centers.

