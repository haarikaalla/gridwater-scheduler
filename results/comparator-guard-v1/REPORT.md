# Comparator guard: public-input development results

1260 simulations; 252 matched-work episodes × five methods; three public GB windows. No final held-out or facility-measurement claim.

| Method | Completion | Energy reduction vs cap % | Water reduction vs cap % | Carbon reduction vs cap % | Carbon harm episodes |
|---|---:|---:|---:|---:|---:|
| immediate-nominal | 100.0% | -50.763 | -50.763 | -50.832 | 252/252 |
| immediate-capped | 100.0% | 0.000 | 0.000 | 0.000 | 0/252 |
| joint-nominal-budget | 100.0% | -0.706 | -0.706 | 3.248 | 18/252 |
| point-comparator-guard | 100.0% | -0.000 | -0.000 | 3.435 | 15/252 |
| box-comparator-guard | 100.0% | 0.000 | 0.000 | 0.000 | 0/252 |

![Incremental footprints](figures/incremental_footprints.png)

Observed eight-hour error-box coverage: 80/81 complete horizons. Overlapping episodes are dependent; this is descriptive, not a certified 95% risk bound. Partial end-of-source horizons are excluded only from this coverage denominator, not from scheduling results.

The paired guard uses the same carbon realization for candidate and comparator, bounding their difference directly. Energy and water may not exceed immediate capping. The guarantee is conditional on the supplied box and fixed physical coefficients; no new statistical theorem or algorithmic novelty is claimed.

Water remains proportional to energy because published/scenario coefficients are fixed. Carbon is an official NESO estimate (CC BY 4.0), not a device measurement. Profiles transfer a published GPU/workload power curve; equal nominal work does not establish equal model accuracy. Waiting-device allocation differs from fleet accounting. The box guard can abstain almost entirely; a negative result must be retained.

All CSV rows identify the run, scenario and comparator. Compressed JSONL records preserve selected reservations, paired baselines, predictions, outcomes, error radius and source hashes. Figure values come from summary.csv; SVG/PDF accompany PNG. No episode-level independent confidence interval is claimed.

Rebuild: `python scripts/run_comparator_guard.py --source-root results/comparator-guard-v1/sources --output runs/guard-rebuild`.
