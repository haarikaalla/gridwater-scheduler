"""Supplement the development checkpoint with sourced water scenarios and audit.

This is an exploratory sensitivity extension, not tuning or held-out evaluation.
"""
import argparse
import copy
import csv
from dataclasses import replace
import gzip
import hashlib
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from gridwater.data import load_scenario,sha256
from gridwater.fixtures import synthetic
from gridwater.model import Policy
from gridwater.research import ResearchCalibrator
from gridwater.simulator import simulate
from gridwater.experiment import write_csv
from rebuild_checkpoint import profiles,latex_table,interval


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);a=p.parse_args();out=Path(a.output)
    if (out/'supplement-manifest.json').exists():raise ValueError('Supplement already exists; use a fresh rebuild')
    manifest=json.loads((out/'manifest.json').read_text())
    for rel,digest in manifest['artifact_hashes'].items():
        if sha256(out/rel)!=digest:raise ValueError('Original checkpoint artifact changed: '+rel)
    params=json.loads(Path('evidence/parameters.json').read_text())
    write_csv(out/'tables/parameters_sources.csv',params)
    latex_table(out/'tables/parameters_sources.tex',params)
    rows=list(csv.DictReader((out/'tables/main_results.csv').open()))
    diagnostic=list(csv.DictReader((out/'tables/conservatism.csv').open()))
    aggregate=[]
    for run in [r for r in rows if r['change']=='base']:
        d=[r for r in diagnostic if r['run_id']==run['run_id']]
        bad={r['slot'] for r in d if r['bound_idle_grid_infeasible']=='True'}
        point_bad={r['slot'] for r in d if r['point_idle_grid_infeasible']=='True'}
        record={'run_id':run['run_id'],'origins':len({r['slot'] for r in d}),
                'idle_bound_infeasible_origins':len(bad),'idle_point_infeasible_origins':len(point_bad),
                'completion_rate':float(run['completion_rate'])}
        for metric in ['background_kw_bias','background_kw_mae','background_kw_margin','pue_bias','pue_margin','wue_l_per_it_kwh_bias','wue_l_per_it_kwh_margin']:
            record[metric]=float(np.mean([float(r[metric]) for r in d]))
        aggregate.append(record)
    write_csv(out/'tables/diagnosis_summary.csv',aggregate);latex_table(out/'tables/diagnosis_summary.tex',aggregate)
    sensitivity=[]
    for case in ['synthetic-20','public-development']:
        for parameter in sorted({r['change'] for r in rows if r['change']!='base'}):
            selected=[r for r in rows if r['case']==case and r['change']==parameter and r['variant']=='joint']
            sensitivity.append({'case':case,'parameter':parameter,
                'completion_min':min(float(r['completion_rate']) for r in selected),
                'completion_max':max(float(r['completion_rate']) for r in selected),
                'energy_min_kwh':min(float(r['total_energy_kwh']) for r in selected),
                'energy_max_kwh':max(float(r['total_energy_kwh']) for r in selected),
                'water_min_l':min(float(r['total_water_l']) for r in selected),
                'water_max_l':max(float(r['total_water_l']) for r in selected),
                'completion_sensitive':len({r['completion_rate'] for r in selected})>1,
                'interpretation':'Different scenario settings; totals not causal savings'})
    write_csv(out/'tables/sensitivity_summary.csv',sensitivity)
    latex_table(out/'tables/sensitivity_summary.tex',sensitivity)
    profile,_,kw=profiles(Path('data/raw'))
    env,sites,jobs,start,stop=synthetic(20,days=100,jobs_per_day=12,test_days=4)
    cases=[('synthetic-20',env,sites,jobs,start,stop,480,1920)]
    env,sites,jobs,meta=load_scenario('data/processed/development')
    cases.append(('public-development',env,sites,jobs,meta['start'],meta['stop'],meta['train_end'],meta['calibration_end']))
    supplemental=[];raw_records=[];withdrawals=[]
    for name,env,sites,jobs,start,stop,train,calend in cases:
        for gal in [130,205,300]:
            e=copy.deepcopy(env);e.values[:,:,1]=1.10;e.values[:,:,2]=1.15
            e.indirect_l_per_kwh[:]=gal*3.785411784/1000
            j=[replace(x,kw_per_gpu=kw) for x in jobs]
            cal=ResearchCalibrator.fit_variant(e.values,train,calend,.05,'joint')
            for variant in ['deterministic','joint']:
                result=simulate(j,sites,e,cal,Policy(variant,risk='point' if variant=='deterministic' else 'joint'),start,stop)
                rid=f'{name}__{variant}__ngcc-water__{gal}'
                result['run_id']=rid;result['config']={'pue':1.10,'consumption_wue':1.15,'gpu_kw':kw,
                    'indirect_consumption_l_per_kwh':gal*3.785411784/1000,'source':'Macknick et al. 2012 Table 2',
                    'scope':'Assumed NGCC tower electricity supply; NOT regional grid mix','status':'exploratory'}
                raw_records.append(result)
                summary=result['summary'];lo,hi=interval([d['violation'] for d in result['daily_joint_events']])
                supplemental.append({'run_id':rid,'completion_rate':summary['completed']/len(jobs),
                    'completed':summary['completed'],'offered':len(jobs),'energy_kwh':summary['total_energy_kwh'],
                    'direct_consumption_l':summary['direct_water_l'],'indirect_consumption_l':summary['indirect_water_l'],
                    'joint_violation_rate':summary['joint_day_violation_rate'],'joint_ci_low':lo,'joint_ci_high':hi})
                for fraction in [.7,.8,.9]:
                    withdrawals.append({'run_id':rid,'completion_rate':summary['completed']/len(jobs),
                        'direct_consumption_l':summary['direct_water_l'],'consumed_fraction':fraction,
                        'derived_direct_withdrawal_l':summary['direct_water_l']/fraction,
                        'indirect_consumption_l':summary['indirect_water_l'],'indirect_withdrawal_l':None,
                        'status':'Derived scenario; fraction 0.8 published, 0.7/0.9 assumed; unknown indirect withdrawals not zero'})
    write_csv(out/'tables/sourced_water_sensitivity.csv',supplemental)
    latex_table(out/'tables/sourced_water_sensitivity.tex',supplemental)
    write_csv(out/'tables/withdrawal_consumption.csv',withdrawals)
    with gzip.open(out/'supplement-run-records.json.gz','wt') as f:json.dump(raw_records,f,allow_nan=False)
    report(out,rows,aggregate,sensitivity,supplemental)
    draw(out,rows,aggregate,supplemental)
    sm={'status':'exploratory sensitivity extension, not confirmatory','runs':len(supplemental),
        'source_sha256':sha256(__file__),'parameters_sha256':sha256('evidence/parameters.json'),
        'main_manifest_sha256':sha256(out/'manifest.json'),
        'scope':'published water factors transferred to hypothetical NGCC-supplied sites',
        'artifact_hashes':{str(f.relative_to(out)):sha256(f) for f in out.rglob('*') if f.is_file()}}
    (out/'supplement-manifest.json').write_text(json.dumps(sm,indent=2))
    print('Supplement complete:',len(supplemental),'additional simulations')


