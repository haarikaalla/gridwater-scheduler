"""Audit source bytes, temporal causality, matched work and footprint accounting."""
import argparse,csv,json,math,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from gridwater.carbon_feed import normalize
from gridwater.lifecycle import Reservation,footprint,causal_day_forecast,select
from gridwater.data import sha256


def audit(root):
    root=Path(root);manifest=json.loads((root/'manifest.json').read_text());cfg=json.loads((root/'config.json').read_text())
    for group in ['artifacts','source_manifests']:
        for p,h in manifest[group].items():
            if sha256(root/p)!=h:raise ValueError('Artifact hash mismatch: '+p)
    profiles=list(csv.DictReader((root/'tables/power_profiles.csv').open()))
    for p in profiles:
        for key in ['power_limit','average_power','slowdown']:p[key]=float(p[key])
    sources={}
    for day in cfg['source_windows']:
        src=root/'sources'/day;m=json.loads((src/'manifest.json').read_text())
        if sha256(src/'response.json')!=m['source_sha256']:raise ValueError('Carbon source mismatch')
        records=normalize(json.loads((src/'response.json').read_text()),m['requested_start'],m['requested_end'])
        sources[day]=np.array([r['carbon_kg_per_kwh'] for r in records])
    rows={r['run_id']:r for r in csv.DictReader((root/'tables/main_results.csv').open())}
    records=[json.loads(line) for line in (root/'run_records.jsonl').read_text().splitlines()]
    expected=len(cfg['source_windows'])*len(cfg['arrivals_hours_second_day'])*len(cfg['standby_kw'])*len(cfg['methods'])
    assert len(rows)==len(records)==manifest['completed_runs']==expected
    def equal(a,b):assert math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-10),(a,b)
    for record in records:
        row=rows[record['run_id']];r=Reservation(**record['reservation']);truth=sources[row['source_window']]
        assert row['completed']=='1' and row['offered']=='1'
        assert r.end_h-r.arrival_h<=cfg['deadline_hours']+1e-9
        profile=next(p for p in profiles if str(int(p['power_limit']))+'W'==r.mode)
        equal((r.end_h-r.start_h)/profile['slowdown'],cfg['nominal_training_hours'])
        equal(r.active_kw,profile['average_power']/1000)
        outcome=footprint(r,truth,pue=cfg['pue'],wue=cfg['consumptive_wue_l_per_it_kwh'],indirect=cfg['indirect_consumption_l_per_facility_kwh'])
        for k in ['energy_kwh','carbon_kg','water_l','direct_water_l','indirect_water_l']:
            equal(outcome[k],record['realized'][k]);equal(outcome[k],row[k])
        forecast=causal_day_forecast(truth,r.arrival_h)
        replay,predicted=select(row['method'],r.arrival_h,forecast,profiles,r.standby_kw,cfg)
        assert replay==r
        # Poison all unseen observations; the forecast/decision must remain identical.
        poisoned=truth.copy();poisoned[round(r.arrival_h/.5):]=10000
        replay2,_=select(row['method'],r.arrival_h,causal_day_forecast(poisoned,r.arrival_h),profiles,r.standby_kw,cfg)
        assert replay2==r
        if row['method']=='joint-budget-capped':
            _,baseline=select('immediate-nominal',r.arrival_h,forecast,profiles,r.standby_kw,cfg)
            assert all(predicted[k]<=baseline[k]+1e-12 for k in ['energy_kwh','water_l','carbon_kg'])
        equal(outcome['water_l'],outcome['direct_water_l']+outcome['indirect_water_l'])
    print(f'PASS: {len(records)} runs, source hashes, matched work, deadlines, causal decisions and accounting')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('root');a=p.parse_args();audit(a.root)
