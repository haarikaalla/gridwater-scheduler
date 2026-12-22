"""Exploratory comparator, component and controlled scaling runs."""
import argparse,csv,gzip,hashlib,importlib.metadata,json,sys,time
from dataclasses import replace
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from gridwater.data import load_scenario,sha256
from gridwater.fixtures import synthetic
from gridwater.forecast import Calibrator
from gridwater.constraint_calibration import ConstraintCalibrator
from gridwater.experiment import policies,write_csv
from gridwater.model import Policy,PowerMode
from gridwater.simulator import simulate
from rebuild_checkpoint import profiles,interval,latex_table


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);a=ap.parse_args();out=Path(a.output)
    if out.exists():raise ValueError('Use a fresh output directory')
    for p in [out,out/'records',out/'tables',out/'figures']:p.mkdir()
    config={'status':'exploratory, not final held-out','alpha':.05,'train_end':480,'calibration_end':1920,
      'comparator_cases':['synthetic-20','public-small'],'ablation_seeds':[20,21,22],
      'scaling_jobs':[100,500,1000],'scaling_regions':[3,6,12],'scaling_seed':40,
      'tuning':'none; existing default weights; same horizon12, known runtimes, capacity and limits',
      'oracle':'perfect environmental forecasts only; no future arrivals; MILP may time out',
      'ablation':'published-profile hypothetical workloads; less-frequent replanning is not complete removal'}
    (out/'config.json').write_text(json.dumps(config,indent=2))
    manifest={'config':config,'source_hashes':{str(p):sha256(p) for p in Path('src/gridwater').glob('*.py')},
       'script_sha256':sha256(__file__),'profile_sha256':sha256('data/raw/zeus-summary_power_v100.csv'),
       'software':{n:importlib.metadata.version(n) for n in ['numpy','scipy','matplotlib']},'failures':[]}
    rows=[];_raw,modes,power=profiles(Path('data/raw'))
    public=load_scenario('data/processed/development');e,s,j,meta=public
    cases=[('synthetic-20',*synthetic(20,days=100,jobs_per_day=12,test_days=4)),
           ('public-small',e,s,j,meta['start'],meta['stop'])]
    def execute(group,case,policy,combined=False):
        name,e,s,j,start,stop=case;run_id=group+'__'+name+'__'+policy.name
        try:
            if combined:
                kw=max(x.kw_per_gpu for x in j)
                cal=ConstraintCalibrator.fit(e.values,480,1920,[x.idle_kw for x in s],
                    [x.idle_kw+x.gpus*kw for x in s],.05)
            else:cal=Calibrator.fit(e.values,480,1920,.05)
            result=simulate(j,s,e,cal,policy,start,stop)
            result.update(run_id=run_id,configuration={'group':group,'case':name,'combined_calibration':combined,**config})
            result['scenario_sha256']=hashlib.sha256(e.values.tobytes()+e.grid_cap_kw.tobytes()+repr(s).encode()+repr(j).encode()).hexdigest()
            with gzip.open(out/'records'/(run_id+'.json.gz'),'wt') as f:json.dump(result,f,allow_nan=False)
            sm=result['summary'];lo,hi=interval([d['violation'] for d in result['daily_joint_events']])
            row={'run_id':run_id,'group':group,'case':name,'regions':len(s),'method':policy.name,
                 'completion_rate':sm['completed']/sm['offered'],'joint_ci_low':lo,'joint_ci_high':hi,
                 'completed_ids_sha256':hashlib.sha256('\n'.join(sorted(p['job_id'] for p in result['placements'])).encode()).hexdigest(),
                 'peak_live_candidates':max((x['diagnostics'].get('peak_live_candidates',0) for x in result['solver_log']),default=0),
                 'mean_solver_gap':float(np.mean([x['gap'] for x in result['solver_log'] if x['gap'] is not None])) if any(x['gap'] is not None for x in result['solver_log']) else None,
                 'optimality_note':'not certified' if policy.strategy!='milp' else 'inspect solver_log for per-plan gaps',
                 **{k:v for k,v in sm.items() if not isinstance(v,dict)}}
            rows.append(row);write_csv(out/'tables/main_results.csv',rows)
            print(run_id,sm['completed'],'/',sm['offered'],round(sm['solver_seconds'],3),'s',flush=True)
        except Exception as ex:
            manifest['failures'].append({'run_id':run_id,'error':str(ex),'type':type(ex).__name__})
            print('FAILED',run_id,str(ex),flush=True)
        (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    baseline=[p for p in policies() if p.name!='adaptive-power']
    baseline += [Policy('waterwise-strict-approx',risk='point',objective='waterwise-strict-approx'),
                 Policy('constraint-coordinator',strategy='streaming-cooperative'),
                 Policy('constraint-independent',strategy='streaming-independent')]
    for case in cases:
        for p in baseline:execute('comparators',case,p,p.name.startswith('constraint-'))
    for seed in config['ablation_seeds']:
        env,sites,jobs,start,stop=synthetic(seed,days=100,jobs_per_day=12,test_days=4)
        env.values[:,:,1]=1.1;env.values[:,:,2]=1.15
        jobs=[replace(x,kw_per_gpu=power) for x in jobs]
        case=('published-profile-'+str(seed),env,sites,jobs,start,stop)
        full=Policy('full',strategy='streaming-cooperative',cache=True,power_modes=modes)
        variants=[full,replace(full,name='no-calibration',risk='point'),
                  replace(full,name='no-coordination',strategy='streaming-independent'),
                  replace(full,name='no-cache',cache=False),
                  replace(full,name='no-power-capping',power_modes=(PowerMode('nominal'),)),
                  replace(full,name='replan-every-four',replan_every=4)]
        for p in variants:execute('ablation',case,p,True)
    for n in config['scaling_jobs']:
        for regions in config['scaling_regions']:
            case=(f'jobs-{n}-regions-{regions}',*synthetic(40,days=100,jobs_per_day=n//4,test_days=4,sites_count=regions))
            for strategy in ['cooperative','streaming-cooperative']:
                execute('scaling',case,Policy(strategy,risk='point',strategy=strategy))
    columns=['group','case','method','offered','completed','total_energy_kwh','total_water_l','joint_day_violation_rate','solver_seconds','mean_solver_gap']
    latex_table(out/'tables/main_results.tex',[{k:r[k] for k in columns} for r in rows])
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    captions=[]
    def save(name,caption):
        plt.figtext(.01,.01,'Simulated exploratory runs; not measured facility savings.',fontsize=8)
        plt.tight_layout(rect=(0,.04,1,1))
        for ext in ['png','svg','pdf']:plt.savefig(out/'figures'/(name+'.'+ext),dpi=180)
        plt.close();captions.append({'figure':name,'caption':caption,'source':'tables/main_results.csv'})
    fig,axes=plt.subplots(1,2,figsize=(13,7))
    for ax,name in zip(axes,['synthetic-20','public-small']):
        rr=[r for r in rows if r['group']=='comparators' and r['case']==name]
        ax.barh([r['method'] for r in rr],[100*r['completion_rate'] for r in rr]);ax.set_xlabel('Completion (%)');ax.set_title(name)
    save('comparators','Default untuned comparators at identical offered work and constraints. WaterWise is explicitly an approximation; oracle knows environments, not future arrivals.')
    fig,axes=plt.subplots(1,3,figsize=(13,4))
    for ax,key,label in zip(axes,['completion_rate','total_energy_kwh','total_water_l'],['Completion fraction','Energy kWh','Water L']):
        rr=[r for r in rows if r['group']=='ablation'];names=list(dict.fromkeys(r['method'] for r in rr))
        for i,name in enumerate(names):
            vals=[r[key] for r in rr if r['method']==name]
            ax.scatter([i]*len(vals),vals,color='#386cb0')
        ax.set_xticks(range(len(names)),names,rotation=65,ha='right');ax.set_ylabel(label)
    save('component_ablation','Three paired synthetic seeds; published V100 profile transferred to hypothetical jobs. Show each seed; energy changes at unequal completion are not savings.')
    fig,axes=plt.subplots(1,3,figsize=(13,4))
    for ax,regions in zip(axes,config['scaling_regions']):
        for strategy in ['cooperative','streaming-cooperative']:
            rr=[r for r in rows if r['group']=='scaling' and r['regions']==regions and r['method']==strategy]
            ax.plot([r['offered'] for r in rr],[r['solver_seconds'] for r in rr],marker='o',label=strategy)
        ax.set_xlabel('Offered tasks');ax.set_ylabel('Scheduler runtime (s)');ax.set_title(str(regions)+' regions')
    axes[0].legend(fontsize=7)
    save('controlled_scaling','Same workloads and point forecasts for dense/streaming coordination; one timing per cell, host-specific. Neither heuristic provides a MILP optimality gap.')
    (out/'figures/captions.json').write_text(json.dumps(captions,indent=2))
    manifest['completed_runs']=len(rows)
    manifest['artifacts']={str(p.relative_to(out)):sha256(p) for p in out.rglob('*') if p.is_file() and p.name!='manifest.json'}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    if manifest['failures']:raise RuntimeError('Recorded failed runs')

if __name__=='__main__':main()
