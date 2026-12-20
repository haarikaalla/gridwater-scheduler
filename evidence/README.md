# Parameter and data provenance

`parameters.json` is the source register; `downloads.json` pins exact source files by SHA-256. Raw source datasets are not redistributed here. Retrieval was performed on 17 December 2026. No local GPU or facility measurements were taken.

| Source | Use | Licence / boundary |
|---|---|---|
| [EIA electricity data](https://www.eia.gov/about/copyrights_reuse.php) | Observed hourly balancing-authority demand | US government public-domain data; attribution retained; demand is not congestion |
| [NOAA Global Hourly](https://www.ncei.noaa.gov/products/land-based-station/integrated-surface-database) | Temperature and station coordinates | US government public data; recorded stations are hypothetical facility proxies |
| [Alibaba GPU2020](https://github.com/alibaba/clusterdata/tree/master/cluster-trace-gpu-v2020) | Task starts/durations and resources | Dataset attribution retained; raw archive not redistributed; individual tasks are not full dependency-aware jobs |
| [WRI Aqueduct 4.0](https://github.com/wri/Aqueduct40) | Baseline annual catchment stress | CC BY 4.0; Kuzma et al. 2023, DOI 10.46830/writn.23.00061; not live water supply |
| [Zeus NSDI 2023](https://www.usenix.org/conference/nsdi23/presentation/you) | Published V100 power/epoch-time measurements | Pinned source repository, Apache-2.0; licence retained in ZEUS-LICENSE.txt; no new measurement claimed |
| [Google PUE reporting](https://datacenters.google/efficiency/) | Published PUE scenario | Fleet measurement transferred as an assumption to hypothetical sites |
| [Google AI environmental measurement](https://services.google.com/fh/files/misc/measuring_the_environmental_impact_of_delivering_ai_at_google_scale.pdf) | Consumptive WUE 1.15 L/IT-kWh, average consumed fraction 0.8 | Section 3.3; 2023/2024 supporting-data-center average; not regional hourly coefficients |
| [Macknick et al. 2012](https://doi.org/10.1088/1748-9326/7/4/045802) | NGCC cooling-tower consumption range | Table 2: median 205, range 130–300 US gal/MWh; literature-derived technology factors, not measured local grids; paper text/figures not redistributed |

The 2011 NREL report has a different median (198 US gal/MWh); this checkpoint explicitly uses the **2012** table. Conversion is US gal/MWh × 3.785411784 / 1000 = L/kWh. Cooling energy is already included in PUE and is not added again. Direct consumption is WUE × IT energy; indirect consumption is electricity-water intensity × facility energy. Withdrawal is a separate quantity and is never added to consumption.

Published AWS withdrawal-style WUE is not substituted into the consumptive-water field. Unmeasured idle, network, cooling response, prices and capacity values remain explicitly assumed. Sensitivity endpoints are labelled as assumed when a published range is unavailable.

## Additional verification, 20 December 2026

Alibaba GPU2020 [directory licence](https://github.com/alibaba/clusterdata/blob/master/cluster-trace-gpu-v2020/LICENSE) was verified as CC BY 4.0, Git blob `a2c95fc1559c88a47f83793422c3fc20424e1f21`. Attribution: Alibaba Cluster Trace Program, GPU v2020. The new replay transforms successful single-instance task starts, durations and requested resources; filters, rounding, inferred deadlines and hypothetical sites are documented. Raw source archives are not redistributed. The official licence is not inferred from the repository root.
