"""Generate absolute-unit method tables from per-run lifecycle results."""
import csv,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gridwater.experiment import write_csv
from rebuild_checkpoint import latex_table


def summarize(root):
    root=Path(root);rows=list(csv.DictReader((root/'tables/main_results.csv').open()))
    out=[]
    for method in dict.fromkeys(r['method'] for r in rows):
        rr=[r for r in rows if r['method']==method]
        out.append({'method':method,'episodes':len(rr),'completion_rate':sum(int(r['completed']) for r in rr)/sum(int(r['offered']) for r in rr),
          **{'mean_'+k:sum(float(r[k]) for r in rr)/len(rr) for k in ['energy_kwh','direct_water_l','indirect_water_l','water_l','carbon_kg','delay_h','completion_h']}})
    write_csv(root/'tables/absolute_footprints.csv',out);latex_table(root/'tables/absolute_footprints.tex',out)
    return out

if __name__=='__main__':summarize(sys.argv[1])
