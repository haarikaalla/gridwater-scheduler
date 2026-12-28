"""Exploratory paired-footprint guard evaluation with licensed public carbon inputs."""
import argparse,csv,gzip,json,math,sys
from dataclasses import asdict
from datetime import date,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from gridwater.comparator_guard import select_guard,historical_radius
from gridwater.lifecycle import select,footprint,causal_carbon_forecast
from gridwater.data import sha256
from gridwater.experiment import write_csv
from capture_carbon_snapshot import capture
from rebuild_checkpoint import latex_table


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);ap.add_argument('--source-root');a=ap.parse_args()
    out=Path(a.output)
    if out.exists():raise ValueError('Use fresh output; never overwrite archived results')
    out.mkdir(parents=True)
    for s in ('tables','figures','sources'):(out/s).mkdir()
    cfg=json.loads(Path('configs/lifecycle_development.json').read_text())
    study={'status':'exploratory public-input simulation; no confirmatory claim',
      'windows':['2025-01-01','2025-04-01','2025-07-01'],'history_days':21,'evaluation_days':7,
      'arrival_hours':[0,6,12,18],'standby_kw':[0,.02,.1],'alpha':.05,'deadline_hours':8,
      'reference':'immediate-capped','water_scope':'fixed published/scenario coefficients; not measured water',
      'protocol':'docs/research/correctness-extension-protocol.md','lifecycle':cfg}
    (out/'config.json').write_text(json.dumps(study,indent=2))
    profiles=[]
    for row in csv.DictReader(Path('results/lifecycle-development-v1/tables/power_profiles.csv').open()):
        profiles.append({k:float(row[k]) for k in ('power_limit','average_power','slowdown')})
    methods=['immediate-nominal','immediate-capped','joint-nominal-budget','point-comparator-guard','box-comparator-guard']
    rows=[]; records=[];coverage=[]
    for day in study['windows']:
        start=day+'T00:00Z';end=(date.fromisoformat(day)+timedelta(days=28)).isoformat()+'T00:00Z'
        offline=Path(a.source_root)/day/'response.json' if a.source_root else None
        try:
            series,meta=capture(start,end,out/'sources'/day,offline_source=offline)
        except Exception as ex:
            (out/'FAILURE.json').write_text(json.dumps({'window':day,'error':str(ex),'type':type(ex).__name__},indent=2))
            raise
        actual=np.array([r['carbon_kg_per_kwh'] for r in series])
        for dd in range(21,28):
            for hour in study['arrival_hours']:
                origin=dd*24+hour
                fc=causal_carbon_forecast(actual,origin,method='damped_persistence')
                radius,cal=historical_radius(actual,origin,horizon_h=8)
                i=origin*2;n=min(16,len(actual)-i)
                box_hit=bool(np.all(np.abs(actual[i:i+n]-fc[i:i+n])<=radius+1e-12))
                coverage.append({'window':day,'day':dd,'arrival_hour':hour,'radius':radius if math.isfinite(radius) else '',
                                 'complete_horizon':n==16,'box_hit':box_hit,'calibration_blocks':cal['calibration_blocks']})
                for standby in study['standby_kw']:
                    base,_=select('immediate-capped',origin,fc,profiles,standby,cfg)
                    base_real=footprint(base,actual,pue=cfg['pue'],wue=cfg['consumptive_wue_l_per_it_kwh'],indirect=cfg['indirect_consumption_l_per_facility_kwh'])
                    for method in methods:
                        diag={}
                        if method.endswith('comparator-guard'):
                            used_radius=radius if method.startswith('box') else 0.
                            chosen,pred,diag=select_guard(origin,fc,profiles,standby,cfg,used_radius)
                        else:
                            chosen,pred=select('joint-budget-capped' if method=='joint-nominal-budget' else method,origin,fc,profiles,standby,cfg)
                        real=footprint(chosen,actual,pue=cfg['pue'],wue=cfg['consumptive_wue_l_per_it_kwh'],indirect=cfg['indirect_consumption_l_per_facility_kwh'])
                        run_id=f'{day}__day-{dd}__hour-{hour}__idle-{standby}__{method}'
                        completed=int(chosen.end_h<=origin+cfg['deadline_hours']+1e-9)
                        rows.append({'run_id':run_id,'window':day,'day':dd,'hour':hour,'standby_kw':standby,'method':method,
                          'completed':completed,'offered':1,**{k:real[k] for k in ('energy_kwh','direct_water_l','indirect_water_l','water_l','carbon_kg','delay_h')},
                          **{k+'_reduction_vs_cap_pct':100*(base_real[k]-real[k])/base_real[k] for k in ('energy_kwh','water_l','carbon_kg')},
                          **{k+'_harm_vs_cap':int(real[k]>base_real[k]+1e-10) for k in ('energy_kwh','water_l','carbon_kg')},
                          'fallback_to_cap':int(chosen==base),'paired_upper_kg':diag.get('paired_upper_kg','')})
                        records.append({'run_id':run_id,'method':method,'source_window':day,'source_sha256':meta['source_sha256'],
                            'reservation':asdict(chosen),'reference':asdict(base),'predicted':pred,'realized':real,
                            'reference_realized':base_real,'radius':radius if math.isfinite(radius) else None,'calibration':cal,'diagnostics':diag})
        print('Completed public window',day,flush=True)
    write_csv(out/'tables/runs.csv',rows);write_csv(out/'tables/coverage.csv',coverage)
    summaries=[]
    for method in methods:
        rr=[r for r in rows if r['method']==method]
        summaries.append({'method':method,'runs':len(rr),'completion_rate':sum(r['completed'] for r in rr)/len(rr),
          **{k:float(np.mean([r[k] for r in rr])) for k in ('energy_kwh_reduction_vs_cap_pct','water_l_reduction_vs_cap_pct','carbon_kg_reduction_vs_cap_pct','delay_h')},
          **{k:sum(r[k] for r in rr) for k in ('energy_kwh_harm_vs_cap','water_l_harm_vs_cap','carbon_kg_harm_vs_cap','fallback_to_cap')}})
    write_csv(out/'tables/summary.csv',summaries);latex_table(out/'tables/summary.tex',summaries)
    strata=[]
    for w in study['windows']:
        for standby in study['standby_kw']:
            for method in methods:
                rr=[r for r in rows if r['window']==w and r['standby_kw']==standby and r['method']==method]
                strata.append({'window':w,'standby_kw':standby,'method':method,'runs':len(rr),'completion_rate':sum(r['completed'] for r in rr)/len(rr),
                  **{k:float(np.mean([r[k] for r in rr])) for k in ('energy_kwh_reduction_vs_cap_pct','water_l_reduction_vs_cap_pct','carbon_kg_reduction_vs_cap_pct','delay_h')}})
    write_csv(out/'tables/stratified.csv',strata)
    with gzip.open(out/'run_records.jsonl.gz','wt') as f:
        for record in records:f.write(json.dumps(record,allow_nan=False)+'\n')
    fig,ax=plt.subplots(figsize=(10,5));x=np.arange(len(methods))
    for offset,key,label in [(-.2,'energy_kwh_reduction_vs_cap_pct','Energy (water proportional)'),(.2,'carbon_kg_reduction_vs_cap_pct','Carbon')]:
        ax.bar(x+offset,[r[key] for r in summaries],.4,label=label)
    ax.axhline(0,color='black',lw=.8);ax.set_xticks(x,[m.replace('-','\n') for m in methods],fontsize=8)
    ax.set_ylabel('Mean paired reduction vs immediate capping (%)');ax.legend(fontsize=8)
    ax.set_title('Public-input development replay: incremental value beyond power capping')
    fig.text(.5,.015,'Simulated; 252 dependent episodes/method; all deadlines checked; negative means an increase.',ha='center',fontsize=8)
    fig.tight_layout(rect=(0,.04,1,1))
    for ext in ('png','svg','pdf'):fig.savefig(out/'figures'/('incremental_footprints.'+ext),dpi=150)
    plt.close(fig)
    lines=['# Comparator guard: public-input development results','',f'{len(rows)} simulations; 252 matched-work episodes × five methods; three public GB windows. No final held-out or facility-measurement claim.','',
      '| Method | Completion | Energy reduction vs cap % | Water reduction vs cap % | Carbon reduction vs cap % | Carbon harm episodes |',
      '|---|---:|---:|---:|---:|---:|']
    for r in summaries:lines.append(f"| {r['method']} | {r['completion_rate']:.1%} | {r['energy_kwh_reduction_vs_cap_pct']:.3f} | {r['water_l_reduction_vs_cap_pct']:.3f} | {r['carbon_kg_reduction_vs_cap_pct']:.3f} | {r['carbon_kg_harm_vs_cap']}/{r['runs']} |")
    full=[r for r in coverage if r['complete_horizon']]
    lines+=['','![Incremental footprints](figures/incremental_footprints.png)','',
      f"Observed eight-hour error-box coverage: {sum(r['box_hit'] for r in full)}/{len(full)} complete horizons. Overlapping episodes are dependent; this is descriptive, not a certified 95% risk bound. Partial end-of-source horizons are excluded only from this coverage denominator, not from scheduling results.",
      '', 'The paired guard uses the same carbon realization for candidate and comparator, bounding their difference directly. Energy and water may not exceed immediate capping. The guarantee is conditional on the supplied box and fixed physical coefficients; no new statistical theorem or algorithmic novelty is claimed.',
      '', 'Water remains proportional to energy because published/scenario coefficients are fixed. Carbon is an official NESO estimate (CC BY 4.0), not a device measurement. Profiles transfer a published GPU/workload power curve; equal nominal work does not establish equal model accuracy. Waiting-device allocation differs from fleet accounting. The box guard can abstain almost entirely; a negative result must be retained.',
      '', 'All CSV rows identify the run, scenario and comparator. Compressed JSONL records preserve selected reservations, paired baselines, predictions, outcomes, error radius and source hashes. Figure values come from summary.csv; SVG/PDF accompany PNG. No episode-level independent confidence interval is claimed.',
      '', 'Rebuild: `python scripts/run_comparator_guard.py --source-root results/comparator-guard-v1/sources --output runs/guard-rebuild`.']
    (out/'REPORT.md').write_text('\n'.join(lines)+'\n')
    sources=[Path(__file__),Path('src/gridwater/comparator_guard.py'),Path('src/gridwater/lifecycle.py'),Path(study['protocol']),Path('results/lifecycle-development-v1/tables/power_profiles.csv')]
    manifest={'status':study['status'],'runs':len(rows),'failures':[], 'source_hashes':{str(p):sha256(p) for p in sources},
      'artifacts':{str(p.relative_to(out)):sha256(p) for p in sorted(out.rglob('*')) if p.is_file() and p!=out/'manifest.json'}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps(summaries,indent=2))


if __name__=='__main__':main()
