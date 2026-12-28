# Paired comparator guard and its exact limits

The reference completes the same modeled workload immediately in the lowest-energy feasible published power mode. A proposed reservation includes active energy and any allocated waiting energy. The guard uses the same carbon realization for both reservations rather than comparing two unrelated upper bounds.

Let `d[t]` be candidate minus reference facility kWh in interval t, and the supplied carbon set be `max(0, forecast[t] - radius) <= carbon[t] <= forecast[t] + radius`. The maximum paired carbon difference over this box is the sum of `d[t] * upper[t]` for nonnegative d and `d[t] * lower[t]` for negative d. This follows because each interval's linear term is maximized at the appropriate endpoint. Thus, if the computed sum is nonpositive, every carbon path inside that box has nonpositive paired carbon difference. The code tests this against all vertices of a small box.

Additionally, the guard requires modeled energy and water no greater than the immediate-cap reference, and the same modeled workload must fit its deadline. The reference itself has zero difference and is always available when feasible. Insufficient calibration explicitly returns the reference.

This is a conditional algebraic property of interval optimization, not a new conformal result or a claim of novel robust optimization. The carbon box uses a historical path-error order statistic; temporal dependence, shifts and coefficient transfer mean its nominal alpha is not a verified operational risk level. A zero-radius ablation tests the role of the uncertainty guard. A positive carbon result requires observed error-set validity, but energy/water comparisons remain conditional on the assumed physical model in all cases.

With a fixed power curve and constant water coefficients, immediate capping already minimizes active energy. Waiting at positive standby power often cannot satisfy the no-additional-energy constraint. Frequent fallback is therefore a meaningful negative result, not a solver failure. The guard does not relax grid limits, water budgets or deadlines. It does not migrate or control production jobs.

## Further evidence required

- Independently observed site power/runtime and water/weather relationships; equal training-quality validation.
- Public multi-region traces and matched-service tests of the fleet policy.
- Separate errors for job duration, site efficiency and carbon; realistic transfer/idle ownership.
- A protocol reviewed before final testing, and a full-text novelty review against existing robust scheduling and water-aware systems.

No agent or LLM framework is added: the current deficiency is evidence and decision correctness, not orchestration functionality.
