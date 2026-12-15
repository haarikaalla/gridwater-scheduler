# Evidence boundaries and remaining work

This repository implements an executable research baseline and selected extensions. It is not a completed journal study.

- Grid demand is not transmission congestion. The public replay normalizes EIA demand using training-only means and imposes hypothetical local caps. It does not estimate actual grid capacity or reserve margins.
- NOAA dry-bulb temperature drives illustrative PUE/WUE functions. No facility cooling measurements, wet-bulb cooling validation or measured water consumption are used.
- Public-replay carbon intensity, prices and indirect-water factors are assumed constants. They cannot support empirical carbon/cost/indirect-water savings claims.
- Aqueduct watershed mapping is not implemented. Scarcity factors are configurable scenarios, set to one in the public replay. They are not measured basin risk.
- The Alibaba example replays sampled successful single-instance GPU tasks, with observed execution starts as synthetic release times and known quantized service durations. Full job dependencies, queue arrivals, failures and runtime prediction are not reconstructed. This selection is not representative of all AI workloads.
- Transfer and cache reuse are simplified synthetic experiments. Cache capacity is model-storage capacity, distinct from task GPU memory. No true prefix identities exist in the selected trace.
- The eco power profile is a hypothetical sensitivity input. No physical GPU profiling or power-cap deployment occurred.
- Running tasks are never migrated. Outage recovery, checkpointing and resource failures need an expanded event model.
- Environmental envelopes can make fixed idle/running load infeasible. The strict risk policy may reject substantial work. Lower consumption on fewer completed jobs is not a valid savings claim.
- The 24-hour block calibrator has no universal guarantee under temporal dependence or distribution shift. Daily joint violation metrics and rolling horizon calibration are different events.
- Baselines are original reference implementations. WaterWise, WACE, GCOS and published DRO methods are not reproduced. They remain mandatory competitors before strong research claims.
- The first study uses a small number of synthetic scenarios and one four-day public replay. Seasonal, out-of-region and held-out workload generalization are unfinished. Confidence intervals across synthetic seeds do not represent uncertainty over climates or facilities.
- Regional bidding is a sequential in-process heuristic; its logical message count is not production communication latency. There are no LLM agents, MARL training, or distributed-system guarantees.
- Current manifests record time and dependency/source hashes but not peak resident memory. Solver timeouts and failures are retained. Some advanced metrics in the initial brief remain future work.
- Literature review is a scoping review with unresolved full-text records. No novelty, Q1 status, acceptance or submission-readiness claim is made. A manuscript has not been drafted.

## Requirements disposition

Implemented core: environmental accounting, causal seasonal forecasting, joint block calibration, risk/robust/point scheduling, rolling budgets, capacity/deadline handling, baseline comparisons, reproducibility metadata, tests and vector figures.

Implemented exploratory extensions: bounded model cache, cooperative/independent placement, power-mode sensitivity and regional energy cap. These remain optional; effectiveness is to be judged at comparable service levels.

Still required for a full study: additional forecasting models, calibrated runtime uncertainty, validated physical coefficients, real scarcity mapping, published-method reproductions, larger seasonal/generalization experiments, hardware-backed power profiles, and confirmatory statistics. The original Phase 1 requirement map is retained as a historical planning document, not a completion checklist.
