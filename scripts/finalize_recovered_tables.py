"""Finalize surviving real-run tables without rerunning or inventing missing records."""
import csv,json,shutil
from pathlib import Path
from run_reliable_study import _render_figures,_write_report
from gridwater.data import sha256


def read(path):
    def value(v):
        if v in ('True','False'):return v=='True'
        if v=='':return None
        try:return int(v)
        except ValueError:
            try:return float(v)
            except ValueError:return v
    return [{k:value(v) for k,v in r.items()} for r in csv.DictReader(path.open())]


def main():
    root=Path('results/reliable-study-v2-corrected');tables=root/'tables'
    if (root/'manifest.json').exists():raise ValueError('Do not overwrite finalized evidence')
    source=Path('results/reliable-study-v1/tables/scalability.csv')
    shutil.copyfile(source,tables/'scalability.csv')
    names=['forecast_summary','fleet_summary','statistical_tests','terminal_water_ablation','runtime_uncertainty','lifecycle_summary','lifecycle_wue_tradeoff','scalability']
    values=[read(tables/(name+'.csv')) for name in names]
    _render_figures(root,values[0],values[1],values[3],values[4],values[5],values[6],values[7])
    _write_report(root,*values,None)
    p=root/'REPORT.md';s=p.read_text();s=s.replace('# GridWater Corrected Reliability Benchmark v2','# Corrected reliability tables — recovered checkpoint')
    notice='''\n**Recovery limitation:** execution was interrupted/restored during workspace restarts. The saved per-stage tables below are real recorded outputs; the final raw hourly/placement archive is unavailable. This archive supports table-level checks only, not a fresh raw-record accounting audit. No experiments were rerun to produce this report. Scalability values and the scaling plot reuse the preserved v1 archive, not new timings. See manifest.json for provenance.\n'''
    s=s.replace('\n\n','\n'+notice+'\n',1);p.write_text(s)
    m={'status':'recovered actual per-stage tables; incomplete raw provenance; exploratory only',
       'raw_records_available':False,'original_run_manifest_available':False,
       'failed_or_interrupted_attempts':['Environment restart interrupted the original finalization; a later completed recovery execution was not retained by the restored filesystem checkpoint.'],
       'scalability_source':str(source),'scalability_source_sha256':sha256(source),
       'finalizer_sha256':sha256(__file__),
       'artifacts':{str(p.relative_to(root)):sha256(p) for p in sorted(root.rglob('*')) if p.is_file() and p.name!='manifest.json'}}
    (root/'manifest.json').write_text(json.dumps(m,indent=2))
    print('Finalized surviving tables; no simulation rerun; raw audit explicitly unavailable.')


if __name__=='__main__':main()
