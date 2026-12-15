"""Paired uncertainty summaries and transparent exploratory comparisons."""
import numpy as np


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