def report(out,rows,diagnosis,sensitivity,supplemental):
    base=[r for r in rows if r['change']=='base']
    text=['# Steps 1–3 development checkpoint','',
        f'{len(rows)} primary development simulations plus {len(supplemental)} sourced-water sensitivity simulations. All values are simulated with public inputs or synthetic inputs. No locally measured GPU/facility data. No final held-out evaluation was performed.','',
        '## Central claim','',
        '**Not supported.** The risk methods do not match deterministic completion on the original-coefficient public development replay. No variant is promoted. Zero violations over four days gives a two-sided 95% binomial upper bound of 60.24%, even before accounting for serial dependence; it cannot establish a 5% limit.','',
        '## Actual development results','',
        '| Case | Variant | Completed / offered | Energy kWh | Water L | Joint daily violations |',
        '|---|---|---:|---:|---:|---:|']
    for r in base:text.append(f"| {r['case']} | {r['variant']} | {r['completed']} / {r['offered']} | {float(r['total_energy_kwh']):.4f} | {float(r['total_water_l']):.4f} | {float(r['joint_day_violation_rate']):.3f} |")
    text+=['','## Diagnosis','',
        'The original implementation already uses a joint maximum score across time, regions and variables, without a union bound. Equal family budgets are a separate Bonferroni-style allocation and need more calibration blocks. The rolling variant updates scores only after observations arrive. Score-CVaR uses a conservative tail-score envelope; it is not a full CVaR MILP.','',
        '| Case / variant | Idle-only point envelope infeasible | Idle-only calibrated envelope infeasible | Origins | Grid forecast bias kW | Grid margin kW |',
        '|---|---:|---:|---:|---:|---:|']
    for r in diagnosis:text.append(f"| {r['run_id']} | {r['idle_point_infeasible_origins']} | {r['idle_bound_infeasible_origins']} | {r['origins']} | {r['background_kw_bias']:.4f} | {r['background_kw_margin']:.4f} |")
    text+=['','A negative fixed-load resource bound makes the entire joint plan infeasible because candidate load coefficients are nonnegative. The added presolve records this condition and returns no assignments without relaxing the limit. Idle diagnostics isolate the forecast envelope; they are not a claim that every missed job has a unique causal explanation.','',
        '## Coefficients and sensitivity','',
        'See parameters_sources.csv. Published PUE 1.10 and consumptive WUE 1.15 are used as constant scenarios; neither validates hourly site-specific curves. Zeus contributes actual published average-power and epoch-time pairs, but assigning them to unknown trace tasks remains an assumption. The supplemental water study uses Macknick 2012 Table 2 NGCC tower factors 130/205/300 US gal/MWh converted to L/kWh; those are technology scenarios, not verified regional electricity mixes.','',
        'Withdrawal is estimated separately from consumption only when a fraction is specified. Unknown indirect withdrawals remain missing. They are not added to consumptive totals. Published direct water values and assumed hourly dynamics can materially change feasibility, so coefficient uncertainty is not a minor reporting issue.','',
        '## Scarcity','',
        'Official WRI Aqueduct 4.0 polygons uniquely cover all three NOAA station proxies. Licence: CC BY 4.0. Station coordinates represent hypothetical facilities, not the entire electricity balancing authority or actual data centers. Fixed, reciprocal and linear budget rules derive from an assumed 10 L/day reference. The budgets are scenarios, not hydrologically validated allocations. Stress-score-weighted direct litres are a screening metric, not a volumetric footprint; no watershed weighting is assigned to indirect water without generation geography.','',
        '## Strongest honest narrower claim','',
        'This simulator exposes how joint forecast envelopes and uncertain cooling coefficients can make fixed background operation appear infeasible, reducing service even when point-forecast scheduling completes the workload. Published coefficients and watershed joins make those modeling choices traceable; they do not establish real-world savings or superiority of risk-aware scheduling.','',
        '## Gate status and remaining weaknesses','',
        '- Step 1: diagnosis and development comparisons implemented; no successful variant retained. Full CVaR optimization, adaptive error-rate control, service-matching optimization and independent held-out validation remain.','- Step 2: source register, published-coefficient alternatives, measured-in-literature power profiles and sensitivities implemented. Site-specific cooling curves, regional generation water factors, idle/network measurements and fully sourced coefficients remain unresolved; this scientific gate is not passed.','- Step 3: verified catchment join and alternative budget experiments implemented. Real utility allocations, facility coordinates and generating-watershed joins remain unresolved; budget validity is conditional.','- Steps 4–9: not executed at this checkpoint. Thousands of tasks, independent seasons, full comparator review, novelty, final frozen protocol, ablations and scalability are still required.','- The prior conversation’s 135-run follow-up is not in upstream main and is not silently reconstructed.','- Current evidence supports an exploratory simulation/benchmark study or workshop contribution. It does not support a journal-readiness or Q1 claim.','',
        '## Reproduction and evidence','',
        'Raw run records, hourly accounting, unserved job IDs and solver outcomes are in run-records.tar.gz and supplement-run-records.json.gz. Configs, source/input hashes, plotted data and captions accompany them. Main records are immutable; the supplement manifest inventories added artifacts. Figures are static products of executed simulations, not a live data-center dashboard.','',
        'Pause here for the user’s requested Steps 1–3 approval before Step 4.']
    (out/'REPORT.md').write_text('\n'.join(text)+'\n')


