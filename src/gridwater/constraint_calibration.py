"""Experimental simultaneous calibration of grid load and consumptive WUE.

The load interval is fixed before calibration. Endpoint envelopes cover the
whole interval by affine interpolation; no environmental limit is changed.
Exchangeability of time blocks is NOT assumed to hold in operational data.
"""
import numpy as np
from .forecast import Calibrator, seasonal_forecast


class ConstraintCalibrator(Calibrator):
    @classmethod
    def fit(cls, values, train_end, calibration_end, load_min, load_max,
            alpha=.05, period=24):
        values = np.asarray(values, dtype=float)
        lo, hi = np.asarray(load_min, dtype=float), np.asarray(load_max, dtype=float)
        if (lo.shape != (values.shape[1],) or hi.shape != lo.shape or
                not np.all(np.isfinite([lo, hi])) or np.any(lo < 0) or np.any(hi <= lo)):
            raise ValueError('Need a finite, nonnegative, nonempty load interval per region')
        # Reuse chronological validation, not the variable-wise calibrated score.
        Calibrator.fit(values, train_end, calibration_end, alpha, period)
        def transform(v):
            return np.stack((v[:, :, 0]+lo*v[:, :, 1],
                             v[:, :, 0]+hi*v[:, :, 1], v[:, :, 2]), axis=2)
        residual = transform(values[period:train_end])-transform(values[:train_end-period])
        scale = np.maximum(np.std(residual, axis=0), 1e-6)
        # Nondecreasing grid margin ensures nonnegative scheduling coefficients.
        scale[:, 1] = np.maximum(scale[:, 1], scale[:, 0])
        scores = []
        for t in range(train_end, calibration_end-period+1, period):
            error = transform(values[t:t+period])-transform(seasonal_forecast(values[:t], period, period))
            scores.append(float(np.max(error/scale)))
        obj = cls(scale, scores, alpha, period)
        obj.load_min, obj.load_max = lo.copy(), hi.copy()
        return obj

    def predict(self, history, horizon, mode='joint'):
        if horizon < 1 or horizon > self.period:
            raise ValueError('Horizon outside calibrated path')
        point = seasonal_forecast(history, horizon, self.period)
        if mode == 'point':
            return point, point.copy()
        if mode not in ('joint', 'robust'):
            raise ValueError('Unknown calibrated mode')
        q = self.q if mode == 'joint' else self.robust_q
        slope = q*(self.scale[:, 1]-self.scale[:, 0])/(self.load_max-self.load_min)
        bound = point.copy()
        bound[:, :, 0] += q*self.scale[:, 0]-self.load_min*slope
        bound[:, :, 1] += slope
        bound[:, :, 2] += q*self.scale[:, 2]
        # The first two returned columns encode ONE affine grid-load bound.
        # They are not marginal upper bounds on background and PUE separately.
        return point, bound

    def evaluate(self, values, start, end):
        covered = []
        for t in range(start, end-self.period+1, self.period):
            _, bound = self.predict(values[:t], self.period)
            actual = values[t:t+self.period]
            endpoint_ok = [np.all(actual[:, :, 0]+u*actual[:, :, 1] <=
                                  bound[:, :, 0]+u*bound[:, :, 1]+1e-10)
                           for u in (self.load_min, self.load_max)]
            covered.append(bool(all(endpoint_ok) and np.all(actual[:, :, 2] <= bound[:, :, 2]+1e-10)))
        return {'target_coverage': 1-self.alpha, 'n_nonoverlapping_blocks': len(covered),
                'path_coverage': float(np.mean(covered)) if covered else None,
                'coverage_event': 'both grid-load endpoints and WUE, all regions and hours',
                'q': self.q, 'calibration_blocks': len(self.scores),
                'load_min_kw': self.load_min.tolist(), 'load_max_kw': self.load_max.tolist(),
                'guarantee': 'Empirical block coverage only; not rolling policy safety or time-series guarantee'}
