"""Rigorous paired statistical utilities and runtime prediction helpers.

Uses nonparametric paired bootstrap, exact paired sign-flip permutation tests,
and Holm-Bonferroni step-down multiplicity correction.
"""
from __future__ import annotations

import itertools
import math
import numpy as np
from scipy.stats import beta


def wilson_or_clopper_pearson_ci(events) -> tuple[float, float]:
    """Exact Clopper-Pearson 95% binomial CI (assumes independence; flag serial correlation)."""
    arr = [bool(x) for x in events]
    n = len(arr)
    if n == 0:
        return (0.0, 1.0)
    k = sum(arr)
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return (lo, hi)


def exact_sign_flip_p(delta: np.ndarray, max_exact_n: int = 16, seed: int = 0, mc_reps: int = 20000) -> float:
    """Two-sided paired sign-flip permutation p-value (exact for n <= max_exact_n)."""
    d = np.asarray(delta, dtype=float)
    n = len(d)
    if n == 0:
        return 1.0
    observed = abs(float(np.mean(d)))
    if observed <= 1e-15:
        return 1.0
    if n <= max_exact_n:
        extreme = 0
        total = 1 << n
        for signs in itertools.product((-1.0, 1.0), repeat=n):
            if abs(float(np.mean(d * np.asarray(signs)))) >= observed - 1e-15:
                extreme += 1
        return extreme / total
    rng = np.random.default_rng(seed)
    signs = rng.choice((-1.0, 1.0), size=(mc_reps, n))
    means = np.abs(np.mean(d[None, :] * signs, axis=1))
    return float((np.sum(means >= observed - 1e-15) + 1) / (mc_reps + 1))


def holm_bonferroni(p_values) -> list[float]:
    """Holm-Bonferroni step-down adjusted p-values preserving original ordering."""
    p = [float(x) for x in p_values]
    m = len(p)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: p[i])
    adjusted = [0.0] * m
    running_max = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * p[idx])
        running_max = max(running_max, val)
        adjusted[idx] = running_max
    return adjusted


def paired_comparison(a, b, seed: int = 0, bootstrap_reps: int = 5000) -> dict:
    """Paired summary comparing candidate ``a`` minus reference ``b`` across paired units."""
    xa = np.asarray(a, dtype=float)
    xb = np.asarray(b, dtype=float)
    if xa.ndim != 1 or xa.shape != xb.shape or len(xa) < 2:
        raise ValueError("Need at least two paired finite observations")
    delta = xa - xb
    if not np.all(np.isfinite(delta)):
        raise ValueError("Non-finite paired differences")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(delta), size=(bootstrap_reps, len(delta)))
    boot = np.mean(delta[idx], axis=1)
    sd = float(np.std(delta, ddof=1)) if len(delta) > 1 else 0.0
    dz = float(np.mean(delta) / sd) if sd > 1e-15 else None
    return {
        "n_pairs": len(delta),
        "mean_a": float(np.mean(xa)),
        "mean_b": float(np.mean(xb)),
        "mean_difference": float(np.mean(delta)),
        "ci95_low": float(np.quantile(boot, 0.025)),
        "ci95_high": float(np.quantile(boot, 0.975)),
        "paired_dz": dz,
        "exact_signflip_p": exact_sign_flip_p(delta, seed=seed),
    }


def causal_runtime_buffer(completed_residuals, alpha: float = 0.1) -> int:
    """Integer upper-quantile buffer slots from strictly past completed-job overrun residuals.

    Each residual is ``actual_duration - predicted_duration``. Negative residuals
    (early completions) are kept when computing the distribution, and the resulting
    buffer is clamped to >= 0 integer slots.
    """
    if not 0 < alpha < 1:
        raise ValueError('alpha must lie in (0, 1)')
    arr = np.asarray(list(completed_residuals), dtype=float)
    if arr.size == 0:
        return 0
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return 0
    rank = min(len(arr), max(1, math.ceil((len(arr) + 1) * (1.0 - alpha))))
    q = float(np.sort(arr)[rank - 1])
    return max(0, int(math.ceil(q)))


def runtime_buffer_before(completed_jobs, cutoff, alpha=0.1):
    """Use only completed historical measurements with an explicit observation time.

    Input records contain observed_at, predicted_duration and actual_duration.
    Actual test-job durations must never be passed as a historical calibration set.
    """
    usable = [r for r in completed_jobs if float(r['observed_at']) < cutoff]
    for r in usable:
        if not all(math.isfinite(float(r[k])) for k in ('observed_at', 'predicted_duration', 'actual_duration')):
            raise ValueError('Non-finite historical duration')
        if min(float(r['predicted_duration']), float(r['actual_duration'])) <= 0:
            raise ValueError('Non-positive duration')
    return causal_runtime_buffer([r['actual_duration'] - r['predicted_duration'] for r in usable], alpha), {
        'calibration_count': len(usable), 'cutoff': cutoff,
        'latest_observed_at': max((r['observed_at'] for r in usable), default=None)}
