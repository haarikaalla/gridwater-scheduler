"""Experiment runner: actual executions, immutable outputs and provenance."""
from dataclasses import asdict
from pathlib import Path
import csv
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import time
import numpy as np
from .fixtures import synthetic
from .forecast import Calibrator
from .model import Policy, PowerMode
from .simulator import simulate
from .data import load_scenario,sha256
from .evaluation import paired_bootstrap


def policies():
    return [
        Policy('fcfs',risk='point',strategy='fcfs'),
        Policy('edf',risk='point',strategy='edf'),
        Policy('round-robin',risk='point',strategy='round-robin'),
        Policy('energy-only',risk='point',water_weight=0),
        Policy('water-only',risk='point',energy_weight=0,water_weight=1),
        Policy('carbon-only',risk='point',energy_weight=0,water_weight=0,carbon_weight=1),
        Policy('cost-only',risk='point',energy_weight=0,water_weight=0,cost_weight=1),
        Policy('grid-only',risk='point',energy_weight=0,water_weight=0,grid_weight=1),
        Policy('cache-only',risk='point',energy_weight=0,water_weight=0,delay_weight=1,cache=True),
        Policy('deterministic',risk='point'),
        Policy('robust',risk='robust'),
        Policy('joint-risk'),
        Policy('joint-cache',cache=True),
        Policy('cooperative',strategy='cooperative',cache=True),
        Policy('independent',strategy='independent',cache=True),
        Policy('adaptive-power',cache=True,power_modes=(PowerMode('nominal'),PowerMode('eco-assumed',.7,1.4))),
        Policy('oracle',risk='oracle'),
    ]


def write_csv(path,rows):
    if not rows:
        return
    with Path(path).open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)


def run(config,output,scenario=None):
    output=Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Output directory must be new/empty; never overwrite experiments')
    output.mkdir(parents=True,exist_ok=True)
    started=time.perf_counter()
    (output/'config.json').write_text(json.dumps(config,indent=2))
    names=config.get('policies',['deterministic','joint-risk','joint-cache','cooperative','adaptive-power','oracle'])
    known={p.name:p for p in policies()}
    if set(names)-known.keys():
        raise ValueError('Unknown policies: '+str(set(names)-known.keys()))
    summaries=[];coverage=[];failures=[]
    seeds=config.get('seeds',[0])
    if not seeds or len(set(seeds)) != len(seeds) or len(set(names)) != len(names):
        raise ValueError('Seeds and policy names must be nonempty and distinct')
    if scenario and len(seeds) != 1:
        raise ValueError('A fixed public scenario is one replay, not independent seed replications')
    for seed in seeds:
        if scenario:
            env,sites,jobs,meta=load_scenario(scenario)
            start,stop=meta['start'],meta['stop']
            train_end,cal_end=meta['train_end'],meta['calibration_end']
        else:
            env,sites,jobs,start,stop=synthetic(seed=seed,days=config.get('days',44),
                jobs_per_day=config.get('jobs_per_day',12),test_days=config.get('test_days',3))
            train_end=config.get('train_days',14)*24
            cal_end=start-24 # complete purge day before evaluation
        calibration=Calibrator.fit(env.values,train_end,cal_end,alpha=config.get('alpha',.1))
        coverage.append({'seed':seed,**calibration.evaluate(env.values,start,stop)})
        for name in names:
            policy=known[name]
            policy.horizon=config.get('horizon',12)
            policy.time_limit=config.get('time_limit',5)
            if config.get('water_weight') is not None and name in ('deterministic','joint-risk','oracle'):
                policy.water_weight=config['water_weight']
            policy.water_target_l=config.get('water_target_l')
            policy.max_site_it_kwh=config.get('max_site_it_kwh')
            policy.replan_every=config.get('replan_every',1)
            policy.__post_init__()
            dest=output/f'seed-{seed}'/name;dest.mkdir(parents=True)
            try:
                result=simulate(jobs,sites,env,calibration,policy,start,stop)
                (dest/'result.json').write_text(json.dumps(result,indent=2,allow_nan=False))
                write_csv(dest/'hourly.csv',result['hourly'])
                summary={'seed':seed,**result['summary']}
                summaries.append(summary)
            except Exception as exc:
                failures.append({'seed':seed,'policy':name,'error':str(exc),'type':type(exc).__name__})
                (dest/'failure.json').write_text(json.dumps(failures[-1],indent=2))
    write_csv(output/'summary.csv',summaries)
    (output/'coverage.json').write_text(json.dumps(coverage,indent=2))
    (output/'failures.json').write_text(json.dumps(failures,indent=2))
    comparisons=[]
    if not scenario and len(seeds)>=2 and 'deterministic' in names:
        for name in names:
            if name=='deterministic':continue
            for metric in ['total_energy_kwh','total_water_l','deadline_miss_rate','joint_day_violation_rate']:
                lookup={(s['seed'],s['policy']):s for s in summaries}
                pairs=[seed for seed in seeds if (seed,name) in lookup and (seed,'deterministic') in lookup]
                if len(pairs)>=2:
                    comparisons.append({'policy':name,'reference':'deterministic','metric':metric,
                        **paired_bootstrap([lookup[s,name][metric] for s in pairs],
                                           [lookup[s,'deterministic'][metric] for s in pairs])})
    (output/'paired_effects.json').write_text(json.dumps(comparisons,indent=2))
    try:
        git_revision=subprocess.check_output(['git','rev-parse','HEAD'],stderr=subprocess.DEVNULL,text=True).strip()
    except (subprocess.SubprocessError,FileNotFoundError):git_revision=None
    source_root=Path(__file__).parent
    sources={p.name:sha256(p) for p in sorted(source_root.glob('*.py'))}
    manifest={'kind':env.provenance,'config_sha256':sha256(output/'config.json'),
              'source_hashes':sources,'git_revision':git_revision,'python':platform.python_version(),
              'platform':platform.platform(),'processor':platform.processor(),
              'packages':{n:importlib.metadata.version(n) for n in ['numpy','scipy','matplotlib']},
              'elapsed_seconds':time.perf_counter()-started,'scenario':str(scenario) if scenario else None,
              'scenario_sha256':sha256(Path(scenario)/'scenario.json') if scenario else None,
              'failures':len(failures),'results_are':'simulation, not operational deployment',
              'statistical_status':'exploratory; no confirmed hypotheses or novelty claims'}
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2))
    if summaries:
        plot(output,summaries)
    if failures:
        raise RuntimeError(f'{len(failures)} runs failed; see failures.json')
    return summaries


def plot(output,summaries):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    names=list(dict.fromkeys(s['policy'] for s in summaries))
    fig,axes=plt.subplots(2,2,figsize=(max(9,len(names)*.75),8),layout='constrained')
    for ax,metric,label in zip(axes.flat,['total_energy_kwh','total_water_l','deadline_miss_rate','joint_day_violation_rate'],
                               ['Energy (kWh)','Water (litres)','Deadline miss fraction','Joint daily violation fraction']):
        data=[[s[metric] for s in summaries if s['policy']==n] for n in names]
        ax.bar(names,[np.mean(d) for d in data],color='#527c98')
        ax.set_ylabel(label);ax.tick_params(axis='x',rotation=65)
        ax.grid(axis='y',alpha=.2)
    fig.suptitle('Exploratory simulation — means across recorded runs; see paired_effects.json')
    fig.savefig(Path(output)/'comparison.svg');fig.savefig(Path(output)/'comparison.pdf');plt.close(fig)
