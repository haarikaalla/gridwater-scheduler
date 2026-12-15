# Reproduce and extend

## Environment

Validated with Python 3.12, NumPy 2.5.5, SciPy 1.18.1 and Matplotlib 3.11.2 on Linux. `requirements.lock` pins the entire runtime dependency set. Use the README's virtual environment instructions. HiGHS is included through SciPy. No external solver installation is required.

Unit/integration verification: `python -m unittest discover -s tests -v`.
Offline pipeline verification: `gridwater smoke --output runs/new-smoke`.

Do not compare runs using different source hashes as if they were the same implementation. The run manifest records hashes of package sources; archived reports include the exact experiment config and dependency versions. Wall-clock timing is machine-specific.

## Public sources

| Source | Download and provenance | Licence / citation |
|---|---|---|
| EIA hourly grid monitor | Fixed January–June 2024 balance CSV; source checksum in manifest | [EIA reuse policy](https://www.eia.gov/about/copyrights_reuse.php); acknowledge EIA and date; [product definition](https://www.eia.gov/electricity/930-content/about.html) |
| NOAA ISD hourly stations | NODD public bucket, three 2024 station files; [migration notice](https://www.nesdis.noaa.gov/news/service-location-change-integrated-surface-data-global-hourly) | [Official data registry](https://registry.opendata.aws/noaa-isd/) and [NCEI product](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database); cite selected station/year |
| Alibaba GPU2020 | Task table from the authors' official archive; SHA-256 checked against their README | [CC BY 4.0](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-gpu-v2020/LICENSE); cite Weng et al., MLaaS in the Wild, NSDI 2022; [schema](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-gpu-v2020/README.md) |

The downloader obtains approximately a few hundred MB in total; leave adequate disk space. It streams bytes, validates the Alibaba checksum and rejects HTML substituted for CSV. EIA/NOAA checksums are recorded at retrieval; historical revisions can change. Archived manifest checksums identify the version actually evaluated. A changed source is a new dataset version, not an identical reproduction.

`prepare_public_data.py` verifies all source checksums before parsing. The scenario uses 60 days from 2024-01-02 UTC, with 20 training days, 35 calibration days, one purge day and four evaluation days. EIA end-of-hour timestamps become interval starts. Demand uses the reported Demand (MW) column, converted to kW then scaled by training-only regional means to a 7 kW proxy. The caps derive solely from training load. This is a normalized grid-load scenario, not a real facility/grid model.

NOAA temperature observations are quality-filtered and averaged within each UTC hour. No more than 5% missing values are allowed; at most three successive missing hours may be filled from past values. The scenario records the original missing counts. Imputation never reads a later observation. The three stations are San Francisco, Houston and Boston proxies; they are not documented operational facility coordinates.

Alibaba task replay selects successful single-instance tasks with positive GPU requests up to two GPUs, at most 64 GB requested memory and durations between one minute and four hours. It chooses 48 tasks by deterministic ID hash from the earliest eligible window, retaining their relative start offsets. GPU fractions and service durations are rounded upward. Dependencies are not reconstructed. Service times are known to all methods; task start is treated as release only for this counterfactual replay. Model identity/cache reuse is not inferred.

Source data is excluded from Git. `data/processed/public/scenario.json` lists source URLs/checksums, transformations, selection counts, assumptions and the checksum of `environment.npz`. These local files are necessary for your complete local audit trail.

## Configuration

`gridwater run --config configs/pilot.json --output runs/new-pilot` runs the synthetic pilot. Add `--scenario data/processed/public` and use `configs/public_trace.json` for public replay. Synthetic seeds regenerate all scenarios. Repeating a seed with the same public scenario does not create an independent sample and is not used for confidence intervals.

| Field | Meaning |
|---|---|
| `seeds` | Distinct paired synthetic scenario seeds; public replay normally uses one |
| `days`, `test_days`, `train_days`, `jobs_per_day` | Synthetic fixture sizes and chronological training cut |
| `alpha` | One-sided block miscoverage target; not a rolling joint-safety guarantee |
| `horizon` | Slots per optimization; cannot exceed the 24-slot calibrated path for non-point risk policies |
| `policies` | Explicit list; unknown names fail |
| `time_limit` | Seconds per MILP; status/gap retained |
| `water_weight` | Optional energy–water objective sweep coefficient for core joint/point/oracle variants |
| `water_target_l` | Optional expected total-water limit per planning horizon |
| `max_site_it_kwh` | Optional cumulative task IT-energy cap per site/evaluation window |
| `replan_every` | Number of slots between optimization calls; running tasks remain fixed |

The API accepts custom `Site`, `Job`, `Environment` and `Policy` values. Saved scenario arrays must have shape [time, regions] or [time, regions, 3] as documented in `model.py`. No missing or non-finite values are accepted. Files load with NumPy pickles disabled.

## Outputs

- `config.json`, `manifest.json`: configuration, package versions, source/data hashes and timings.
- `summary.csv`: offered/completed jobs, energy/water, violations, deadlines, cache/coordination and runtime metrics.
- `coverage.json`: empirical marginal/path coverage, absolute errors and interval margins by variable.
- `paired_effects.json`: exploratory paired bootstrap intervals across synthetic scenario seeds; no confirmatory p-values or climate-year interpretation.
- `failures.json`: exceptions from every attempted run; any failure makes the command exit unsuccessfully.
- `seed-N/POLICY/result.json`: hourly accounting, placements, forecast objective components, unserved IDs and per-call solver statuses/gaps.
- `comparison.svg`, `comparison.pdf`: plots directly generated from summary values. They show means, not significance claims.

`block_bootstrap` is provided for a sufficiently long daily series but refuses less than two blocks. Four public evaluation days are insufficient for a seven-day-block confidence interval. Do not replace that limitation with independent-hour statistics.

## Further experiments

`python scripts/run_sweeps.py --output runs/sweeps` performs small explicitly exploratory energy–water and replanning sweeps. It records each complete config and does not overwrite runs. Increase seeds/time spans after inspecting failures, then preregister a separate final study.

The full initial research brief includes experiments that require more data/models. See `limitations.md`; a command completing successfully does not imply all original research requirements are fulfilled.
