"""Causal seasonal forecasts and one-sided simultaneous block calibration.

Finite-sample quantiles require exchangeable blocks. Real time series generally
violate that premise: empirical coverage is reported, never promised.
"""
import math
import numpy as np


def seasonal_forecast(history, horizon, period=24):
    history = np.asarray(history, dtype=float)
    if history.ndim != 3 or len(history) < period or horizon < 1:
        raise ValueError("Need at least one complete seasonal history")
    return history[-period:][np.arange(horizon) % period].copy()


def finite_quantile(scores, alpha):
    scores = np.asarray(scores, dtype=float)
    if not 0 < alpha < 1 or scores.ndim != 1 or not len(scores) or not np.all(np.isfinite(scores)):
        raise ValueError("Invalid scores/alpha")
    rank = math.ceil((len(scores) + 1) * (1 - alpha))
    if rank > len(scores):
        raise ValueError("Too few calibration blocks for this alpha; collect more data")
    return float(np.sort(scores)[rank - 1])


class Calibrator:
    def __init__(self, scale, scores, alpha, period=24):
        self.scale = np.asarray(scale, dtype=float)
        self.scores = np.asarray(scores, dtype=float)
        self.alpha = alpha
        self.period = period
        self.q = max(0., finite_quantile(scores, alpha))
        self.robust_q = max(0., float(np.max(scores)))

    @classmethod
    def fit(cls, values, train_end, calibration_end, alpha=.1, period=24):
        values = np.asarray(values, dtype=float)
        if train_end < 2 * period or calibration_end > len(values) or calibration_end <= train_end:
            raise ValueError("Invalid chronological split")
        # Scale only uses training residuals. Calibration is never used to fit it.
        residual = values[period:train_end] - values[:train_end-period]
        scale = np.maximum(np.std(residual, axis=0), [1e-6, 1e-6, 1e-6])
        scores = []
        for origin in range(train_end, calibration_end-period+1, period):
            pred = seasonal_forecast(values[:origin], period, period)
            scores.append(float(np.max((values[origin:origin+period] - pred) / scale)))
        return cls(scale, scores, alpha, period)

    def predict(self, history, horizon, mode='joint'):
        point = seasonal_forecast(history, horizon, self.period)
        if mode == 'point':
            return point, point.copy()
        if mode not in ('joint', 'robust'):
            raise ValueError("Use actual future explicitly for oracle")
        if horizon > self.period:
            raise ValueError("Horizon exceeds calibrated path length")
        upper = point + (self.q if mode == 'joint' else self.robust_q) * self.scale
        upper[:, :, 1] = np.maximum(upper[:, :, 1], 1)
        return point, upper

    def evaluate(self, values, start, end):
        covered, marginal, errors, widths = [], [], [], []
        for origin in range(start, end-self.period+1, self.period):
            point, upper = self.predict(values[:origin], self.period)
            truth = values[origin:origin+self.period]
            covered.append(bool(np.all(truth <= upper)))
            marginal.append(np.mean(truth <= upper, axis=(0, 1)).tolist())
            errors.append(np.mean(np.abs(truth-point), axis=(0, 1)).tolist())
            widths.append(np.mean(upper-point, axis=(0, 1)).tolist())
        return {'target_coverage': 1-self.alpha, 'n_nonoverlapping_blocks': len(covered),
                'path_coverage': float(np.mean(covered)) if covered else None,
                'marginal_coverage': np.mean(marginal, axis=0).tolist() if marginal else [],
                'mae_by_variable': np.mean(errors, axis=0).tolist() if errors else [],
                'upper_margin_by_variable': np.mean(widths, axis=0).tolist() if widths else [],
                'q': self.q, 'calibration_blocks': len(self.scores),
                'guarantee': 'Empirical evaluation; no time-series or conditional safety guarantee'}
