"""Run the Steps 1–3 exploratory checkpoint and rebuild figures from real runs.

Usage: python scripts/rebuild_checkpoint.py --output results/checkpoint
Requires prepared data/processed/development and downloaded Aqueduct/Zeus inputs.
No held-out experiment or final research gate is silently executed.
"""
import argparse
import copy
import csv
from dataclasses import replace
import gzip
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import sys
import time
import tarfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from scipy.stats import beta
from gridwater.data import load_scenario, sha256
from gridwater.fixtures import synthetic
from gridwater.model import Policy, PowerMode
from gridwater.research import ResearchCalibrator, diagnose, scarcity_budget
from gridwater.simulator import simulate
from gridwater.experiment import write_csv
from join_scarcity import join


def interval(events):
    """Exact binomial descriptive interval; temporal independence NOT guaranteed."""
    n=len(events);k=sum(events)
    return (0. if k==0 else float(beta.ppf(.025,k,n-k+1)),
            1. if k==n else float(beta.ppf(.975,k+1,n-k)))


def latex_table(path, rows):
    if not rows:return
    keys=list(rows[0])
    def escape(v):
        return str(v).replace('\\',r'\textbackslash{}').replace('_',r'\_').replace('%',r'\%').replace('&',r'\&').replace('#',r'\#')
    lines=['\\begin{tabular}{'+'l'*len(keys)+'}', ' & '.join(map(escape,keys))+r' \\',r'\hline']
    lines += [' & '.join(escape(r[k]) for k in keys)+r' \\' for r in rows]
    lines += [r'\end{tabular}']
    Path(path).write_text('\n'.join(lines)+'\n')


