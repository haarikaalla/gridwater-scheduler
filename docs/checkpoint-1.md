# Steps 1–3 checkpoint

The implementation and development experiments are available in the
[generated report](../results/checkpoint-development-v1/REPORT.md).
This checkpoint **does not pass all scientific gates** and is not final held-out evidence.

## What was added

- Fixed-load infeasibility presolve and diagnostics; no limit relaxation.
- Separate grid/water family risk budgets, causal rolling joint calibration, and a conservative score-CVaR envelope experiment. Original joint calibration remains the baseline.
- A parameter/source register distinguishing published evidence from assumptions transferred to hypothetical sites.
- Published Zeus V100 power/time profiles, coefficient sensitivity, and separate withdrawal/consumption accounting.
- Verified Aqueduct 4.0 catchment joins for the three NOAA station proxies, with three explicit water-budget rules.
- 108 executed development simulations, archived raw records, tables, diagnostic plots and a rebuild/audit workflow.

The revised uncertainty methods have not demonstrated matched-service benefits on both domains. None replaces the default. The reported failure is part of the result.

## Rebuild

```bash
python -m pip install -r requirements-research.lock
python scripts/rebuild_research.py --output results/checkpoint-rebuild
```

The command verifies pinned source checksums, downloads missing inputs, prepares a chronological development scenario, executes 96 primary and 12 supplemental simulations, generates tables/figures and audits accounting. Downloads include the full task-table archive and Aqueduct geodatabase; raw inputs are ignored by Git. Use a new output directory. Run from the repository root. The scientific results should reproduce within numerical solver tolerance; runtimes, compression timestamps and retrieval dates are not bitwise deterministic.

Audit existing results without re-executing experiments:

```bash
python scripts/audit_checkpoint.py results/checkpoint-development-v1
PYTHONPATH=src python -m unittest discover -s tests -v
```

## Approval boundary

The user requested a stop after Step 3. Steps 4–6 require the next approval: larger independent workload/windows, stress scenarios, comparator implementation and full-text novelty review. No final held-out test is run by the checkpoint command. A final protocol must be committed separately before Step 7.

Outstanding within Steps 1–3: full CVaR optimization, adaptive error-rate calibration (rolling quantiles here do not provide that guarantee), a validated method at matched completion, site-specific cooling models, generator-mix water coefficients, real facility locations and justified local utility allocations. Published fleet averages cannot honestly replace every unknown site coefficient. These remain labelled assumptions rather than invented measurements.

## Historical evidence

Original pilot/public results remain unchanged. The later 135-run follow-up discussed in chat was absent from the only upstream branch at inspection; it is not treated as verified repository evidence. The new development scenario overlaps historical source periods and uses the same trace-selection logic. It cannot be relabelled as untouched held-out data.
