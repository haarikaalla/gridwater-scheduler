"""Run matched-work public-carbon replays; all device/water outcomes are simulated."""
import argparse,csv,hashlib,json,shutil,sys
from dataclasses import asdict
from datetime import date,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from gridwater.carbon_feed import normalize
from gridwater.lifecycle import footprint,causal_day_forecast,select
from gridwater.data import sha256,download
from gridwater.experiment import write_csv
from capture_carbon_snapshot import capture
from rebuild_checkpoint import profiles,latex_table


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--source-root');a=p.parse_args()
    out=Path(a.output)
    if out.exists():raise ValueError('Use a fresh output directory')
    for x in [out,out/'sources',out/'tables',out/'figures']:x.mkdir(parents=True)
    cfg=json.loads(Path('configs/lifecycle_development.json').read_text());(out/'config.json').write_text(json.dumps(cfg,indent=2))
    profile_source=next(r for r in json.loads(Path('evidence/downloads.json').read_text()) if r['file']=='zeus-summary_power_v100.csv')
    profile_path=Path('data/raw')/profile_source['file']
    if not profile_path.exists():download(profile_source['url'],profile_path,profile_source['sha256'])
    if sha256(profile_path)!=profile_source['sha256']:raise ValueError('Published power profile checksum mismatch')
    manifest={'status':cfg['status'],'run_kind':'simulated single-job dedicated reservations with public carbon inputs',
      'source_hashes':{str(x):sha256(x) for x in [Path(__file__),Path('src/gridwater/lifecycle.py'),Path('src/gridwater/carbon_feed.py'),Path('configs/lifecycle_development.json'),Path('docs/research/lifecycle-protocol.md')]},
      'profile_sha256':sha256('data/raw/zeus-summary_power_v100.csv'),'failures':[]}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    profile_rows,_,_=profiles(Path('data/raw'));write_csv(out/'tables/power_profiles.csv',profile_rows)
    rows=[];raw_records=[]
    for day in cfg['source_windows']:
        start=day+'T00:00Z';end=(date.fromisoformat(day)+timedelta(days=2)).isoformat()+'T00:00Z';dest=out/'sources'/day
        try:
            if a.source_root:
                src=Path(a.source_root)/day;m=json.loads((src/'manifest.json').read_text())
                if sha256(src/'response.json')!=m['source_sha256']:raise ValueError('Archived carbon source hash mismatch')
                series=normalize(json.loads((src/'response.json').read_text()),start,end)
                shutil.copytree(src,dest)
            else:series,m=capture(start,end,dest)
        except Exception as ex:
            manifest['failures'].append({'source_window':day,'type':type(ex).__name__,'error':str(ex)})
            (out/'manifest.json').write_text(json.dumps(manifest,indent=2));raise
        actual=np.array([r['carbon_kg_per_kwh'] for r in series])
        for arrival in cfg['arrivals_hours_second_day']:
            origin=24+arrival;forecast=causal_day_forecast(actual,origin)
            for standby in cfg['standby_kw']:
                reference,_=select('immediate-nominal',origin,forecast,profile_rows,standby,cfg)
                baseline=footprint(reference,actual,pue=cfg['pue'],wue=cfg['consumptive_wue_l_per_it_kwh'],indirect=cfg['indirect_consumption_l_per_facility_kwh'])
                episode=f'{day}__arrival-{arrival:02}__standby-{standby}'
                for method in cfg['methods']:
                    reservation,predicted=select(method,origin,forecast,profile_rows,standby,cfg)
                    realized=footprint(reservation,actual,pue=cfg['pue'],wue=cfg['consumptive_wue_l_per_it_kwh'],indirect=cfg['indirect_consumption_l_per_facility_kwh'])
                    run_id=episode+'__'+method
                    row={'run_id':run_id,'episode':episode,'source_window':day,'arrival_hour':arrival,'standby_kw':standby,'method':method,
                         'completed':1,'offered':1,'deadline_met':realized['completion_h']<=cfg['deadline_hours']+1e-9,**realized}
                    for k in ['energy_kwh','water_l','carbon_kg']:
                        row[k+'_saving_pct']=100*(baseline[k]-realized[k])/baseline[k] if baseline[k]>0 else None
                        row[k+'_predicted']=predicted[k]
                        row[k+'_worse_than_reference']=realized[k]>baseline[k]+1e-12
                    rows.append(row)
                    raw_records.append({'run_id':run_id,'source_sha256':m['source_sha256'],'reservation':asdict(reservation),
                        'predicted':predicted,'realized':realized,'baseline':baseline,
                        'evidence':'simulated; published power curve and grid estimates; assumed duration transfer, standby and water coefficients'})
    write_csv(out/'tables/main_results.csv',rows)
    with (out/'run_records.jsonl').open('w') as f:
        for r in raw_records:f.write(json.dumps(r,allow_nan=False)+'\n')
    summary=[]
    for method in cfg['methods']:
        rr=[r for r in rows if r['method']==method]
        summary.append({'method':method,'episodes':len(rr),'completed':sum(r['completed'] for r in rr),
                        'completion_rate':sum(r['completed'] for r in rr)/len(rr),
                        **{'mean_'+k+'_saving_pct':float(np.mean([r[k+'_saving_pct'] for r in rr])) for k in ['energy_kwh','water_l','carbon_kg']},
                        'mean_delay_h':float(np.mean([r['delay_h'] for r in rr])),
                        'carbon_harm_episodes':sum(r['carbon_kg_worse_than_reference'] for r in rr),
                        'energy_harm_episodes':sum(r['energy_kwh_worse_than_reference'] for r in rr),
                        'water_harm_episodes':sum(r['water_l_worse_than_reference'] for r in rr)})
    write_csv(out/'tables/method_summary.csv',summary);latex_table(out/'tables/method_summary.tex',summary)
    from summarize_lifecycle import summarize
    summarize(out)
    seasonal=[]
    for day in cfg['source_windows']:
        for method in cfg['methods']:
            rr=[r for r in rows if r['source_window']==day and r['method']==method]
            seasonal.append({'source_window':day,'method':method,'episodes':len(rr),'completion_rate':1.,
                **{'mean_'+k+'_saving_pct':float(np.mean([r[k+'_saving_pct'] for r in rr])) for k in ['energy_kwh','water_l','carbon_kg']}})
    write_csv(out/'tables/seasonal_summary.csv',seasonal)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    keys=['energy_kwh','water_l','carbon_kg'];labels=['Energy reduction (%)','Modeled water reduction (%)','Carbon reduction (%)']
    fig,axes=plt.subplots(1,3,figsize=(13,5))
    for ax,key,label in zip(axes,keys,labels):
        ax.barh([r['method'] for r in summary],[r['mean_'+key+'_saving_pct'] for r in summary],color='#356c9b');ax.axvline(0,color='black',lw=.7);ax.set_xlabel(label)
    captions=[]
    def save(name,caption):
        plt.figtext(.01,.01,'Simulated reservations with public carbon inputs; 100% completion. Not facility measurements.',fontsize=8)
        plt.tight_layout(rect=(0,.05,1,1))
        for ext in ['png','svg','pdf']:plt.savefig(out/'figures'/(name+'.'+ext),dpi=180)
        plt.close();captions.append({'figure':name,'caption':caption,'source':'tables/main_results.csv','run_ids':[r['run_id'] for r in rows]})
    save('energy_water_carbon','Mean paired episode percentage changes relative to immediate nominal execution. Negative values mean increased footprint. Episodes overlap and are not independent replications.')
    fig,axes=plt.subplots(1,3,figsize=(13,4))
    for ax,key,label in zip(axes,keys,labels):
        for method in cfg['methods'][1:]:
            yy=[np.mean([r[key+'_saving_pct'] for r in rows if r['standby_kw']==idle and r['method']==method]) for idle in cfg['standby_kw']]
            ax.plot(cfg['standby_kw'],yy,marker='o',label=method)
        ax.axhline(0,color='black',lw=.7);ax.set_xlabel('Assumed reserved-device standby (kW)');ax.set_ylabel(label)
    axes[0].legend(fontsize=6)
    save('standby_sensitivity','Same public episodes at three predeclared standby assumptions. This is allocated device standby, not an added always-on fleet idle term.')
    fig,axes=plt.subplots(1,3,figsize=(13,4))
    for ax,day in zip(axes,cfg['source_windows']):
        rr=[r for r in seasonal if r['source_window']==day]
        ax.bar(range(len(rr)),[r['mean_carbon_kg_saving_pct'] for r in rr]);ax.set_xticks(range(len(rr)),[r['method'] for r in rr],rotation=60,ha='right');ax.set_title(day);ax.set_ylabel('Carbon reduction (%)');ax.axhline(0,color='black',lw=.7)
    save('seasonal_carbon','Three seasonal dates, not population-level season coverage. Previous-day persistence uses no future actuals at decision time.')
    (out/'figures/captions.json').write_text(json.dumps(captions,indent=2))
    lines=['# Allocated whole-run footprint: development results','',f'{len(rows)} executed simulated reservations; {len(rows)//len(cfg["methods"])} matched-work episodes; all complete one nominal training workload within the configured deadline.','',
      '| Method | Energy reduction % | Modeled water reduction % | Carbon reduction % | Carbon harm episodes |',
      '|---|---:|---:|---:|---:|']
    lines += [f"| {r['method']} | {r['mean_energy_kwh_saving_pct']:.3f} | {r['mean_water_l_saving_pct']:.3f} | {r['mean_carbon_kg_saving_pct']:.3f} | {r['carbon_harm_episodes']}/{r['episodes']} |" for r in summary]
    lines += ['','Percentages are arithmetic means of paired episode percentage changes, not savings summed over a live facility. The joint-budget gate uses forecasts: realized carbon can still worsen. Constant water coefficients make water proportional to energy here; this is a sensitivity demonstration, not evidence of realistic regional water trade-offs.','',
      'Carbon source: NESO Great Britain Carbon Intensity API, CC BY 4.0. Its actual field estimates generation intensity from metered generation. Published Zeus V100 power/epoch-time profiles are transferred to an assumed one-hour workload. PUE 1.10, WUE 1.15 L/IT-kWh and NGCC water intensity are scenario transfers, not verified British facility measurements. Standby power is assumed.','',
      'Each episode models a dedicated device reserved from arrival until completion, then released. This boundary differs from the existing always-on fleet simulator. Do not add this standby energy to those existing results. No synthetic carbon fallback is allowed. Historical API forecasts are preserved but not used because issuance provenance is not verified.','',
      'The methods are deterministic baselines and a finite-candidate constrained optimizer. No first-of-kind novelty, real deployment, final held-out validation, independent-sample confidence interval or journal acceptance claim is made. Existing result directories are unchanged.']
    (out/'REPORT.md').write_text('\n'.join(lines)+'\n')
    manifest.update(completed_runs=len(rows),matched_episodes=len(rows)//len(cfg['methods']),
        artifacts={str(x.relative_to(out)):sha256(x) for x in out.rglob('*') if x.is_file() and x.name!='manifest.json'},
        source_manifests={str(x.relative_to(out)):sha256(x) for x in (out/'sources').glob('*/manifest.json')})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    from audit_lifecycle_study import audit
    audit(out)
    print(json.dumps(summary,indent=2))

if __name__=='__main__':main()
