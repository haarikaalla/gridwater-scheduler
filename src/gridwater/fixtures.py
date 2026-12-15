"""Synthetic fixtures ONLY. These outputs are not real data-center measurements."""
import numpy as np
from .model import Environment, Job, Site


def synthetic(seed=0, days=44, sites_count=3, jobs_per_day=12, test_days=3):
    rng=np.random.default_rng(seed)
    t=np.arange(days*24)
    r=np.arange(sites_count)
    phase=2*np.pi*t[:,None]/24+r[None,:]
    background=7+1.3*np.sin(phase)+rng.normal(0,.35,(len(t),sites_count))
    pue=1.15+.08*(1+np.sin(phase))+rng.normal(0,.015,(len(t),sites_count))
    wue=.2+.3*(1+np.sin(phase+r)) + rng.normal(0,.025,(len(t),sites_count))
    values=np.stack([background,np.maximum(1,pue),np.maximum(0,wue)],axis=2)
    carbon=np.broadcast_to(.2+.1*(1+np.cos(phase)),(len(t),sites_count)).copy()
    prices=np.full((len(t),sites_count),.12)
    indirect=np.full((len(t),sites_count),.2)
    env=Environment(values,np.full((len(t),sites_count),10.5),carbon,prices,indirect,
                    provenance={'kind':'synthetic','seed':seed,'all_values':'generated test scenarios, not measurements'})
    sites=[Site(f'site-{i}',daily_water_l=10,scarcity=1+i*.5) for i in r]
    start=(days-test_days)*24
    jobs=[]
    for i in range(jobs_per_day*test_days):
        release=int(rng.integers(start,days*24-8))
        duration=int(rng.integers(1,4))
        jobs.append(Job(f'job-{i:04}',release,min(days*24,release+int(rng.integers(6,13))),duration,
                        gpus=int(rng.integers(1,3)),model=f'model-{i%3}:v1',home=i%sites_count))
    return env,sites,sorted(jobs,key=lambda j:(j.release,j.id)),start,days*24
