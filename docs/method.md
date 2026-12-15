# Implemented method

## Scope

The simulator operates in fixed slots with release, dispatch, load-complete and completion events at slot boundaries. It is not a continuous-time digital twin. Jobs are non-preemptive. GPU count and main memory are reserved during loading and execution. Multiple GPU types, CPU bottlenecks, bandwidth contention and active migration are not modelled.

Each job has a supplied service duration; the synthetic fixture generates it, and the public replay uses quantized observed task durations. This is an idealized known-service-time assumption, not a leakage-free duration predictor. Environmental forecasts remain causal. A future runtime-prediction study must separate predicted reservation duration from actual simulation duration and handle overruns.

## Decision variables and feasible set

At time t, candidates enumerate arrived job j, region r, start s and a finite power mode p. Binary x[j,r,s,p] selects a candidate. Binary q[j] leaves the job unscheduled in this plan:

$$\sum_{r,s,p}x_{jrsp}+q_j=1.$$

Only starts equal to t are committed. Unscheduled tasks remain pending until their deadlines; q is not silently counted as completed. Candidates end before both the deadline and horizon boundary. GPU and memory constraints sum every overlapping reservation, including running tasks.

Let b be background grid load, u IT power including idle, PUE facility overhead, w direct WUE in litres per IT kWh, and Δt slot duration. Accounting is:

$$E_{IT}=u\Delta t,\quad E_{facility}=PUE\,E_{IT},\quad W_{direct}=wE_{IT},\quad W_{indirect}=I_{water}E_{facility}.$$

Network transfer energy is reported outside the facility load boundary. Its carbon uses the destination carbon coefficient as an explicitly simplified proxy; network water is omitted. Transfer cost uses GB × tariff; network electricity is not separately purchased again in the facility bill. Idle energy is retained regardless of admission.

Grid constraints use upper environmental bounds:

$$\bar b_{rh}+\overline{PUE}_{rh}u_{rh}\le K_{rh}.$$

Water constraints use already realized daily consumption, forecast consumption of running tasks and candidate consumption:

$$W^{spent}_{rd}+\sum_{h\in d\cap H}\bar w_{rh}u_{rh}\Delta t\le B_{rd}.$$

A partial horizon does not reserve idle water beyond its end. Consequently, late-day feasibility can deteriorate. If fixed running/idle demand already violates the predicted envelope, the solver reports infeasibility and dispatches nothing; it does not relax the risk constraints. Background-caused realized violations remain in metrics. This strict policy is intentionally conservative and is a known pilot weakness.

The optional `water_target_l` constrains total expected direct+indirect water **per planning horizon**, separate from a calendar-day direct-water budget. `max_site_it_kwh` limits cumulative incremental task IT energy per region over evaluation, including committed future work. This is a simple regional cap, not a complete environmental-justice model.

## Objective and admission fairness

Candidate cost is a configurable weighted sum of facility+transfer energy, direct+indirect water, carbon, financial cost and release-to-completion time. The grid-only reference minimizes demand-weighted facility energy (kWh × background kW), a load-exposure proxy rather than a congestion or peak-optimal guarantee. The cache-only reference minimizes completion time with cache-enabled loading. Weights have implied reciprocal metric units; the current implementation does not normalize using test data. Compare several weights or water targets, not just the default 1 kWh-equivalent to 0.3 litre coefficient.

A per-plan rejection penalty greater than the sum of all possible assignment costs makes task count lexicographically dominant. This protects against trivial all-reject optima, but maximizes count rather than total GPU work. Report offered/completed jobs, GPU utilization and consumption together. There is no hard minimum-service guarantee under infeasible budgets.

## Forecasts and uncertainty

Seasonal naive forecasts repeat the preceding 24 observations; every non-oracle forecast reads history strictly before t. Training residual standard deviations scale variables/regions. Non-overlapping 24-slot calibration blocks use the maximum standardized one-sided residual across all sites, times and environmental variables. The quantile rank is ceil((n+1)(1−alpha)); insufficient calibration blocks raise an error rather than silently claiming a target.

The joint policy uses that quantile; the robust reference uses the maximum calibration score; the deterministic policy uses point forecasts. Carbon, price and indirect-water coefficients use causal seasonal forecasts. Calibration excludes the test period with a purge day in supplied configs.

Under exchangeable blocks, simultaneous bounds have the usual split-conformal interpretation. Actual time series, rolling policies and cooling-model error do not automatically satisfy those assumptions. Forecast path coverage is evaluated on non-overlapping days. Repeated rolling decisions do not inherit a whole-day violation guarantee merely from alpha. All safety conclusions here are empirical and model-conditional.

## Cache and cooperative extensions

The cache is an LRU model-object store keyed by tenant and exact model/version string, with object sizes and bounded capacity. Cold loads incur latency, bytes, energy and transfer cost. Entries become available after loading finishes. Hits avoid those costs; running jobs retain their own memory reservation after cache eviction. Same-time cold loads may duplicate transfers conservatively. Future tentative cache hits are recomputed before dispatch.

There is no KV-cache or prefix-cache implementation, training gradient reuse, cross-tenant sharing, or cache-network contention. Public tasks use unique keys and zero assumed model-size to avoid inventing reuse evidence; cache experiments are synthetic only.

The cooperative policy uses one in-process bidder per region. It offers that region's lowest-cost feasible candidate for each EDF-ordered job; the coordinator reserves resources atomically. Message counts are logical bid calls, not network measurements. The independent baseline restricts jobs to their declared home and is intentionally a different routing capability. Compare the cooperative heuristic to the centralized solver for cost/runtime, not a claim that it beats the full-information optimum.

## Power and adaptation

Power modes specify a power ratio and independent slowdown. Duration is rounded up after slowdown; energy can rise despite lower power. The example eco profile (0.7 power, 1.4 slowdown) is assumed and labelled, not measured. Default core A uses nominal power only. Rolling scheduling fixes running work and adapts pending work; it does not migrate or restart active training jobs. `replan_every` supports a fixed-cadence ablation.

## Complexity and feasibility

With J pending jobs, R regions, H slots and P modes, candidate count is O(JRHP). Resource/water rows grow with RH plus J and region-day groups. Enumeration and matrix construction may become expensive; binary scheduling is combinatorial, and HiGHS has no polynomial runtime guarantee. Record candidates, runtime, solver status and optimality gap. Integer incumbents are independently checked against all linear bounds before dispatch; invalid incumbents are rejected. Time limits remain visible even when a valid incumbent exists.
