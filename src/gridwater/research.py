"""Development-only uncertainty variants and explicit diagnostic accounting.

None of these classes changes the production baseline or relaxes physical limits.
CVaR is a tail-score envelope experiment, not a CVaR scheduling formulation.
"""
import math
import numpy as np
from .forecast import Calibrator, seasonal_forecast, finite_quantile


class ResearchCalibrator(Calibrator):
    @classmethod
    def fit_variant(cls, values, train_end, calibration_end, alpha=.05,
                    variant='joint', period=24, window_blocks=40):
        base = Calibrator.fit(values, train_end, calibration_end, alpha, period)
        obj = cls(base.scale, base.scores, alpha, period)
        obj.variant = variant
        obj.train_end = train_end
        obj.calibration_end = calibration_end
        obj.window_blocks = window_blocks
        obj.family_q = None
        if variant == 'family-budgets':
            scores = [[], []]
            for t in range(train_end, calibration_end-period+1, period):
                z = (values[t:t+period]-seasonal_forecast(values[:t], period))/obj.scale
                scores[0].append(float(z[:, :, :2].max()))
                scores[1].append(float(z[:, :, 2].max()))
            # Equal predeclared budgets across grid and water; max within family.
            obj.family_q = [max(0., finite_quantile(s, alpha/2)) for s in scores]
        elif variant == 'score-cvar':
            # Exact empirical upper-tail mean, including fractional boundary mass.
            s = np.sort(obj.scores)[::-1]
            mass = alpha*len(s)
            full = int(math.floor(mass))
            tail = (s[:full].sum() + (mass-full)*s[min(full, len(s)-1)])/mass
            obj.q = max(obj.q, float(tail))
        elif variant not in ('joint', 'rolling-joint'):
            raise ValueError('Unknown research calibration variant')
        return obj

    def predict(self, history, horizon, mode='joint'):
        if mode != 'joint':
            return super().predict(history, horizon, mode)
        if horizon > self.period:
            raise ValueError('Horizon exceeds calibrated path length')
        point = seasonal_forecast(history, horizon, self.period)
        margin = self.q*self.scale
        if self.variant == 'family-budgets':
            margin = self.scale*np.array([self.family_q[0], self.family_q[0], self.family_q[1]])
        elif self.variant == 'rolling-joint':
            # Only fully observed blocks, anchored to training boundary; no future labels.
            origins = list(range(self.train_end, len(history)-self.period+1, self.period))
            origins = origins[-self.window_blocks:]
            scores = [float(np.max((history[t:t+self.period]-seasonal_forecast(
                history[:t], self.period))/self.scale)) for t in origins]
            margin = max(0., finite_quantile(scores, self.alpha))*self.scale
        upper = point+margin
        upper[:, :, 1] = np.maximum(1., upper[:, :, 1])
        return point, upper


def diagnose(env, sites, calibration, start, stop, horizon=12, mode='joint'):
    """Counterfactual idle-only envelopes at each origin, not rejection causality."""
    rows = []
    for t in range(start, stop):
        h = min(horizon, stop-t)
        point, upper = calibration.predict(env.values[:t], h, mode)
        truth = env.values[t:t+h]
        for r, site in enumerate(sites):
            point_slack = env.grid_cap_kw[t:t+h, r]-point[:, r, 0]-site.idle_kw*point[:, r, 1]
            bound_slack = env.grid_cap_kw[t:t+h, r]-upper[:, r, 0]-site.idle_kw*upper[:, r, 1]
            row = {'slot': t, 'region': site.name,
                   'point_idle_grid_infeasible': bool(np.any(point_slack < -1e-8)),
                   'bound_idle_grid_infeasible': bool(np.any(bound_slack < -1e-8)),
                   'minimum_grid_slack_kw': float(bound_slack.min())}
            for k, name in enumerate(('background_kw', 'pue', 'wue_l_per_it_kwh')):
                row[name+'_bias'] = float(np.mean(point[:, r, k]-truth[:, r, k]))
                row[name+'_mae'] = float(np.mean(np.abs(point[:, r, k]-truth[:, r, k])))
                row[name+'_margin'] = float(np.mean(upper[:, r, k]-point[:, r, k]))
            rows.append(row)
    return rows


def water_accounting(it_kwh, pue, consumption_wue, indirect_consumption,
                     withdrawal_wue=None, indirect_withdrawal=None):
    """Consumption and withdrawal are separate totals, never summed together."""
    vals = [it_kwh, pue, consumption_wue, indirect_consumption]
    if not all(np.isfinite(x) and x >= 0 for x in vals) or pue < 1:
        raise ValueError('Invalid accounting inputs')
    if any(x is not None and (not np.isfinite(x) or x < 0)
           for x in (withdrawal_wue, indirect_withdrawal)):
        raise ValueError('Invalid withdrawal coefficients')
    if withdrawal_wue is not None and withdrawal_wue < consumption_wue:
        raise ValueError('Withdrawal cannot be smaller than consumption')
    if indirect_withdrawal is not None and indirect_withdrawal < indirect_consumption:
        raise ValueError('Indirect withdrawal cannot be smaller than consumption')
    return {'direct_consumption_l': it_kwh*consumption_wue,
            'indirect_consumption_l': it_kwh*pue*indirect_consumption,
            'direct_withdrawal_l': None if withdrawal_wue is None else it_kwh*withdrawal_wue,
            'indirect_withdrawal_l': None if indirect_withdrawal is None else it_kwh*pue*indirect_withdrawal}


def scarcity_budget(reference_l, stress_score, rule='reciprocal'):
    """Scenario allocation rule, NOT a physical supply or regulatory water budget."""
    if not np.isfinite(reference_l) or reference_l < 0 or not np.isfinite(stress_score) or not 0 <= stress_score <= 5:
        raise ValueError('Budget must be nonnegative and Aqueduct score in [0,5]')
    if rule == 'fixed':
        return reference_l
    if rule == 'reciprocal':
        return reference_l/(1+stress_score)
    if rule == 'linear':
        return reference_l*(1-.15*stress_score)
    raise ValueError('Unknown budget rule')
