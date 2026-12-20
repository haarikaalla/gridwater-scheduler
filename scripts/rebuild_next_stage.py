"""One-command rebuild of the 119-run exploratory stage from pinned inputs."""
import argparse,json,subprocess,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from gridwater.data import download,sha256,load_scenario


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--output',required=True);a=ap.parse_args()
    out=Path(a.output).resolve()
    if out.exists():raise ValueError('Choose a fresh output root')
    raw=ROOT/'data/raw';raw.mkdir(parents=True,exist_ok=True)
    records=json.loads((ROOT/'evidence/downloads.json').read_text())
    needed={'eia_2024_h1.csv','weather_ciso.csv','weather_erco.csv','weather_isne.csv','pai_task_table.tar.gz','zeus-summary_power_v100.csv'}
    for r in records:
        if r['file'] not in needed:continue
        p=raw/r['file']
        if not p.exists():download(r['url'],p,r['sha256'])
        if sha256(p)!=r['sha256']:raise ValueError('Input checksum mismatch: '+r['file'])
    scenario=ROOT/'data/processed/development'
    if not scenario.exists():
        (raw/'sources.json').write_text(json.dumps({'sources':[r for r in records if r['file'] in needed-{'zeus-summary_power_v100.csv'}],'errors':[]},indent=2))
        subprocess.run([sys.executable,'scripts/prepare_public_data.py','--output',str(scenario),'--date','2024-01-02T00:00:00','--days','100','--calibration-days','80'],cwd=ROOT,check=True)
    _,_,_,meta=load_scenario(scenario)
    if (meta['start'],meta['stop'],meta['train_end'],meta['calibration_end'])!=(2304,2400,480,1920) or meta['provenance']['environment_period_start_utc']!='2024-01-02T00:00:00':
        raise ValueError('Unexpected cached development scenario')
    out.mkdir(parents=True)
    first,second,analysis=[out/n for n in ['constraint-development','extended-development','analysis']]
    subprocess.run([sys.executable,'scripts/rebuild_constraint_study.py','--output',str(first)],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'scripts/rebuild_extended_study.py','--output',str(second)],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'scripts/finalize_development_evidence.py','--constraint',str(first),'--extended',str(second),'--output',str(analysis)],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],cwd=ROOT,check=True,
                   env=__import__('os').environ|{'PYTHONPATH':str(ROOT/'src')})

if __name__=='__main__':main()
