"""Paired uncertainty summaries and transparent exploratory comparisons."""
import numpy as np


def issued_coverage(calibration, values, start, end, horizon):
    """Evaluate the exact issued bounds, including wrappers, on common blocks.

    This descriptive event is not a guarantee about overlapping decisions or daily
    budgets. Endpoint loads cover the declared feasible IT-load domain when present.
    """
    arr = np.asarray(values, dtype=float)
    if not 0 <= start < end <= len(arr) or horizon < 1:
        raise ValueError('Invalid coverage interval')
    flags = []
    for origin in range(start, end - horizon + 1, horizon):
        _, bound = calibration.predict(arr[:origin], horizon, 'joint')
        actual = arr[origin:origin + horizon]
        if hasattr(calibration, 'load_min'):
            ok = all(np.all(actual[:, :, 0] + u * actual[:, :, 1] <=
                            bound[:, :, 0] + u * bound[:, :, 1] + 1e-10)
                     for u in (calibration.load_min, calibration.load_max))
            ok = ok and np.all(actual[:, :, 2] <= bound[:, :, 2] + 1e-10)
        else:
            ok = np.all(actual <= bound + 1e-10)
        flags.append(bool(ok))
    return {'path_coverage': float(np.mean(flags)) if flags else None,
            'covered_blocks': sum(flags), 'n_nonoverlapping_blocks': len(flags),
            'diagnostic_horizon_hours': horizon,
            'coverage_event': 'issued upper bounds; endpoints+WUE when available, otherwise componentwise',
            'block_events': flags}


def paired_bootstrap(a,b,seed=0,repetitions=2000):
    a,b=np.asarray(a,dtype=float),np.asarray(b,dtype=float)
    if a.ndim!=1 or a.shape!=b.shape or len(a)<2 or not np.all(np.isfinite(a-b)):
        raise ValueError('Need at least two finite paired independent units')
    delta=a-b
    rng=np.random.default_rng(seed)
    samples=np.mean(delta[rng.integers(0,len(delta),(repetitions,len(delta)))],axis=1)
    return {'mean_difference':float(delta.mean()),'ci95':np.quantile(samples,[.025,.975]).tolist(),
            'pairs':len(delta),'unit':'paired scenario seed; not independent climate years'}


def block_bootstrap(values,block_length=7,seed=0,repetitions=2000):
    values=np.asarray(values,dtype=float)
    if values.ndim!=1 or block_length<1 or len(values)<2*block_length or not np.all(np.isfinite(values)):
        raise ValueError('Need at least two blocks of finite observations')
    rng=np.random.default_rng(seed)
    starts=rng.integers(0,len(values)-block_length+1,(repetitions,int(np.ceil(len(values)/block_length))))
    samples=values[(starts[:,:,None]+np.arange(block_length)).reshape(repetitions,-1)[:,:len(values)]].mean(axis=1)
    return np.quantile(samples,[.025,.975]).tolist()


def pareto_mask(points):
    points=np.asarray(points,dtype=float)
    return np.array([not any(np.all(other<=p) and np.any(other<p) for other in points) for p in points])