def profiles(raw):
    with (raw/'zeus-summary_power_v100.csv').open() as f:
        rows=[r for r in csv.DictReader(f) if r['dataset']=='cifar100' and r['network']=='shufflenetv2'
              and r['batch_size']=='1024' and r['optimizer']=='adam']
    if len(rows)!=7:raise ValueError('Expected seven exact published V100 profile rows')
    baseline=next(r for r in rows if r['power_limit']=='250')
    for r in rows:
        for key in ('power_limit','time_per_epoch','average_power'):r[key]=float(r[key])
    base_power=float(baseline['average_power']);base_time=float(baseline['time_per_epoch'])
    modes=[]
    for r in rows:
        r['power_ratio']=r['average_power']/base_power
        r['slowdown']=r['time_per_epoch']/base_time
        r['energy_per_epoch_j']=r['average_power']*r['time_per_epoch']
        r['source_status']='published measurement; transferred workload is assumed'
        r['source_sha256']=sha256(raw/'zeus-summary_power_v100.csv')
        modes.append(PowerMode('zeus-v100-'+str(int(r['power_limit'])),r['power_ratio'],r['slowdown']))
    return rows, tuple(modes),base_power/1000


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',default='results/checkpoint')
    ap.add_argument('--raw',default='data/raw');ap.add_argument('--scenario',default='data/processed/development')
    args=ap.parse_args();out=Path(args.output);raw=Path(args.raw)
    if out.exists():raise ValueError('Use a fresh output directory; previous runs are immutable')
    out.mkdir(parents=True);(out/'tables').mkdir();(out/'figures').mkdir();(out/'records').mkdir()
    config=json.loads(Path('configs/research_checkpoint.json').read_text())
    (out/'config.json').write_text(json.dumps(config,indent=2))
    watershed=join(raw,out/'tables/watershed_join.csv')
    profile_rows,modes,published_kw=profiles(raw)
    write_csv(out/'tables/published_power_profiles.csv',profile_rows)
    sources={str(p):sha256(p) for folder in ['src/gridwater','scripts','configs'] for p in sorted(Path(folder).glob('*')) if p.is_file()}
    sources['docs/development-protocol.md']=sha256('docs/development-protocol.md')
    manifest={'status':'exploratory development, not final held-out evidence','source_hashes':sources,
        'scenario_sha256':sha256(Path(args.scenario)/'scenario.json'),
        'input_hashes':{p.name:sha256(p) for p in [raw/'aqueduct4.zip',raw/'zeus-summary_power_v100.csv',raw/'sources.json']},
        'python':platform.python_version(),'packages':{n:importlib.metadata.version(n) for n in ['numpy','scipy','matplotlib','geopandas','pyogrio','shapely']},
        'upstream_commit':'e2626b0df204a5ad846dd5b6a237de9c80c8a85b',
        'confidence_interval_caveat':'Binomial intervals assume independent days; serial dependence can invalidate them.',
        'preparation_failures':[{'date':'2024-03-01','days':100,'reason':'CISO four-hour missing weather run at offset 1462; existing maximum three-hour causal fill preserved'}]}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    cases=[]
    for seed in config['seeds']:
        env,sites,jobs,start,stop=synthetic(seed,days=100,jobs_per_day=12,test_days=4)
        cases.append((f'synthetic-{seed}',env,sites,jobs,start,stop,480,1920))
    env,sites,jobs,meta=load_scenario(args.scenario)
    cases.append(('public-development',env,sites,jobs,meta['start'],meta['stop'],meta['train_end'],meta['calibration_end']))
    summaries=[];diagnostics=[];failures=[];coverage=[];results={}

    def execute(case, variant, change='base', level='base', env=None, sites=None, jobs=None, power_modes=None):
        name,e,s,j,start,stop,train,calend=case
        e=env if env is not None else e;s=sites if sites is not None else s;j=jobs if jobs is not None else j
        run_id=f'{name}__{variant}__{change}__{level}'
        tic=time.perf_counter()
        try:
            cal=ResearchCalibrator.fit_variant(e.values,train,calend,config['alpha'],
                    'joint' if variant=='deterministic' else variant)
            policy=Policy(variant,risk='point' if variant=='deterministic' else 'joint',
                          horizon=config['horizon'],time_limit=config['time_limit'])
            if power_modes is not None:policy.power_modes=power_modes
            result=simulate(j,s,e,cal,policy,start,stop)
            result['run_id']=run_id
            result['configuration']={'case':name,'variant':variant,'change':change,'level':level,'alpha':config['alpha'],
                  'start':start,'stop':stop,'train_end':train,'calibration_end':calend,'status':'exploratory development'}
            # Parameter modifications are recoverable from these exact arrays and records.
            result['scenario_fingerprint']=hashlib.sha256(e.values.tobytes()+e.indirect_l_per_kwh.tobytes()+
                repr(s).encode()+repr(j).encode()).hexdigest()
            events=[x['violation'] for x in result['daily_joint_events']]
            lo,hi=interval(events)
            row={'run_id':run_id,'case':name,'variant':variant,'change':change,'level':level,
                 'completion_rate':result['summary']['completed']/max(1,len(j)),
                 'joint_ci_low':lo,'joint_ci_high':hi,'independent_days_assumed':len(events),
                 'completed_job_ids_sha256':hashlib.sha256('\n'.join(sorted(p['job_id'] for p in result['placements'])).encode()).hexdigest(),
                 'reserved_gpu_hours':sum(x['gpu_used'] for x in result['hourly'])*e.slot_hours,
                 'completed_nominal_gpu_hours':sum(x.gpus*x.duration*e.slot_hours for x in j if x.id in {p['job_id'] for p in result['placements']}),
                 **{k:v for k,v in result['summary'].items() if not isinstance(v,dict)}}
            summaries.append(row);results[run_id]=result
            with gzip.open(out/'records'/f'{run_id}.json.gz','wt') as f:json.dump(result,f,allow_nan=False)
            if change=='base':
                for rowd in diagnose(e,s,cal,start,stop,mode=policy.risk):diagnostics.append({'run_id':run_id,**rowd})
                coverage.append({'run_id':run_id,'diagnostic_scope':'joint bounds, including for point-policy reference',**cal.evaluate(e.values,start,stop)})
            print(run_id,result['summary']['completed'],'/',len(j),f'{time.perf_counter()-tic:.1f}s',flush=True)
        except Exception as exc:
            failures.append({'run_id':run_id,'type':type(exc).__name__,'error':str(exc)})
            print('FAILED',run_id,str(exc),flush=True)

    for case in cases:
        for variant in config['variants']:execute(case,variant)
    # Sensitivity is exploratory and may include different budgets by design.
    # Every compared method receives exactly the same changed scenario.
    for case in [cases[0],cases[-1]]:
        for parameter,levels in [('pue',[1.10,1.58]),('wue',[.575,1.725]),
            ('indirect',[.1,2.0]),('gpu_kw',[.1,.3]),('idle_kw',[.05,.2]),
            ('transfer_kwh_per_gb',[.001,.004]),('cooling_amplitude',[0.,2.])]:
            for level in levels:
                e=copy.deepcopy(case[1]);s=list(case[2]);j=list(case[3])
                if parameter=='pue':e.values[:,:,1]=level
                elif parameter=='wue':e.values[:,:,2]=level
                elif parameter=='indirect':e.indirect_l_per_kwh[:]=level
                elif parameter=='gpu_kw':j=[replace(x,kw_per_gpu=level) for x in j]
                elif parameter in ('idle_kw','transfer_kwh_per_gb'):s=[replace(x,**{parameter:level}) for x in s]
                elif parameter=='cooling_amplitude':
                    # Center on training-only means; avoid test-derived centering.
                    center=e.values[:case[6],:,1:].mean(axis=0)
                    e.values[:,:,1:]=center+level*(e.values[:,:,1:]-center)
                    e.values[:,:,1]=np.maximum(1,e.values[:,:,1]);e.values[:,:,2]=np.maximum(0,e.values[:,:,2])
                for v in ['deterministic','joint']:execute(case,v,parameter,str(level),e,s,j)
        for rule in ['fixed','reciprocal','linear']:
            scores=[r['bws_score'] for r in watershed]
            # Synthetic case uses the same scores solely as a labelled scenario transfer.
            s=[replace(x,scarcity=scores[i],daily_water_l=scarcity_budget(10,scores[i],rule)) for i,x in enumerate(case[2])]
            for v in ['deterministic','joint']:execute(case,v,'budget_rule',rule,sites=s)
        # Published coefficients are an explicit hypothetical scenario, not site validation.
        e=copy.deepcopy(case[1]);e.values[:,:,1]=1.10;e.values[:,:,2]=1.15
        j=[replace(x,kw_per_gpu=published_kw) for x in case[3]]
        for v in ['deterministic','joint']:
            execute(case,v,'published_profile','nominal',env=e,jobs=j)
            execute(case,v,'published_profile','capped',env=e,jobs=j,power_modes=modes)
    write_csv(out/'tables/main_results.csv',summaries)
    write_csv(out/'tables/conservatism.csv',diagnostics)
    (out/'coverage.json').write_text(json.dumps(coverage,indent=2))
    (out/'failures.json').write_text(json.dumps(failures,indent=2))
    # Fairness guard: refuse savings comparisons when completed identities differ.
    matched=[]
    for row in summaries:
        if row['variant']=='deterministic':continue
        ref=next((r for r in summaries if r['case']==row['case'] and r['change']==row['change'] and
                  r['level']==row['level'] and r['variant']=='deterministic'),None)
        if ref is None:continue
        exact=row['completed_job_ids_sha256']==ref['completed_job_ids_sha256']
        matched.append({'run_id':row['run_id'],'reference_run_id':ref['run_id'],
            'completion_rate':row['completion_rate'],'reference_completion_rate':ref['completion_rate'],
            'same_completed_jobs':exact,'energy_difference_kwh':row['total_energy_kwh']-ref['total_energy_kwh'] if exact else None,
            'water_difference_l':row['total_water_l']-ref['total_water_l'] if exact else None,
            'interpretation':'matched identities; exploratory' if exact else 'unmatched service; savings comparison withheld'})
    write_csv(out/'tables/matched_service.csv',matched)
    latex_table(out/'tables/matched_service.tex',matched)
    compact=[{k:r[k] for k in ['run_id','completion_rate','total_energy_kwh','total_water_l','joint_day_violation_rate','joint_ci_low','joint_ci_high']} for r in summaries]
    latex_table(out/'tables/main_results.tex',compact)
    plots(out,summaries,diagnostics,profile_rows,watershed)
    with tarfile.open(out/'run-records.tar.gz','w:gz') as tar:
        for p in sorted((out/'records').glob('*')):tar.add(p,arcname=p.name)
    for p in (out/'records').glob('*'):p.unlink()
    (out/'records').rmdir()
    manifest['completed_runs']=len(summaries);manifest['failed_runs']=len(failures)
    manifest['artifact_hashes']={str(p.relative_to(out)):sha256(p) for p in out.rglob('*') if p.is_file() and p.name!='manifest.json'}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print('COMPLETE',len(summaries),'runs;',len(failures),'failures',flush=True)
    if failures:raise SystemExit(1)


