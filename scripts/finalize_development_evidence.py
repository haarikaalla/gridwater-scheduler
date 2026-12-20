"""Audit actual runs, derive descriptive paired statistics, and pack raw records."""
import argparse,csv,hashlib,itertools,json,shutil,sys,tarfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
import numpy as np
from gridwater.experiment import write_csv
from gridwater.data import sha256
from audit_development_study import audit
from rebuild_checkpoint import latex_table


def paired(a,b):
    d=np.array(b)-np.array(a);rng=np.random.default_rng(2026)
    means=d[rng.integers(0,len(d),(10000,len(d)))].mean(axis=1)
    observed=abs(d.mean());null=[abs(np.mean(d*np.array(sign))) for sign in itertools.product([-1,1],repeat=len(d))]
    return {'n_pairs':len(d),'mean_difference':float(d.mean()),
            'bootstrap_low':float(np.quantile(means,.025)),'bootstrap_high':float(np.quantile(means,.975)),
            'paired_dz':float(d.mean()/d.std(ddof=1)) if d.std(ddof=1)>0 else None,
            'exact_signflip_p':float(np.mean(np.array(null)>=observed-1e-12))}


def finalize(first,second,out):
    first,second,out=map(Path,[first,second,out])
    if out.exists():raise ValueError('Use a fresh analysis output')
    for p in [out,out/'tables',out/'figures']:p.mkdir()
    roots=[first,second];groups=[audit(r) for r in roots];rows=groups[0];extended=groups[1]
    stats=[]
    for metric in ['completion_rate','joint_day_violation_rate']:
        a=[float(next(r[metric] for r in rows if r['case']=='large-synthetic-'+str(s) and r['stress']=='base' and r['method']=='variable-joint')) for s in [30,31,32]]
        b=[float(next(r[metric] for r in rows if r['case']=='large-synthetic-'+str(s) and r['stress']=='base' and r['method']=='constraint-joint')) for s in [30,31,32]]
        stats.append({'comparison':'constraint-joint minus variable-joint','metric':metric,**paired(a,b)})
    order=sorted(range(len(stats)),key=lambda i:stats[i]['exact_signflip_p']);prev=0
    for rank,i in enumerate(order):
        prev=max(prev,min(1,(len(stats)-rank)*stats[i]['exact_signflip_p']));stats[i]['holm_p']=prev
    write_csv(out/'tables/statistical_tests.csv',stats);latex_table(out/'tables/statistical_tests.tex',stats)
    matched=[]
    for group in ['comparators','ablation']:
        subset=[r for r in extended if r['group']==group];ref='deterministic' if group=='comparators' else 'full'
        for b in subset:
            a=next(r for r in subset if r['case']==b['case'] and r['method']==ref)
            if b['method']==ref:continue
            same=a['completed_ids_sha256']==b['completed_ids_sha256'] and int(a['completed'])>0
            matched.append({'reference':a['run_id'],'candidate':b['run_id'],'same_completed_job_set':same,
                            'reference_completion_rate':a['completion_rate'],'candidate_completion_rate':b['completion_rate'],
                            'energy_difference_kwh':float(b['total_energy_kwh'])-float(a['total_energy_kwh']) if same else None,
                            'water_difference_l':float(b['total_water_l'])-float(a['total_water_l']) if same else None})
    write_csv(out/'tables/matched_service.csv',matched)
    runtimes=[{k:r[k] for k in ['run_id','offered','completed','solver_seconds','solver_failures','coordination_messages']} for group in groups for r in group]
    write_csv(out/'tables/runtimes.csv',runtimes)
    parity=[]
    for a in extended:
        if a['group']!='scaling' or a['method']!='cooperative':continue
        b=next(r for r in extended if r['group']=='scaling' and r['case']==a['case'] and r['method']=='streaming-cooperative')
        same=a['completed_ids_sha256']==b['completed_ids_sha256']
        parity.append({'case':a['case'],'offered':a['offered'],'regions':a['regions'],'same_completed_job_set':same,
          'dense_seconds':a['solver_seconds'],'streaming_seconds':b['solver_seconds'],
          'runtime_ratio_dense_over_streaming':float(a['solver_seconds'])/float(b['solver_seconds']),
          'energy_difference_kwh':float(b['total_energy_kwh'])-float(a['total_energy_kwh']),
          'peak_live_candidates':b['peak_live_candidates']})
    write_csv(out/'tables/scaling_parity.csv',parity)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    coverage=list(csv.DictReader((first/'tables/coverage.csv').open()))
    base=[r for r in coverage if r['run_id'].startswith('small-') or r['run_id'].startswith('public-small')]
    plt.figure(figsize=(11,4));plt.bar([r['run_id'].replace('__base__','\n') for r in base],[float(r['coverage']) for r in base]);plt.axhline(.95,color='red',linestyle='--',label='Nominal 0.95')
    plt.xticks(rotation=75,ha='right',fontsize=7);plt.ylabel('Observed block coverage');plt.legend();plt.tight_layout()
    for ext in ['png','svg','pdf']:plt.savefig(out/'figures'/('calibration_coverage.'+ext),dpi=180)
    plt.close()
    regional=[]
    for root in roots:
        for p in (root/'records').glob('*.json.gz'):
            import gzip
            with gzip.open(p,'rt') as f:r=json.load(f)
            for region,kwh in r['summary']['regional_facility_kwh'].items():
                regional.append({'run_id':r['run_id'],'region':region,'facility_kwh':kwh,
                                 'completed':r['summary']['completed'],'offered':r['summary']['offered']})
    write_csv(out/'tables/regional_energy.csv',regional)
    selected=[r for r in regional if r['run_id'].startswith('public-small__base__')]
    names=list(dict.fromkeys(r['region'] for r in selected));x=np.arange(len(names));plt.figure(figsize=(8,4))
    for i,method in enumerate(['deterministic','variable-joint','constraint-joint']):
        plt.bar(x+(i-1)*.25,[next(r['facility_kwh'] for r in selected if r['region']==n and r['run_id'].endswith('__'+method)) for n in names],.25,label=method)
    plt.xticks(x,names);plt.ylabel('Facility energy (kWh)');plt.legend();plt.tight_layout()
    for ext in ['png','svg','pdf']:plt.savefig(out/'figures'/('regional_energy.'+ext),dpi=180)
    plt.close()
    (out/'figures/captions.json').write_text(json.dumps([
      {'figure':'calibration_coverage','source':str(first/'tables/coverage.csv'),'caption':'Four nonoverlapping blocks per case; transformed and variable-wise events differ. Descriptive coverage is not a rolling safety guarantee. Point-policy rows show reference joint calibration.'},
      {'figure':'regional_energy','source':'tables/regional_energy.csv','caption':'Small public replay: deterministic and combined-load methods complete 48/48; original joint completes 0/48. Idle energy remains counted.'}],indent=2))
    # Preserve exact per-record bytes inside a compact archive. No raw input data is bundled.
    for root in roots:
        manifest=json.loads((root/'manifest.json').read_text())
        with tarfile.open(root/'records.tar.gz','w:gz') as archive:
            for p in sorted((root/'records').glob('*.json.gz')):archive.add(p,arcname='records/'+p.name)
        with tarfile.open(root/'records.tar.gz') as archive:
            for p in (root/'records').glob('*.json.gz'):
                assert archive.extractfile('records/'+p.name).read()==p.read_bytes()
        manifest['artifacts']['records.tar.gz']=sha256(root/'records.tar.gz')
        manifest['raw_record_storage']='records.tar.gz; original per-record hashes retained'
        (root/'manifest.json').write_text(json.dumps(manifest,indent=2))
        shutil.rmtree(root/'records')
        audit(root)
    manifest={'status':'post-run exploratory analysis; not confirmatory','input_manifest_hashes':{str(r):sha256(r/'manifest.json') for r in roots},
        'script_sha256':sha256(__file__),'simulation_runs':sum(map(len,groups)),
        'inference_caveat':'Only three paired synthetic seeds. Bootstrap intervals and sign-flip tests are descriptive; no independent public seed replication or confirmatory claim.',
        'artifacts':{str(p.relative_to(out)):sha256(p) for p in out.rglob('*') if p.is_file()}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps({'runs':manifest['simulation_runs'],'paired_statistics':stats,'scaling':parity},indent=2))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--constraint',default='results/constraint-development-v1');ap.add_argument('--extended',default='results/extended-development-v1');ap.add_argument('--output',required=True);a=ap.parse_args();finalize(a.constraint,a.extended,a.output)
