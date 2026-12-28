"""Conditional footprint protection relative to immediate power capping.

The robust counterpart is elementary interval optimization, not a new statistical
guarantee. Its protection is conditional on the supplied carbon box and fixed
power/runtime/water model being valid. All default environmental budgets are kept.
"""
import math
import numpy as np
from .lifecycle import Reservation, overlap_hours, select, footprint, causal_carbon_forecast


def energy_vector(reservation, n, pue=1.1):
    r = reservation
    return pue * (overlap_hours(r.start_h, r.end_h, .5, n) * r.active_kw
                  + overlap_hours(r.arrival_h, r.start_h, .5, n) * r.standby_kw)


def paired_carbon_upper(delta_kwh, forecast, radius):
    """Exact supremum of the paired carbon difference over a shared interval box."""
    d, f = np.asarray(delta_kwh, dtype=float), np.asarray(forecast, dtype=float)
    if d.shape != f.shape or d.ndim != 1 or not np.all(np.isfinite(d)) or not np.all(np.isfinite(f)) or np.any(f < 0):
        raise ValueError('Invalid energy difference or carbon forecast')
    if not math.isfinite(radius) or radius < 0:
        raise ValueError('Need a finite nonnegative radius')
    lower, upper = np.maximum(0., f - radius), f + radius
    return float(np.where(d >= 0, d * upper, d * lower).sum())


def historical_radius(observations, arrival_h, horizon_h=8, history_days=21, alpha=.05):
    """Absolute path-error order statistic using only completed historical blocks.

    Temporal dependence and distribution shift mean the nominal quantile is not an
    operational guarantee. Insufficient rank returns infinity (caller must abstain).
    """
    values = np.asarray(observations, dtype=float)
    origin = round(arrival_h * 2)
    if not math.isclose(origin, arrival_h * 2) or not 48 <= origin <= len(values) or not 0 < alpha < 1:
        raise ValueError('Invalid origin or alpha')
    width = round(horizon_h * 2)
    if width < 1 or not math.isclose(width, horizon_h * 2):
        raise ValueError('Invalid horizon')
    start = max(48, origin - history_days * 48)
    scores = []
    for t in range(start, origin - width + 1, width):
        buf = np.zeros(t + width)
        buf[:t] = values[:t]
        pred = causal_carbon_forecast(buf, t / 2, method='damped_persistence')
        scores.append(float(np.max(np.abs(values[t:t+width] - pred[t:t+width]))))
    rank = math.ceil((len(scores) + 1) * (1 - alpha))
    radius = float(np.sort(scores)[rank-1]) if 1 <= rank <= len(scores) else math.inf
    return radius, {'calibration_blocks': len(scores), 'rank': rank,
                    'last_observed_slot_exclusive': origin, 'horizon_hours': horizon_h,
                    'nominal_alpha': alpha, 'guarantee': 'empirical dependent-block diagnostic only'}


def select_guard(arrival_h, forecast, profiles, standby_kw, config, radius):
    """Choose a shift only if energy/water do not exceed immediate capped execution."""
    base, reference = select('immediate-capped', arrival_h, forecast, profiles, standby_kw, config)
    if math.isinf(radius) and radius > 0:
        return base, reference, {'reason': 'insufficient_calibration', 'paired_upper_kg': 0.0}
    if not math.isfinite(radius) or radius < 0:
        raise ValueError('Invalid uncertainty radius')
    n = len(forecast)
    base_vec = energy_vector(base, n, config['pue'])
    candidates = [(base, reference, 0.0)]
    for profile in profiles:
        duration = config['nominal_training_hours'] * profile['slowdown']
        for delay in np.arange(0, config['maximum_delay_hours'] + 1e-9, config['delay_step_hours']):
            if delay + duration > config['deadline_hours'] + 1e-9 or arrival_h + delay + duration > n * .5 + 1e-9:
                continue
            r = Reservation(arrival_h, arrival_h + float(delay), arrival_h + float(delay) + duration,
                            profile['average_power'] / 1000, standby_kw, str(int(profile['power_limit'])) + 'W')
            outcome = footprint(r, forecast, pue=config['pue'], wue=config['consumptive_wue_l_per_it_kwh'],
                                indirect=config['indirect_consumption_l_per_facility_kwh'])
            if any(outcome[k] > reference[k] + 1e-12 for k in ('energy_kwh', 'water_l')):
                continue
            bound = paired_carbon_upper(energy_vector(r, n, config['pue']) - base_vec, forecast, radius)
            if bound <= 1e-12:
                candidates.append((r, outcome, bound))
    chosen, predicted, bound = min(candidates, key=lambda x: (x[2], x[1]['carbon_kg'], x[1]['completion_h']))
    return chosen, predicted, {'reason': 'reference' if chosen == base else 'paired_box_pass',
                                'paired_upper_kg': bound}
