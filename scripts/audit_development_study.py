"""Verify archived experiment integrity and independently recompute main totals."""
import argparse,csv,gzip,hashlib,io,json,math,tarfile
from pathlib import Path


def audit(root):
    root=Path(root);manifest=json.loads((root/'manifest.json').read_text())
    archive=tarfile.open(root/'records.tar.gz') if (root/'records.tar.gz').exists() else None
    def read(path):
        if (root/path).exists():return (root/path).read_bytes()
        if archive is not None and path.startswith('records/'):
            return archive.extractfile(path).read()
        raise FileNotFoundError(path)
    for path,digest in manifest['artifacts'].items():
        assert hashlib.sha256(read(path)).hexdigest()==digest,('Hash mismatch',path)
    rows=list(csv.DictReader((root/'tables/main_results.csv').open()))
    assert len(rows)==manifest['completed_runs']
    assert len({r['run_id'] for r in rows})==len(rows)
    def close(a,b):assert math.isclose(float(a),float(b),rel_tol=1e-9,abs_tol=1e-8),(a,b)
    for row in rows:
        result=json.loads(gzip.decompress(read('records/'+row['run_id']+'.json.gz')))
        sm=result['summary'];hourly=result['hourly'];placed=result['placements']
        assert len(placed)==sm['completed']==int(row['completed'])
        assert len(result['unserved_jobs'])+len(placed)==sm['offered']==int(row['offered'])
        ids=[p['job_id'] for p in placed]
        assert len(ids)==len(set(ids)) and not set(ids)&set(result['unserved_jobs'])
        assert all(p['release']<=p['start']<p['end']<=p['deadline'] for p in placed)
        close(sum(h['facility_kwh'] for h in hourly)+sm['network_energy_kwh'],row['total_energy_kwh'])
        close(sum(h['direct_water_l']+h['indirect_water_l'] for h in hourly),row['total_water_l'])
        close(len(placed)/sm['offered'],row['completion_rate'])
        events={}
        for h in hourly:
            d=h['slot']//24
            events[d]=events.get(d,False) or h['grid_excess_kw']>1e-7 or h['water_budget_excess_l']>1e-7
            assert h['gpu_used']<=h['gpu_capacity']+1e-7
        close(sum(events.values())/len(events),row['joint_day_violation_rate'])
        assert hashlib.sha256('\n'.join(sorted(ids)).encode()).hexdigest()==row['completed_ids_sha256']
    if archive:archive.close()
    print(f'{root}: {len(rows)} raw runs and artifact hashes verified')
    return rows

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('roots',nargs='+');a=ap.parse_args()
    for root in a.roots:audit(root)
