# Read-only path toward real measurements

The current research results are simulations with public inputs. To begin collecting local evidence, install the optional NVIDIA-supported `nvidia-ml-py` binding in a hardware-enabled environment and sample an existing workload:

```bash
python scripts/measure_gpu.py --output runs/gpu-observation-001 --seconds 60 --interval 1 --device 0
```

The sampler reads NVML device power only. It does not start a training job, change a power cap, migrate work, alter a scheduler or write to a cloud account. Capture a baseline and each intervention as separate, explicitly controlled runs; preserve the training configuration and model-quality results. Raw power is a measurement; trapezoidal energy integration is derived. CPU, host, cooling and networking energy are excluded. GPU power is not a water meter. Sampling gaps, failures and missing bindings are reported; unavailable values stay missing, not zero.

[The recorded environment check](../../results/measurement-readiness-v1/status.json) did not produce a valid power measurement. Hardware experiments remain outstanding.

To collect public historical carbon inputs:

```bash
python scripts/capture_carbon_snapshot.py --start 2024-01-15T00:00Z --end 2024-01-17T00:00Z --output runs/carbon-snapshot-001
```

This contacts the official [NESO API](https://api.carbonintensity.org.uk/) (CC BY 4.0), stores exact source bytes and a retrieval manifest, and requires continuous half-hour `actual` values. The API's `actual` values are generation-based estimates. A current request may fail when recent actuals are unavailable; no forecast or synthetic replacement is inserted. Do not map Great Britain carbon data onto the US fleet regions. Historical forecast fields do not by themselves establish what a scheduler could have known in real time.

NVIDIA reference: [NVML and nvidia-smi documentation](https://docs.nvidia.com/deploy/nvidia-smi/index.html). This bridge prepares data collection; it is not a measured savings experiment or a deployed controller.
