"""One command to download pinned inputs, prepare data and run the checkpoint.

Install requirements-research.lock first. Large raw downloads stay outside Git.
This command runs exploratory development only; it does not run final held-out tests.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from gridwater.data import download,sha256


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',default='results/checkpoint-rebuild')
    p.add_argument('--verify-inputs-only',action='store_true');a=p.parse_args()
    raw=ROOT/'data/raw';raw.mkdir(parents=True,exist_ok=True)
    records=json.loads((ROOT/'evidence/downloads.json').read_text())
    for r in records:
        dest=raw/r['file']
        if dest.exists():
            if sha256(dest)!=r['sha256']:raise ValueError('Cached input hash mismatch: '+r['file'])
        elif a.verify_inputs_only:raise FileNotFoundError(dest)
        else:download(r['url'],dest,r['sha256'])
    if a.verify_inputs_only:
        print('All pinned input hashes verified');return
    if (ROOT/a.output).exists():raise ValueError('Use a fresh output directory')
    public=[r for r in records if r['file'] in ['eia_2024_h1.csv','weather_ciso.csv','weather_erco.csv','weather_isne.csv','pai_task_table.tar.gz']]
    (raw/'sources.json').write_text(json.dumps({'sources':public,'errors':[]},indent=2))
    aq=next(r for r in records if r['file']=='aqueduct4.zip')
    (raw/'aqueduct-source.json').write_text(json.dumps(aq,indent=2))
    scenario=ROOT/'data/processed/development'
    if not scenario.exists():
        subprocess.run([sys.executable,'scripts/prepare_public_data.py','--output',str(scenario),
            '--date','2024-01-02T00:00:00','--days','100','--calibration-days','80'],cwd=ROOT,check=True)
    else:
        from gridwater.data import load_scenario
        _,_,_,meta=load_scenario(scenario)
        if (meta['start'],meta['stop'],meta['train_end'],meta['calibration_end'])!=(2304,2400,480,1920):
            raise ValueError('Cached scenario has a different development split')
        if meta['provenance']['environment_period_start_utc']!='2024-01-02T00:00:00':
            raise ValueError('Cached scenario has a different date')
    subprocess.run([sys.executable,'scripts/rebuild_checkpoint.py','--output',a.output],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'scripts/finish_checkpoint.py','--output',a.output],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'scripts/audit_checkpoint.py',a.output],cwd=ROOT,check=True)


if __name__=='__main__':main()
