"""Adaptive combined-load conformal calibration (prior-art ACI + endpoint envelope).

Builds on ConstraintCalibrator (affine combined-load bounds at [load_min, load_max]
jointly with consumptive WUE) and adds:
  1. Pluggable strictly causal forecasters (seasonal_naive / mean / ewma / residual_ar1).
  2. Adaptive Conformal Inference (ACI; Gibbs & Candes 2021) updating the effective
     miscoverage target alpha_t causally after each fully observed calibration block.
  3. Optional horizon-matched calibration blocks (cal_horizon <= period) so a 12-hour
     rolling decision does not pay for an unnecessary 24-hour simultaneous maximum.
  4. Pure-function stateless causality: alpha_t and rolling scores are recomputed
     deterministically from ``history`` only, so repeated/poisoned queries never leak.

ACI is established prior art (Gibbs & Candes, NeurIPS 2021); it targets long-run
average empirical miscoverage under shift, NOT conditional single-step guarantees.
"""
from __future__ import annotations

import math
import numpy as np

from .forecasting import forecast_values


def _safe_finite_quantile(scores: np.ndarray, alpha: float) -> tuple[float, bool]:
    """Return (quantile, saturated_high) without crashing at extreme adaptive alpha_t."""
    arr = np.asarray(scores, dtype=float)
    if arr.ndim != 1 or not len(arr) or not np.all(np.isfinite(arr)):
        raise ValueError("Invalid calibration scores")
    if alpha >= 1.0:
        return 0.0, False
    if alpha <= 0.0:
        return float(np.max(arr)), True
    rank = math.ceil((len(arr) + 1) * (1.0 - alpha))
    if rank > len(arr):
        return float(np.max(arr)), True
    if rank < 1:
        return 0.0, False
    return float(np.sort(arr)[rank - 1]), False


