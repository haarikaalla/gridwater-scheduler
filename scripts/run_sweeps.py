"""Small explicit sensitivity runs; not a confirmatory research study."""
import argparse
from pathlib import Path
from gridwater.experiment import run

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args()
    root=Path(a.output)
    base={'seeds':[0,1,2],'days':40,'test_days':2,'train_days':10,
          'jobs_per_day':12,'policies':['deterministic','joint-risk','oracle']}
    for weight in [0,.1,.3,1]:
        run({**base,'water_weight':weight},root/f'water-weight-{weight}')
    for cadence in [1,3,6]:
        run({**base,'policies':['joint-risk'],'replan_every':cadence},root/f'cadence-{cadence}')
