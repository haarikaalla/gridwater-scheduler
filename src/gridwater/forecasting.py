"""Strictly causal environmental forecasters for GridWater.

Every predictor consumes only observations strictly preceding the forecast origin.
No model accesses future timestamps, labels, or test-period statistics.
"""
from __future__ import annotations

import numpy as np

FORECASTERS = ("seasonal_naive", "seasonal_mean", "seasonal_ewma", "residual_ar1")


def _validate_inputs(history: np.ndarray, horizon: int, period: int) -> np.ndarray:
    arr = np.asarray(history, dtype=float)
    if arr.ndim != 3 or arr.shape[2] != 3:
        raise ValueError("history must have shape [time, sites, 3]")
    if period < 1 or horizon < 1 or len(arr) < period:
        raise ValueError("Need at least one complete seasonal cycle and positive horizon")
    if not np.all(np.isfinite(arr)):
        raise ValueError("history contains non-finite observations")
    return arr


def _clamp_physical(point: np.ndarray) -> np.ndarray:
    out = np.asarray(point, dtype=float).copy()
    out[:, :, 0] = np.maximum(out[:, :, 0], 0.0)
    out[:, :, 1] = np.maximum(out[:, :, 1], 1.0)
    out[:, :, 2] = np.maximum(out[:, :, 2], 0.0)
    return out


def seasonal_naive_forecast(history: np.ndarray, horizon: int, period: int = 24) -> np.ndarray:
    arr = _validate_inputs(history, horizon, period)
    return arr[-period:][np.arange(horizon) % period].copy()


def seasonal_mean_forecast(
    history: np.ndarray,
    horizon: int,
    period: int = 24,
    max_cycles: int = 7,
) -> np.ndarray:
    """Mean of the most recent complete seasonal cycles (up to ``max_cycles``)."""
    arr = _validate_inputs(history, horizon, period)
    if max_cycles < 1:
        raise ValueError("max_cycles must be >= 1")
    n_cycles = min(max_cycles, len(arr) // period)
    tail = arr[-n_cycles * period:].reshape(n_cycles, period, arr.shape[1], arr.shape[2])
    profile = np.mean(tail, axis=0)
    return _clamp_physical(profile[np.arange(horizon) % period])


def seasonal_ewma_forecast(
    history: np.ndarray,
    horizon: int,
    period: int = 24,
    max_cycles: int = 10,
    decay: float = 0.65,
) -> np.ndarray:
    """Exponentially weighted seasonal profile giving higher weight to recent cycles."""
    arr = _validate_inputs(history, horizon, period)
    if max_cycles < 1 or not (0.0 < decay <= 1.0):
        raise ValueError("Require max_cycles >= 1 and 0 < decay <= 1")
    n_cycles = min(max_cycles, len(arr) // period)
    tail = arr[-n_cycles * period:].reshape(n_cycles, period, arr.shape[1], arr.shape[2])
    # Oldest cycle gets decay**(n_cycles-1); newest cycle gets weight 1.
    ages = np.arange(n_cycles - 1, -1, -1, dtype=float)
    weights = decay ** ages
    weights /= weights.sum()
    profile = np.tensordot(weights, tail, axes=(0, 0))
    return _clamp_physical(profile[np.arange(horizon) % period])


def residual_ar1_forecast(
    history: np.ndarray,
    horizon: int,
    period: int = 24,
    max_cycles: int = 10,
    decay: float = 0.65,
    max_phi: float = 0.9,
) -> np.ndarray:
    """Seasonal EWMA baseline plus causal damped AR(1) correction on recent residuals.

    Estimates one lag-1 coefficient per (region, variable) strictly from observed
    seasonal residuals in ``history`` (clipped to [0, max_phi] for stability) and
    propagates the latest residual forward as ``phi**k * r_{t-1}``.
    """
    arr = _validate_inputs(history, horizon, period)
    if not (0.0 <= max_phi < 1.0):
        raise ValueError("Require 0 <= max_phi < 1")
    base = seasonal_ewma_forecast(arr, horizon, period=period, max_cycles=max_cycles, decay=decay)
    if len(arr) < 2 * period + 2:
        return base
    # Compute historical seasonal-mean residuals strictly inside `arr`.
    window = min(len(arr), (max_cycles + 2) * period)
    sub = arr[-window:]
    n_res = len(sub) - period
    # Seasonal naive residuals over the causal tail are fast and strictly backward-looking.
    resid = sub[period:] - sub[:n_res]
    if resid.shape[0] < 3:
        return base
    prev_r = resid[:-1]
    curr_r = resid[1:]
    denom = np.sum(prev_r * prev_r, axis=0)
    numer = np.sum(prev_r * curr_r, axis=0)
    phi = np.where(denom > 1e-12, numer / np.maximum(denom, 1e-12), 0.0)
    phi = np.clip(phi, 0.0, max_phi)
    # Latest residual relative to the previous cycle's EWMA-like seasonal profile at t-1.
    latest_r = arr[-1] - seasonal_ewma_forecast(arr[:-1], 1, period=period,
                                                max_cycles=max_cycles, decay=decay)[0]
    steps = np.arange(1, horizon + 1, dtype=float)[:, None, None]
    correction = (phi[None, :, :] ** steps) * latest_r[None, :, :]
    return _clamp_physical(base + correction)


def forecast_values(
    history: np.ndarray,
    horizon: int,
    method: str = "seasonal_naive",
    period: int = 24,
    **kwargs,
) -> np.ndarray:
    """Dispatch causal environmental forecast by method name."""
    if method == "seasonal_naive":
        return seasonal_naive_forecast(history, horizon, period=period)
    if method == "seasonal_mean":
        return seasonal_mean_forecast(history, horizon, period=period, **kwargs)
    if method == "seasonal_ewma":
        return seasonal_ewma_forecast(history, horizon, period=period, **kwargs)
    if method == "residual_ar1":
        return residual_ar1_forecast(history, horizon, period=period, **kwargs)
    raise ValueError(f"Unknown causal forecaster: {method}")


def evaluate_forecasters(
    values: np.ndarray,
    start: int,
    end: int,
    horizon: int = 12,
    period: int = 24,
    methods: tuple[str, ...] = FORECASTERS,
) -> list[dict]:
    """Walk-forward causal accuracy summary across origins in [start, end - horizon]."""
    arr = np.asarray(values, dtype=float)
    if start < period or end > len(arr) or end - start < horizon:
        raise ValueError("Invalid walk-forward evaluation window")
    names = ("background_kw", "pue", "wue_l_per_it_kwh")
    results = []
    for method in methods:
        errs = []
        for origin in range(start, end - horizon + 1, max(1, horizon // 2)):
            pred = forecast_values(arr[:origin], horizon, method=method, period=period)
            truth = arr[origin:origin + horizon]
            errs.append(pred - truth)
        e = np.concatenate(errs, axis=0)  # [samples, sites, 3]
        row = {
            "forecaster": method,
            "origins": len(errs),
            "horizon": horizon,
            "overall_mae": float(np.mean(np.abs(e))),
            "overall_rmse": float(np.sqrt(np.mean(e * e))),
        }
        for k, var in enumerate(names):
            ek = e[:, :, k]
            row[f"{var}_mae"] = float(np.mean(np.abs(ek)))
            row[f"{var}_rmse"] = float(np.sqrt(np.mean(ek * ek)))
            row[f"{var}_bias"] = float(np.mean(ek))
        results.append(row)
    return results