def plots(out,rows,diagnostics,profiles,watershed):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.size':9,'axes.spines.top':False,'axes.spines.right':False,'svg.fonttype':'none'})
    captions=[]
    def save(fig,name,caption):
        fig.suptitle(caption,fontsize=10)
        for ext in ['svg','pdf','png']:fig.savefig(out/'figures'/f'{name}.{ext}',dpi=160,bbox_inches='tight')
        plt.close(fig);captions.append({'figure':name,'caption':caption,'data':'tables/main_results.csv; run-records.tar.gz unless specified'})
    base=[r for r in rows if r['change']=='base']
    public=[r for r in base if r['case']=='public-development']
    fig,axes=plt.subplots(1,3,figsize=(12,4),layout='constrained')
    for ax,key,unit in zip(axes,['completion_rate','total_energy_kwh','total_water_l'],['Completion fraction','Energy (kWh)','Consumption (L)']):
        ax.bar([r['variant'] for r in public],[r[key] for r in public],color='#527c98')
        ax.set_ylabel(unit);ax.tick_params(axis='x',rotation=55)
    save(fig,'public_comparison','Public-input development simulation: resource totals must be read beside completion')
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    for ax,key,label in zip(axes,['total_energy_kwh','total_water_l'],['Energy (kWh)','Consumption (L)']):
        for r in base:
            ax.scatter(r['completion_rate'],r[key],marker='s' if r['case'].startswith('public') else 'o',label=r['variant'] if r['case']=='public-development' else None)
        ax.set_xlabel('Completion fraction');ax.set_ylabel(label)
    axes[1].legend(fontsize=7)
    save(fig,'completion_tradeoffs','Development outcomes: circles synthetic, squares public; unmatched service is not savings')
    fig,ax=plt.subplots(figsize=(8,4),layout='constrained')
    for i,r in enumerate(public):
        ax.errorbar(i,r['joint_day_violation_rate'],yerr=[[r['joint_day_violation_rate']-r['joint_ci_low']],[r['joint_ci_high']-r['joint_day_violation_rate']]],fmt='o',capsize=4)
    ax.axhline(.05,ls='--',label='5% target');ax.set_xticks(range(len(public)),[r['variant'] for r in public],rotation=30)
    ax.set_ylabel('Joint daily violation fraction');ax.legend()
    save(fig,'violations','Four-day replay: 95% binomial intervals assume independent days; cannot certify 5% risk')
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    for ax,metric in zip(axes,['background_kw_bias','background_kw_margin']):
        vals=[]
        for r in public:vals.append(np.mean([d[metric] for d in diagnostics if d['run_id']==r['run_id']]))
        ax.bar([r['variant'] for r in public],vals);ax.tick_params(axis='x',rotation=40);ax.set_ylabel(metric+' (kW)')
    save(fig,'forecast_diagnosis','Public development forecast bias and bound width; source: tables/conservatism.csv')
    fig,ax=plt.subplots(figsize=(9,4),layout='constrained')
    for domain in ['synthetic-20','public-development']:
        selected=[r for r in rows if r['case']==domain and r['variant']=='joint' and r['change'] not in ['base','budget_rule','published_profile']]
        ax.plot(range(len(selected)),[r['completion_rate'] for r in selected],'.-',label=domain)
    ax.set_xticks(range(len(selected)),[r['change']+'='+str(r['level']) for r in selected],rotation=65,ha='right')
    ax.set_ylabel('Completion fraction');ax.legend()
    save(fig,'sensitivity','One-factor sensitivity: fixed risk policy, identical scenario per comparator; development only')
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    axes[0].plot([r['power_limit'] for r in profiles],[r['energy_per_epoch_j'] for r in profiles],'o-')
    axes[0].set(xlabel='Power limit (W)',ylabel='Published energy per epoch (J)')
    axes[1].plot([r['power_limit'] for r in profiles],[r['time_per_epoch'] for r in profiles],'o-')
    axes[1].set(xlabel='Power limit (W)',ylabel='Published seconds per epoch')
    save(fig,'published_power','Published Zeus V100 / CIFAR100 ShuffleNetV2 / Adam / batch 1024; not locally measured')
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout='constrained')
    axes[0].bar([r['region'] for r in watershed],[r['bws_score'] for r in watershed]);axes[0].set_ylabel('Aqueduct baseline stress score (0–5)')
    for rule in ['fixed','reciprocal','linear']:
        axes[1].plot([r['region'] for r in watershed],[r[rule+'_budget_l_per_day'] for r in watershed],'o-',label=rule)
    axes[1].set_ylabel('Assumed allocation rule (L/day)');axes[1].legend()
    save(fig,'scarcity_budgets','Verified proxy-point watershed join; allocation rules are assumptions, not watershed supply')
    for name,caption in [('workflow','Inputs → chronological calibration → constrained placement → realized accounting → audit'),
                          ('architecture','Research layers: public inputs, forecasting, scheduler, simulator and evidence outputs')]:
        fig,ax=plt.subplots(figsize=(10,3));ax.axis('off')
        labels=['EIA / NOAA / Alibaba\nAqueduct / Zeus','Causal forecasts\nRisk envelopes','Resource + water\nconstrained scheduler','Simulation accounting\nRun IDs + tables']
        for i,label in enumerate(labels):
            x=.12+i*.25
            ax.text(x,.5,label,ha='center',va='center',bbox={'boxstyle':'round,pad=.8','fc':'#e5eef6','ec':'#527c98'},transform=ax.transAxes)
            if i<3:ax.annotate('',xy=(x+.17,.5),xytext=(x+.10,.5),xycoords='axes fraction',arrowprops={'arrowstyle':'->'})
        save(fig,name,caption+' (schematic; no measured values)')
    write_csv(out/'tables/figure_captions.csv',captions)


if __name__=='__main__':main()
