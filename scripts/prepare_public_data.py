"""Construct a clearly labelled counterfactual trace replay, never field results.

EIA demand is normalized using training-only means. NOAA dry-bulb temperature
feeds illustrative cooling functions, not measured PUE/WUE. Alibaba task start
and duration form an idealized known-service-time task replay, NOT job arrivals.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import csv
import hashlib
import io
import json
import math
import tarfile
import numpy as np
from gridwater.data import parse_eia,parse_noaa,save_scenario,sha256
from gridwater.model import Environment,Site,Job

ROOT=Path(__file__).resolve().parents[1]


def prepare(raw,output, date='2024-01-02T00:00:00', days=60, train_days=20,
            calibration_days=55, evaluation_days=4, task_count=48):
    raw,output=Path(raw),Path(output)
    if output.exists() and any(output.iterdir()):
        raise ValueError('Use a new output directory to preserve provenance')
    sources=json.loads((raw/'sources.json').read_text())
    if sources['errors']:
        raise ValueError('Unresolved source download failures')
    for record in sources['sources']:
        if sha256(raw/record['file']) != record['sha256']:
            raise ValueError('Downloaded source checksum changed')
    hours=days*24;train_end=train_days*24;cal_end=calibration_days*24
    start=(days-evaluation_days)*24;stop=hours
    if not (2 <= train_days < calibration_days < days-evaluation_days) or task_count < 1:
        raise ValueError('Need chronological train/calibration/purge/evaluation split')
    demand=parse_eia(raw/'eia_2024_h1.csv',['CISO','ERCO','ISNE'],date,hours)
    temperature=[];missing={}
    for name in ['ciso','erco','isne']:
        arr=parse_noaa(raw/f'weather_{name}.csv',date,hours)
        missing[name]=int(np.sum(~np.isfinite(arr)))
        if missing[name]/hours > .05:
            raise ValueError(f'Excess weather missingness for {name}: {missing[name]}')
        # Causal limited forward fill: previous observed hour only, maximum 3 slots.
        gap=0
        for i in range(hours):
            if not np.isfinite(arr[i]):
                gap+=1
                if i==0 or gap>3:raise ValueError('Unfillable weather gap')
                arr[i]=arr[i-1]
            else:gap=0
        temperature.append(arr)
    temp=np.array(temperature).T
    scale=demand[:train_end].mean(axis=0)/7
    background=demand/scale
    # Assumed dry-bulb sensitivity; NOT physically validated cooling coefficients.
    pue=1.15+np.maximum(temp-10,0)*.01
    wue=.2+np.maximum(temp-5,0)*.025
    shape=background.shape
    cap=np.broadcast_to(np.quantile(background[:train_end],.95,axis=0)+1.5,shape).copy()
    values=np.stack([background,pue,wue],axis=2)
    fields=['job_name','task_name','inst_num','status','start_time','end_time','plan_cpu','plan_mem','plan_gpu','gpu_type']
    records=[];seen=0;invalid=0
    with tarfile.open(raw/'pai_task_table.tar.gz','r:gz') as archive:
        member=next(m for m in archive if m.name.endswith('.csv'))
        with io.TextIOWrapper(archive.extractfile(member)) as f:
            for row in csv.DictReader(f,fieldnames=fields):
                seen+=1
                try:
                    st=float(row['start_time']);et=float(row['end_time']);gpu=float(row['plan_gpu']);mem=float(row['plan_mem'])
                    if (row['status']!='Terminated' or float(row['inst_num'])!=1 or not 0<gpu<=200
                        or not 0<=mem<=64 or not 60<=et-st<=4*3600 or not st>=0):continue
                    records.append((st,et,gpu,mem,row['job_name']+'/'+row['task_name']))
                except (ValueError,TypeError):invalid+=1
    if not records:raise ValueError('No eligible Alibaba GPU tasks')
    earliest=min(x[0] for x in records)
    # Four days of original time offsets; deterministic subsample without time compression.
    window=[x for x in records if x[0]<earliest+(stop-start-8)*3600]
    window.sort(key=lambda x:hashlib.sha256(x[4].encode()).hexdigest())
    selected=sorted(window[:task_count])
    jobs=[]
    for i,(st,et,gpu,mem,key) in enumerate(selected):
        release=start+int((st-earliest)//3600)
        duration=math.ceil((et-st)/3600)
        jobs.append(Job(f'trace-task-{i}',release,min(stop,release+max(8,duration+2)),duration,
                        gpus=math.ceil(gpu/100),memory_gb=mem,model=f'unique-task-{i}:unknown',
                        model_gb=0,home=i%3))
    provenance={'kind':'counterfactual-public-trace-simulation','sources':sources['sources'],
        'environment_period_start_utc':date,'hours':hours,'weather_missing_before_causal_fill':missing,
        'observed':['EIA regional hourly demand','NOAA station dry-bulb temperature','Alibaba task execution starts/durations/resource requests'],
        'derived':['EIA demand scaled to training mean 7 kW','hourly mean temperature','integer GPU and duration rounding'],
        'assumed':['hypothetical sites','PUE/WUE dry-bulb formulas','daily water budgets','grid caps','carbon .3 kg/kWh','price .12/kWh','indirect water .2 L/kWh','GPU power .3 kW','deadlines'],
        'runtime_information':'Idealized known-service-time replay for every scheduler; NOT a causal runtime prediction study',
        'trace_scope':'Individual successful single-instance GPU tasks, not full jobs; dependencies not reconstructed; no inferred cache reuse',
        'trace_rows_read':seen,'trace_parse_errors':invalid,'eligible_tasks':len(records),'window_tasks':len(window),
        'selected_tasks':len(jobs),'demand_scale_kW_per_proxy_kW':scale.tolist(),
        'geography':'Weather station proxies for hypothetical CISO/ERCO/ISNE facilities; no watershed/Aqueduct join yet'}
    env=Environment(values,cap,np.full(shape,.3),np.full(shape,.12),np.full(shape,.2),provenance=provenance)
    sites=[Site(n,daily_water_l=10,scarcity=1) for n in ['CISO-proxy','ERCO-proxy','ISNE-proxy']]
    save_scenario(output,env,sites,jobs,start,stop,train_end,cal_end)
    print(f'Prepared {len(jobs)} tasks and {hours} hours; see scenario.json for explicit assumptions')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--raw',default=str(ROOT/'data/raw'));p.add_argument('--output',default=str(ROOT/'data/processed/public'))
    p.add_argument('--date',default='2024-01-02T00:00:00')
    p.add_argument('--days',type=int,default=60)
    p.add_argument('--train-days',type=int,default=20)
    p.add_argument('--calibration-days',type=int,default=55)
    p.add_argument('--evaluation-days',type=int,default=4)
    p.add_argument('--task-count',type=int,default=48)
    a=p.parse_args();prepare(a.raw,a.output,a.date,a.days,a.train_days,a.calibration_days,a.evaluation_days,a.task_count)

