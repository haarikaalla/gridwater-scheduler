"""Recompute evidence from archived records, not just summary checksums."""
import argparse,csv,gzip,json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from gridwater.data import sha256
from gridwater.carbon_feed import normalize
from gridwater.lifecycle import Reservation,footprint,causal_carbon_forecast
from gridwater.comparator_guard import energy_vector,paired_carbon_upper


def close(a,b):
    if not math.isclose(float(a),float(b),rel_tol=1e-8,abs_tol=1e-8):raise ValueError(f'Accounting mismatch: {a} vs {b}')


def check_manifest(root):
    m=json.loads((root/'manifest.json').read_text())
    for name,digest in m['artifacts'].items():
        if sha256(root/name)!=digest:raise ValueError('Artifact mismatch: '+name)
    return m


def audit_guard(root):
    check_manifest(root)
    cfg=json.loads((root/'config.json').read_text())['lifecycle']
    series={}
    for folder in sorted((root/'sources').iterdir()):
        m=json.loads((folder/'manifest.json').read_text())
        if sha256(folder/'response.json')!=m['source_sha256']:raise ValueError('Carbon source mismatch')
        rows=normalize(json.loads((folder/'response.json').read_text()),m['requested_start'],m['requested_end'])
        series[folder.name]=np.array([r['carbon_kg_per_kwh'] for r in rows])
    tab={r['run_id']:r for r in csv.DictReader((root/'tables/runs.csv').open())}
    seen=set()
    with gzip.open(root/'run_records.jsonl.gz','rt') as f:
        for line in f:
            r=json.loads(line);run_id=r['run_id']
            if run_id in seen:raise ValueError('Duplicate run')
            seen.add(run_id);actual=series[r['source_window']]
            chosen,base=Reservation(**r['reservation']),Reservation(**r['reference'])
            if chosen.end_h>chosen.arrival_h+cfg['deadline_hours']+1e-9:raise ValueError('Deadline failure')
            vals=[]
            for reservation,key in [(chosen,'realized'),(base,'reference_realized')]:
                v=footprint(reservation,actual,pue=cfg['pue'],wue=cfg['consumptive_wue_l_per_it_kwh'],indirect=cfg['indirect_consumption_l_per_facility_kwh'])
                for k in ('energy_kwh','water_l','carbon_kg','direct_water_l','indirect_water_l','delay_h'):close(v[k],r[key][k])
                vals.append(v)
            for k in ('energy_kwh','water_l','carbon_kg'):
                close(tab[run_id][k],vals[0][k])
                close(tab[run_id][k+'_reduction_vs_cap_pct'],100*(vals[1][k]-vals[0][k])/vals[1][k])
            if r['method'].endswith('comparator-guard'):
                for k in ('energy_kwh','water_l'):
                    if vals[0][k]>vals[1][k]+1e-10:raise ValueError('Comparator budget exceeded')
                radius=0 if r['method'].startswith('point') else r['radius']
                if radius is None:
                    if chosen!=base:raise ValueError('Missing calibration did not fall back')
                else:
                    fc=causal_carbon_forecast(actual,chosen.arrival_h,method='damped_persistence')
                    diff=energy_vector(chosen,len(actual),cfg['pue'])-energy_vector(base,len(actual),cfg['pue'])
                    bound=paired_carbon_upper(diff,fc,radius)
                    close(bound,r['diagnostics']['paired_upper_kg'])
                    if bound>1e-10:raise ValueError('Paired robust bound exceeded')
    if seen!=set(tab):raise ValueError('Run/table mismatch')
    print(f'PASS: {len(seen)} public-input records; source bytes, footprints, deadlines and comparator guards')


def audit_reliability(root):
    check_manifest(root)
    tables={r['run_id']:r for r in csv.DictReader((root/'tables/fleet_runs.csv').open())}
    seen=set();runtime=0
    with gzip.open(root/'run_records.jsonl.gz','rt') as handle:
        for line in handle:
            record=json.loads(line);res=record['result'];sm=res['summary'];hr=res['hourly']
            if record['run_id'] in seen:raise ValueError('Duplicate run ID')
            seen.add(record['run_id'])
            for k in ('facility_kwh','direct_water_l','indirect_water_l','carbon_kg'):close(sm[k],sum(h[k] for h in hr))
            close(sm['total_energy_kwh'],sum(h['facility_kwh'] for h in hr)+sm['network_energy_kwh'])
            close(sm['total_water_l'],sum(h['direct_water_l']+h['indirect_water_l'] for h in hr))
            close(sm['completed'],sum(p['finished_in_window'] for p in res['placements']))
            if any(p['deadline_met']!=(p['end']<=p['deadline']) for p in res['placements']):raise ValueError('Deadline accounting mismatch')
            days={}
            for h in hr:
                day=h['slot']//24;days[day]=days.get(day,False) or h['grid_excess_kw']>1e-7 or h['water_budget_excess_l']>1e-7
            close(sm['joint_day_violation_rate'],sum(days.values())/len(days))
            if record['run_id'].startswith('fleet'):
                row=tables[record['run_id']]
                close(row['energy_kwh'],sm['total_energy_kwh']);close(row['completed'],sm['completed'])
                close(row['joint_day_violation_rate'],sm['joint_day_violation_rate'])
                flags=record['coverage']['block_events'];close(row['block_coverage'],sum(flags)/len(flags))
            else:
                runtime+=1;meta=record['calibration']
                if not meta['latest_observed_at']<meta['cutoff']:raise ValueError('Runtime calibration leakage')
                history=record['historical_records']
                if any(r['observed_at']>=meta['cutoff'] for r in history):raise ValueError('Test jobs in history')
                if meta['calibration_count']!=len(history):raise ValueError('Runtime history count mismatch')
    if set(tables)!={r for r in seen if r.startswith('fleet')}:raise ValueError('Missing fleet records')
    print(f'PASS: {len(tables)} fleet and {runtime} runtime records; hourly accounting, deadlines, daily events and disjoint runtime history')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--guard');ap.add_argument('--reliability');args=ap.parse_args()
    if args.guard:audit_guard(Path(args.guard))
    if args.reliability:audit_reliability(Path(args.reliability))
