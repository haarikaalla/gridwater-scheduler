<div align="center">

# GridWater Scheduler

**Schedule flexible AI workloads with energy, water and grid-load limits in view.**

A reproducible Python research simulator for comparing environmental scheduling policies under forecast uncertainty.

[Quick start](#quick-start) · [How it works](docs/method.md) · [Reproduce experiments](docs/reproduction.md) · [Evidence and limitations](docs/limitations.md)

</div>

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