def draw(out,rows,diagnosis,supplemental):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    def save(fig,name):
        for ext in ['pdf','svg','png']:fig.savefig(out/'figures'/f'{name}.{ext}',dpi=160,bbox_inches='tight')
        plt.close(fig)
    public=[r for r in diagnosis if r['run_id'].startswith('public-development')]
    fig,ax=plt.subplots(figsize=(9,4),layout='constrained')
    ax.bar([r['run_id'].split('__')[1] for r in public],[r['idle_bound_infeasible_origins']/r['origins'] for r in public])
    ax.set(ylabel='Fraction of origins with idle-only infeasibility',title='Failure diagnosis: public development replay; no limits relaxed')
    ax.tick_params(axis='x',rotation=25);save(fig,'fixed_load_failure')
    fig,axes=plt.subplots(1,2,figsize=(11,4),layout='constrained')
    for domain,ax in zip(['synthetic-20','public-development'],axes):
        r=[x for x in supplemental if x['run_id'].startswith(domain+'__joint')]
        xx=[x['run_id'].split('__')[-1] for x in r]
        ax.bar(xx,[x['direct_consumption_l'] for x in r],label='Direct consumption')
        ax.bar(xx,[x['indirect_consumption_l'] for x in r],bottom=[x['direct_consumption_l'] for x in r],label='Indirect consumption')
        ax.set(xlabel='Published NGCC tower factor (US gal/MWh)',ylabel='Water consumption (L)',title=domain)
        for i,x in enumerate(r):ax.text(i,x['direct_consumption_l']+x['indirect_consumption_l'],f"{x['completed']}/{x['offered']} completed",ha='center',fontsize=8)
    axes[1].legend();fig.suptitle('Published water-factor scenario sensitivity; not regional-grid measurements')
    save(fig,'water_boundaries')


if __name__=='__main__':main()