def _transform_endpoints(values: np.ndarray, lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
    """Stack [background + lo*PUE, background + hi*PUE, WUE] along the last axis."""
    return np.stack(
        (values[:, :, 0] + lo * values[:, :, 1],
         values[:, :, 0] + hi * values[:, :, 1],
         values[:, :, 2]),
        axis=2,
    )


class AdaptiveConstraintCalibrator:
    """Stateless causal adaptive calibrator over combined grid-load endpoints + WUE."""

    def __init__(
        self,
        scale: np.ndarray,
        scores: np.ndarray,
        alpha: float,
        load_min: np.ndarray,
        load_max: np.ndarray,
        train_end: int,
        calibration_end: int,
        period: int = 24,
        cal_horizon: int | None = None,
        forecaster: str = "residual_ar1",
        gamma: float = 0.05,
        window_blocks: int | None = 30,
        per_region_scale: bool = True,
        min_alpha: float = 0.001,
        max_alpha: float = 0.5,
    ):
        if not (0.0 < alpha < 1.0):
            raise ValueError("alpha must lie in (0, 1)")
        if not (0.0 <= gamma <= 1.0):
            raise ValueError("gamma must lie in [0, 1]")
        if not (0.0 <= min_alpha <= max_alpha <= 1.0):
            raise ValueError("Invalid ACI alpha bounds")
        self.scale = np.asarray(scale, dtype=float)
        self.scores = np.asarray(scores, dtype=float)
        self.alpha = float(alpha)
        self.load_min = np.asarray(load_min, dtype=float).copy()
        self.load_max = np.asarray(load_max, dtype=float).copy()
        self.train_end = int(train_end)
        self.calibration_end = int(calibration_end)
        self.period = int(period)
        self.cal_horizon = int(cal_horizon if cal_horizon is not None else period)
        if not (1 <= self.cal_horizon <= self.period):
            raise ValueError("cal_horizon must lie in [1, period]")
        self.forecaster = forecaster
        self.gamma = float(gamma)
        self.window_blocks = None if window_blocks is None else int(window_blocks)
        if self.window_blocks is not None and self.window_blocks < 5:
            raise ValueError("window_blocks must be >= 5 when specified")
        self.per_region_scale = bool(per_region_scale)
        self.min_alpha = float(min_alpha)
        self.max_alpha = float(max_alpha)
        q_init, _ = _safe_finite_quantile(self.scores, self.alpha)
        self.q = max(0.0, q_init)
        self.robust_q = max(0.0, float(np.max(self.scores)))

    @classmethod
    def fit(
        cls,
        values: np.ndarray,
        train_end: int,
        calibration_end: int,
        load_min,
        load_max,
        alpha: float = 0.05,
        period: int = 24,
        cal_horizon: int | None = None,
        forecaster: str = "residual_ar1",
        gamma: float = 0.05,
        window_blocks: int | None = 30,
        per_region_scale: bool = True,
        min_alpha: float = 0.001,
        max_alpha: float = 0.5,
    ) -> "AdaptiveConstraintCalibrator":
        arr = np.asarray(values, dtype=float)
        if arr.ndim != 3 or arr.shape[2] != 3:
            raise ValueError("values must have shape [time, sites, 3]")
        lo = np.asarray(load_min, dtype=float)
        hi = np.asarray(load_max, dtype=float)
        if (
            lo.shape != (arr.shape[1],)
            or hi.shape != lo.shape
            or not np.all(np.isfinite([lo, hi]))
            or np.any(lo < 0)
            or np.any(hi <= lo)
        ):
            raise ValueError("Need a finite, nonnegative, nonempty load interval per region")
        ch = period if cal_horizon is None else cal_horizon
        if train_end < 2 * period or calibration_end > len(arr) or calibration_end - train_end < ch:
            raise ValueError("Invalid chronological split for adaptive calibration")
        if not (1 <= ch <= period):
            raise ValueError("cal_horizon must lie in [1, period]")

        # Estimate scales strictly from training residuals only.
        transformed_train = _transform_endpoints(arr[:train_end], lo, hi)
        train_resid = transformed_train[period:] - transformed_train[:-period]
        if per_region_scale:
            scale = np.maximum(np.std(train_resid, axis=0), 1e-6)
        else:
            global_s = np.maximum(np.std(train_resid, axis=(0, 1)), 1e-6)
            scale = np.broadcast_to(global_s, (arr.shape[1], 3)).copy()
        # Nondecreasing grid margin keeps scheduling load coefficients >= 0.
        scale[:, 1] = np.maximum(scale[:, 1], scale[:, 0])

        # Compute non-overlapping block scores strictly within [train_end, calibration_end).
        step = ch
        scores = []
        for origin in range(train_end, calibration_end - ch + 1, step):
            pred = forecast_values(arr[:origin], ch, method=forecaster, period=period)
            err = _transform_endpoints(arr[origin:origin + ch], lo, hi) - _transform_endpoints(pred, lo, hi)
            scores.append(float(np.max(err / scale)))
        if len(scores) < 2:
            raise ValueError("Insufficient calibration blocks")

        return cls(
            scale=scale,
            scores=np.asarray(scores, dtype=float),
            alpha=alpha,
            load_min=lo,
            load_max=hi,
            train_end=train_end,
            calibration_end=calibration_end,
            period=period,
            cal_horizon=ch,
            forecaster=forecaster,
            gamma=gamma,
            window_blocks=window_blocks,
            per_region_scale=per_region_scale,
            min_alpha=min_alpha,
            max_alpha=max_alpha,
        )

    def _causal_state(self, history: np.ndarray) -> tuple[float, float, bool, int]:
        """Deterministically replay completed blocks in ``history`` to get (q_t, alpha_t, sat, n_blocks).

        Because this only reads ``history`` up to ``len(history)``, it is 100% pure,
        order-independent, and immune to future poisoning.
        """
        if self.gamma == 0.0 and len(history) <= self.calibration_end:
            q_val, sat = _safe_finite_quantile(self.scores, self.alpha)
            return max(0.0, q_val), self.alpha, sat, len(self.scores)

        # Build base score history strictly from [train_end, calibration_end).
        hist_scores = list(self.scores.tolist())
        alpha_t = self.alpha
        ch = self.cal_horizon
        # Only process non-overlapping blocks fully observed strictly inside `history`.
        if len(history) >= self.calibration_end + ch:
            for origin in range(self.calibration_end, len(history) - ch + 1, ch):
                active = hist_scores[-self.window_blocks:] if self.window_blocks else hist_scores
                q_prev, _ = _safe_finite_quantile(np.asarray(active, dtype=float), alpha_t)
                q_prev = max(0.0, q_prev)
                pred = forecast_values(history[:origin], ch, method=self.forecaster, period=self.period)
                err = (
                    _transform_endpoints(history[origin:origin + ch], self.load_min, self.load_max)
                    - _transform_endpoints(pred, self.load_min, self.load_max)
                )
                score = float(np.max(err / self.scale))
                miscovered = 1.0 if score > q_prev + 1e-12 else 0.0
                if self.gamma > 0.0:
                    alpha_t = float(np.clip(alpha_t + self.gamma * (self.alpha - miscovered),
                                            self.min_alpha, self.max_alpha))
                hist_scores.append(score)

        active = hist_scores[-self.window_blocks:] if self.window_blocks else hist_scores
        q_val, sat = _safe_finite_quantile(np.asarray(active, dtype=float), alpha_t)
        return max(0.0, q_val), alpha_t, sat, len(active)

    def predict(self, history: np.ndarray, horizon: int, mode: str = "joint") -> tuple[np.ndarray, np.ndarray]:
        if horizon < 1 or horizon > self.period:
            raise ValueError("Horizon outside calibrated path")
        point = forecast_values(history, horizon, method=self.forecaster, period=self.period)
        if mode == "point":
            return point, point.copy()
        if mode not in ("joint", "robust"):
            raise ValueError("Unknown calibrated mode")
        if mode == "robust":
            q = self.robust_q
        else:
            q, _, _, _ = self._causal_state(history)
        slope = q * (self.scale[:, 1] - self.scale[:, 0]) / (self.load_max - self.load_min)
        bound = point.copy()
        bound[:, :, 0] += q * self.scale[:, 0] - self.load_min * slope
        bound[:, :, 1] += slope
        bound[:, :, 2] += q * self.scale[:, 2]
        return point, bound

    def evaluate(self, values: np.ndarray, start: int, end: int) -> dict:
        """Evaluate non-overlapping block coverage of length ``cal_horizon`` on [start, end)."""
        arr = np.asarray(values, dtype=float)
        ch = self.cal_horizon
        covered, alphas, qs, widths, saturated_flags = [], [], [], [], []
        for origin in range(start, end - ch + 1, ch):
            hist = arr[:origin]
            q_val, alpha_t, sat, _ = self._causal_state(hist)
            point, bound = self.predict(hist, ch, mode="joint")
            actual = arr[origin:origin + ch]
            endpoint_ok = [
                np.all(
                    actual[:, :, 0] + u * actual[:, :, 1]
                    <= bound[:, :, 0] + u * bound[:, :, 1] + 1e-10
                )
                for u in (self.load_min, self.load_max)
            ]
            ok = bool(all(endpoint_ok) and np.all(actual[:, :, 2] <= bound[:, :, 2] + 1e-10))
            covered.append(ok)
            alphas.append(alpha_t)
            qs.append(q_val)
            saturated_flags.append(sat)
            # Midpoint load width gives a comparable sharpness metric across regions.
            mid = 0.5 * (self.load_min + self.load_max)
            mid_width = (bound[:, :, 0] + mid * bound[:, :, 1]) - (point[:, :, 0] + mid * point[:, :, 1])
            widths.append(float(np.mean(mid_width)))
        return {
            "target_coverage": 1.0 - self.alpha,
            "cal_horizon": ch,
            "forecaster": self.forecaster,
            "gamma": self.gamma,
            "window_blocks": self.window_blocks,
            "n_nonoverlapping_blocks": len(covered),
            "covered_blocks": int(sum(covered)),
            "path_coverage": float(np.mean(covered)) if covered else None,
            "mean_alpha_t": float(np.mean(alphas)) if alphas else None,
            "final_alpha_t": float(alphas[-1]) if alphas else None,
            "mean_q": float(np.mean(qs)) if qs else None,
            "mean_mid_grid_margin_kw": float(np.mean(widths)) if widths else None,
            "saturated_blocks": int(sum(saturated_flags)),
            "coverage_event": f"grid endpoints + WUE, all regions, {ch}h horizon",
            "alpha_trajectory": alphas,
            "q_trajectory": qs,
            "q": self.q,
            "calibration_blocks": len(self.scores),
            "load_min_kw": self.load_min.tolist(),
            "load_max_kw": self.load_max.tolist(),
            "guarantee": (
                "Adaptive Conformal Inference (Gibbs & Candes 2021) empirical evaluation; "
                "targets long-run average miscoverage under shift, not conditional step safety"
            ),
        }
