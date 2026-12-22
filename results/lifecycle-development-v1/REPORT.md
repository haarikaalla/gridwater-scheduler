# Allocated whole-run footprint: development results

540 executed simulated reservations; 108 matched-work episodes; all complete one nominal training workload within the configured deadline.

| Method | Energy reduction % | Modeled water reduction % | Carbon reduction % | Carbon harm episodes |
|---|---:|---:|---:|---:|
| immediate-nominal | 0.000 | 0.000 | 0.000 | 0/108 |
| carbon-window-nominal | -54.722 | -54.722 | -46.119 | 54/108 |
| lifecycle-carbon-nominal | -2.423 | -2.423 | 0.778 | 12/108 |
| immediate-capped | 33.671 | 33.671 | 33.691 | 0/108 |
| joint-budget-capped | 32.768 | 32.768 | 34.688 | 0/108 |

Percentages are arithmetic means of paired episode percentage changes, not savings summed over a live facility. The joint-budget gate uses forecasts: realized carbon can still worsen. Constant water coefficients make water proportional to energy here; this is a sensitivity demonstration, not evidence of realistic regional water trade-offs.

Carbon source: NESO Great Britain Carbon Intensity API, CC BY 4.0. Its actual field estimates generation intensity from metered generation. Published Zeus V100 power/epoch-time profiles are transferred to an assumed one-hour workload. PUE 1.10, WUE 1.15 L/IT-kWh and NGCC water intensity are scenario transfers, not verified British facility measurements. Standby power is assumed.

Each episode models a dedicated device reserved from arrival until completion, then released. This boundary differs from the existing always-on fleet simulator. Do not add this standby energy to those existing results. No synthetic carbon fallback is allowed. Historical API forecasts are preserved but not used because issuance provenance is not verified.

The methods are deterministic baselines and a finite-candidate constrained optimizer. No first-of-kind novelty, real deployment, final held-out validation, independent-sample confidence interval or journal acceptance claim is made. Existing result directories are unchanged.
