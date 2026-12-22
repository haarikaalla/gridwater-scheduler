"""Rebuild exploratory combined-load experiments; never invokes final held-out tests."""
import argparse,copy,csv,gzip,hashlib,io,json,platform,sys,tarfile,time
from dataclasses import replace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from gridwater.data import load_scenario,sha256
from gridwater.model import Job,Policy
from gridwater.fixtures import synthetic
from gridwater.forecast import Calibrator
from gridwater.constraint_calibration import ConstraintCalibrator
from gridwater.simulator import simulate
from gridwater.experiment import write_csv
from rebuild_checkpoint import interval,latex_table


class BiasedForecast:
    def __init__(self,base,bias):self.base=base;self.bias=bias
    def __getattr__(self,key):return getattr(self.base,key)
    def predict(self,*args,**kwargs):
        p,u=self.base.predict(*args,**kwargs)
        p[:,:,0]+=self.bias;u[:,:,0]+=self.bias
        return p,u


def eligible_tasks(raw):
    cache=raw/'eligible_tasks_development.json'
    digest=sha256(raw/'pai_task_table.tar.gz')
    if cache.exists():
        data=json.loads(cache.read_text())
        if data['source_sha256']==digest:return data
    rows=[];total=invalid=excluded=0
    with tarfile.open(raw/'pai_task_table.tar.gz','r:gz') as archive:
        member=next(m for m in archive if m.name.endswith('.csv'))
        with io.TextIOWrapper(archive.extractfile(member)) as f:
            for row in csv.reader(f):
                total+=1
                try:
                    st,et,gpu,mem=float(row[4]),float(row[5]),float(row[8]),float(row[7])
                    if (row[3]!='Terminated' or float(row[2])!=1 or not 0<gpu<=200 or
                        not 0<=mem<=64 or not 60<=et-st<=14400 or not st>=0):
                        excluded+=1;continue
                    rows.append([st,et,gpu,mem,row[0]+'/'+row[1]])
                except (ValueError,TypeError,IndexError):invalid+=1
    data={'source_sha256':digest,'rows':rows,'total_rows':total,
          'excluded_by_filter':excluded,'unparseable_required_numeric_fields':invalid,
          'minimum':min(r[0] for r in rows),'licence':'CC BY 4.0',
          'licence_url':'https://github.com/alibaba/clusterdata/blob/master/cluster-trace-gpu-v2020/LICENSE'}
    cache.write_text(json.dumps(data));return data


