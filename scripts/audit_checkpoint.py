"""Audit recorded outputs without rerunning or tuning any experiment."""
import csv
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gridwater.data import sha256


def audit(out):
    out=Path(out)
    for filename in ['manifest.json','supplement-manifest.json']:
        m=json.loads((out/filename).read_text())
        for name,digest in m['artifact_hashes'].items():
            if sha256(out/name)!=digest:raise ValueError('Artifact checksum changed: '+name)
    records=[]
    with tarfile.open(out/'run-records.tar.gz','r:gz') as archive:
        for member in archive:
            with gzip.open(archive.extractfile(member),'rt') as f:records.append(json.load(f))
    with gzip.open(out/'supplement-run-records.json.gz','rt') as f:records+=json.load(f)
    seen=set()
    for result in records:
        run=result['run_id']
        if run in seen:raise ValueError('Duplicate run ID')
        seen.add(run);s=result['summary'];hourly=result['hourly']
        for key in ['it_kwh','facility_kwh','direct_water_l','indirect_water_l','energy_cost','carbon_kg']:
            if abs(sum(x[key] for x in hourly)-s[key])>1e-7:raise ValueError(run+': accounting mismatch '+key)
        if abs(s['direct_water_l']+s['indirect_water_l']-s['total_water_l'])>1e-7:raise ValueError('Water double counting')
        if s['completed']+len(result['unserved_jobs'])!=s['offered']:raise ValueError('Hidden unserved jobs')
        if s['completed']!=len(result['placements']):raise ValueError('Completed count mismatch')
        if any(p['end']>p['deadline'] for p in result['placements']):raise ValueError('Deadline-invalid placement')
    table=list(csv.DictReader((out/'tables/main_results.csv').open()))
    lookup={r['run_id']:r for r in records}
    for row in table:
        actual=lookup[row['run_id']]['summary']
        for k in ['completed','offered','total_energy_kwh','total_water_l','joint_day_violation_rate']:
            if abs(float(row[k])-actual[k])>1e-7:raise ValueError('Summary mismatch')
    for row in csv.DictReader((out/'tables/matched_service.csv').open()):
        r=lookup[row['run_id']];ref=lookup[row['reference_run_id']]
        same={p['job_id'] for p in r['placements']}=={p['job_id'] for p in ref['placements']}
        if same!=(row['same_completed_jobs']=='True'):raise ValueError('False matched-service claim')
        if not same and (row['energy_difference_kwh'] or row['water_difference_l']):raise ValueError('Unmatched savings comparison')
    count={ext:len(list((out/'figures').glob('*.'+ext))) for ext in ['png','pdf','svg']}
    if len(set(count.values()))!=1:raise ValueError('Missing figure format')
    print(json.dumps({'audited_runs':len(records),'main_table_rows':len(table),'figure_formats':count,
                      'accounting':'passed','matched_service_guard':'passed','artifact_checksums':'passed'},indent=2))


if __name__=='__main__':audit(sys.argv[1])
