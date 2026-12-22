"""Figures and short report from archived exploratory table values only."""
import csv,json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def render(out):
    out=Path(out);rows=list(csv.DictReader((out/'tables/main_results.csv').open()))
    captions=[]
    def save(name,caption):
        plt.figtext(.01,.01,'Simulated development results; not measured facility savings.',fontsize=8)
        plt.tight_layout(rect=(0,.04,1,1))
        for ext in ['png','svg','pdf']:plt.savefig(out/'figures'/(name+'.'+ext),dpi=180)
        plt.close();captions.append({'figure':name,'caption':caption,'source':'tables/main_results.csv','run_ids':[r['run_id'] for r in rows]})
    methods=['deterministic','variable-joint','constraint-joint'];colors=['#64748b','#c27b36','#386cb0']
    small=[r for r in rows if r['case'].startswith('small-') or r['case']=='public-small']
    cases=list(dict.fromkeys(r['case'] for r in small));x=np.arange(len(cases))
    plt.figure(figsize=(10,4))
    for i,(m,c) in enumerate(zip(methods,colors)):
        vals=[next(float(r['completion_rate'])*100 for r in small if r['case']==case and r['method']==m) for case in cases]
        plt.bar(x+(i-1)*.24,vals,.24,label=m,color=c)
    plt.xticks(x,cases,rotation=12);plt.ylabel('Completed offered tasks (%)');plt.ylim(0,105);plt.legend()
    save('completion_calibration','Same workload, limits and streaming coordinator; only forecast bounds differ. Zero service is not an efficiency gain.')
    fig,axes=plt.subplots(1,3,figsize=(13,4))
    for ax,key,label in zip(axes,['total_energy_kwh','total_water_l','peak_facility_kw'],['Energy (kWh)','Consumption (L)','Peak facility load (kW)']):
        for m,c in zip(methods,colors):
            rr=[r for r in rows if r['method']==m]
            ax.scatter([100*float(r['completion_rate']) for r in rr],[float(r[key]) for r in rr],label=m,color=c,alpha=.65)
        ax.set_xlabel('Completion (%)');ax.set_ylabel(label)
    axes[0].legend(fontsize=7)
    save('service_resource_tradeoffs','Every point is an executed run. These are trade-off scatterplots, not an optimized Pareto frontier or matched-service savings.')
    stress=[r for r in rows if r['case']=='large-synthetic-30'];scenarios=list(dict.fromkeys(r['stress'] for r in stress));x=np.arange(len(scenarios))
    fig,axes=plt.subplots(2,1,figsize=(11,7))
    for i,(m,c) in enumerate(zip(methods,colors)):
        rr=[next(r for r in stress if r['stress']==s and r['method']==m) for s in scenarios]
        axes[0].bar(x+(i-1)*.24,[100*float(r['completion_rate']) for r in rr],.24,label=m,color=c)
        axes[1].bar(x+(i-1)*.24,[100*float(r['joint_day_violation_rate']) for r in rr],.24,color=c)
    axes[0].set_ylabel('Completion (%)');axes[0].legend();axes[1].set_ylabel('Days with violation (%)');axes[1].set_xticks(x,scenarios,rotation=12)
    save('stress_cases','Seed 30, 1,000 jobs per stress case. Total violations include unavoidable background/outage events. One seed per stress is exploratory.')
    public=[r for r in rows if r['case'].startswith('public-window')];cases=list(dict.fromkeys(r['case'] for r in public));x=np.arange(len(cases))
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    for i,(m,c) in enumerate(zip(methods,colors)):
        rr=[next(r for r in public if r['case']==s and r['method']==m) for s in cases]
        axes[0].bar(x+(i-1)*.24,[100*float(r['completion_rate']) for r in rr],.24,label=m,color=c)
        axes[1].bar(x+(i-1)*.24,[float(r['solver_seconds']) for r in rr],.24,color=c)
    axes[0].legend(fontsize=8);axes[0].set_ylabel('Completion (%)');axes[1].set_ylabel('Scheduler runtime (s)')
    for a in axes:a.set_xticks(x,cases)
    save('public_windows','All eligible tasks from three distinct trace windows, same small fixed sites. Not complete job dependency graphs or three seasons; runtime is host-specific.')
    plt.figure(figsize=(9,4))
    for m,c in zip(methods,colors):
        rr=[r for r in rows if r['method']==m and r['stress']=='base']
        plt.scatter([int(r['offered']) for r in rr],[float(r['solver_seconds']) for r in rr],label=m,color=c)
    plt.xlabel('Offered tasks');plt.ylabel('Scheduler runtime (s)');plt.legend()
    save('runtime_workloads','Observed runtime across different workloads, not a controlled scalability law. Infeasible methods often exit early.')
    (out/'figures/captions.json').write_text(json.dumps(captions,indent=2))
    lines=['# Combined-load development results','',f'{len(rows)} executed simulations. All results are exploratory; no final held-out experiment was run.','',
      '| Case | Stress | Method | Completed/offered | Energy kWh | Water L | Joint violation days |',
      '|---|---|---|---:|---:|---:|---:|']
    lines += [f"| {r['case']} | {r['stress']} | {r['method']} | {r['completed']}/{r['offered']} | {float(r['total_energy_kwh']):.3f} | {float(r['total_water_l']):.3f} | {float(r['joint_day_violation_rate']):.3f} |" for r in rows]
    lines+=['','The method is experimental and is not promoted. See matched_service.csv before comparing savings. Equal task counts alone do not match service. Binomial intervals in the table assume independent days; real serial dependence invalidates that interpretation. One to four observed days cannot certify a 5% risk target.','',
     'Regional bidders are deterministic controllers, not LLM agents. The new implementation bounds candidate memory by one job; hourly history and output records still grow with experiment length. Environmental limits and deadlines are unchanged. Combined-load endpoint calibration is an application of existing conformal robust optimization ideas; novelty is not established.','',
     'Public windows include every eligible successful short single-instance task in each specified arrival window, not every trace record or complete multi-task jobs. Site resources are intentionally kept equal and fixed across schedulers; overload is reported, not removed. Environmental windows are development windows from one season range, not three independent seasons.','',
     'Remaining gates: broader matched-service evidence, exact published-method reproduction, full closest-paper review, independent seasons and realistic workload/resource scales, justified facility budgets and cooling models, frozen final protocol, controlled ablation/scalability and optional hardware measurement.']
    (out/'REPORT.md').write_text('\n'.join(lines)+'\n')