def coverage(cal,env,start,stop):
    records=[]
    for t in range(start,stop-24+1,24):
        _,u=cal.predict(env.values[:t],24);v=env.values[t:t+24]
        if hasattr(cal,'load_min'):
            ok=all(np.all(v[:,:,0]+x*v[:,:,1]<=u[:,:,0]+x*u[:,:,1]+1e-10)
                   for x in (cal.load_min,cal.load_max)) and np.all(v[:,:,2]<=u[:,:,2]+1e-10)
        else:ok=np.all(v<=u+1e-10)
        records.append(bool(ok))
    return {'blocks':len(records),'covered_blocks':sum(records),
            'coverage':np.mean(records).item() if records else None,
            'event':'grid endpoints + WUE' if hasattr(cal,'load_min') else 'background + PUE + WUE'}


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',required=True)
    ap.add_argument('--config',default='configs/constraint_development.json')
    ap.add_argument('--scenario',default='data/processed/development');ap.add_argument('--raw',default='data/raw')
    args=ap.parse_args();out=Path(args.output)
    if out.exists():raise ValueError('Use a fresh directory; completed runs are immutable')
    for d in [out,out/'records',out/'tables',out/'figures']:d.mkdir(exist_ok=False)
    cfg=json.loads(Path(args.config).read_text());(out/'config.json').write_text(json.dumps(cfg,indent=2))
    manifest={'status':cfg['status'],'python':platform.python_version(),
      'source_hashes':{str(p):sha256(p) for folder in ['src/gridwater','scripts','configs'] for p in Path(folder).glob('*.py' if folder!='configs' else '*.json')},
      'protocol_sha256':sha256('docs/research/constraint-development-protocol.md'),
      'scenario_hashes':{p.name:sha256(p) for p in Path(args.scenario).iterdir() if p.is_file()},
      'software':{},'failures':[]}
    import importlib.metadata
    manifest['software']={n:importlib.metadata.version(n) for n in ['numpy','scipy','matplotlib']}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    rows=[];covers=[];datasets=[]
    def execute(name,env,sites,jobs,start,stop,stress='base',methods=None):
        fingerprint=hashlib.sha256(env.values.tobytes()+env.grid_cap_kw.tobytes()+repr(sites).encode()+repr(jobs).encode()).hexdigest()
        for method in (methods or cfg['methods']):
            run_id=name+'__'+stress+'__'+method;tic=time.perf_counter()
            try:
                if method=='constraint-joint':
                    kw=max(j.kw_per_gpu for j in jobs)
                    cal=ConstraintCalibrator.fit(env.values,cfg['train_end'],cfg['calibration_end'],
                        [s.idle_kw for s in sites],[s.idle_kw+s.gpus*kw for s in sites],cfg['alpha'])
                else:cal=Calibrator.fit(env.values,cfg['train_end'],cfg['calibration_end'],cfg['alpha'])
                if stress=='forecast-bias':cal=BiasedForecast(cal,-.5)
                policy=Policy(method,risk='point' if method=='deterministic' else 'joint',
                              strategy='streaming-cooperative',horizon=cfg['horizon'])
                result=simulate(jobs,sites,env,cal,policy,start,stop)
                result.update(run_id=run_id,scenario_sha256=fingerprint,
                    configuration={'case':name,'stress':stress,'method':method,'start':start,'stop':stop,
                        'alpha':cfg['alpha'],'status':cfg['status']})
                with gzip.open(out/'records'/(run_id+'.json.gz'),'wt') as f:json.dump(result,f,allow_nan=False)
                sm=result['summary'];lo,hi=interval([d['violation'] for d in result['daily_joint_events']])
                row={'run_id':run_id,'case':name,'stress':stress,'method':method,
                     'scenario_sha256':fingerprint,'completion_rate':sm['completed']/sm['offered'],
                     'joint_ci_low':lo,'joint_ci_high':hi,'observed_days':len(result['daily_joint_events']),
                     'completed_ids_sha256':hashlib.sha256('\n'.join(sorted(p['job_id'] for p in result['placements'])).encode()).hexdigest(),
                     'peak_live_candidates':max((x['diagnostics'].get('peak_live_candidates',0) for x in result['solver_log']),default=0),
                     **{k:v for k,v in sm.items() if not isinstance(v,dict)}}
                rows.append(row);covers.append({'run_id':run_id,**coverage(cal,env,start,stop)})
                write_csv(out/'tables/main_results.csv',rows)
                print(run_id,sm['completed'],'/',sm['offered'],'violations',sm['joint_day_violation_rate'],f'{time.perf_counter()-tic:.2f}s',flush=True)
            except Exception as exc:
                manifest['failures'].append({'run_id':run_id,'type':type(exc).__name__,'error':str(exc)})
                print('FAILED',run_id,str(exc),flush=True)
            (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    for seed in cfg['small_seeds']:
        execute('small-synthetic-'+str(seed),*synthetic(seed,days=100,jobs_per_day=12,test_days=4))
    env,sites,jobs,meta=load_scenario(args.scenario)
    execute('public-small',env,sites,jobs,meta['start'],meta['stop'])
    for seed in cfg['large_seeds']:
        execute('large-synthetic-'+str(seed),*synthetic(seed,days=100,jobs_per_day=cfg['large_jobs']//4,test_days=4))
    for stress in cfg['stress_scenarios']:
        e,s,j,start,stop=synthetic(cfg['stress_seed'],days=100,jobs_per_day=cfg['large_jobs']//4,test_days=4)
        if stress=='heatwave':e.values[start:,:,1]+=.15;e.values[start:,:,2]+=.2
        elif stress=='demand-spike':e.values[start:,:,0]+=1
        elif stress=='tight-water':s=[replace(x,daily_water_l=x.daily_water_l*.5) for x in s]
        elif stress=='regional-outage':e.grid_cap_kw[start:start+12,0]=0
        execute('large-synthetic-'+str(cfg['stress_seed']),e,s,j,start,stop,stress)
    data=eligible_tasks(Path(args.raw));manifest['trace']={k:v for k,v in data.items() if k!='rows'}
    for index,(envday,traceday) in enumerate(zip(cfg['public_environment_start_days'],cfg['public_trace_start_days'])):
        begin=data['minimum']+traceday*86400;start=envday*24
        stop=start+cfg['public_arrival_hours']+cfg['public_drain_hours']
        selected=sorted(r for r in data['rows'] if begin<=r[0]<begin+cfg['public_arrival_hours']*3600)
        jobs=[]
        for i,(st,et,gpu,mem,key) in enumerate(selected):
            release=start+int((st-begin)//3600);duration=int(np.ceil((et-st)/3600))
            jobs.append(Job(f'window-{index}-task-{i}',release,release+max(8,duration+2),duration,
                gpus=int(np.ceil(gpu/100)),memory_gb=mem,model=f'unknown-{i}',model_gb=0,home=i%3))
        name='public-window-'+str(index)
        datasets.append({'case':name,'offered_tasks':len(jobs),'environment_start_hour':start,'environment_stop_hour':stop,
                         'trace_start_seconds':begin,'arrival_hours':cfg['public_arrival_hours'],'regions':len(sites),
                         'selection':'all eligible tasks, no subsampling','licence':'CC BY 4.0',
                         'source_sha256':data['source_sha256']})
        execute(name,env,sites,jobs,start,stop)
    write_csv(out/'tables/coverage.csv',covers);write_csv(out/'tables/datasets.csv',datasets)
    latex_table(out/'tables/datasets.tex',datasets)
    columns=['run_id','offered','completed','completion_rate','total_energy_kwh','direct_water_l','indirect_water_l','joint_day_violation_rate','joint_ci_low','joint_ci_high','solver_seconds']
    latex_table(out/'tables/main_results.tex',[{k:r[k] for k in columns} for r in rows])
    matched=[]
    for a in rows:
        if a['method']!='deterministic':continue
        for b in rows:
            if b['case']!=a['case'] or b['stress']!=a['stress'] or b['method']=='deterministic':continue
            ok=a['completed_ids_sha256']==b['completed_ids_sha256'] and a['completed']>0
            matched.append({'reference':a['run_id'],'candidate':b['run_id'],'same_completed_job_set':ok,
                'reference_completion_rate':a['completion_rate'],'candidate_completion_rate':b['completion_rate'],
                'energy_saving_kwh':a['total_energy_kwh']-b['total_energy_kwh'] if ok else None,
                'water_saving_l':a['total_water_l']-b['total_water_l'] if ok else None})
    write_csv(out/'tables/matched_service.csv',matched)
    # Plotting only consumes the generated tables.
    from plot_constraint_study import render
    render(out)
    manifest['artifacts']={str(p.relative_to(out)):sha256(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='manifest.json'}
    manifest['completed_runs']=len(rows);manifest['all_results_simulated']=True
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    if manifest['failures']:raise RuntimeError('Study completed with recorded failures; inspect manifest')

if __name__=='__main__':main()
