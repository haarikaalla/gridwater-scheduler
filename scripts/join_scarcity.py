"""Unique point-in-catchment join to the official Aqueduct 4.0 download.

Station points are hypothetical facility proxies, not real facility locations.
No country averages, nearest-basin fallback, or missing-score substitution.
"""
import csv
import json
import sys
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gridwater.data import sha256
from gridwater.research import scarcity_budget


def join(raw, output):
    import pyogrio
    from shapely.geometry import Point
    raw, output = Path(raw), Path(output)
    archive = raw/'aqueduct4.zip'
    expected = json.loads((raw/'aqueduct-source.json').read_text())['sha256']
    if sha256(archive) != expected:
        raise ValueError('Aqueduct checksum changed')
    target = raw/'aqueduct'
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if '.gdb/' not in name:
                continue
            destination = (target/name).resolve()
            if not destination.is_relative_to(target.resolve()):
                raise ValueError('Unsafe archive path')
            z.extract(name, target)
    gdb = next(target.rglob('*.gdb'))
    if pyogrio.read_info(gdb, layer='baseline_annual')['crs'] != 'EPSG:4326':
        raise ValueError('Unexpected coordinate reference system')
    rows=[]
    for name in ['ciso','erco','isne']:
        weather=raw/f'weather_{name}.csv'
        with weather.open() as f:
            station=next(csv.DictReader(f))
        x,y=float(station['LONGITUDE']),float(station['LATITUDE'])
        frame=pyogrio.read_dataframe(gdb,layer='baseline_annual',
              bbox=(x-.001,y-.001,x+.001,y+.001),columns=['pfaf_id','bws_raw','bws_score','bws_cat'])
        selected=frame[frame.geometry.covers(Point(x,y))]
        if len(selected)!=1:
            raise ValueError(f'{name}: expected one covering watershed, found {len(selected)}')
        record=selected.iloc[0]
        score=float(record.bws_score)
        budget=scarcity_budget(10,score)
        rows.append({'region':name.upper()+'-proxy','latitude':y,'longitude':x,
            'coordinate_source':station['NAME'],'coordinate_status':'published weather station; assumed facility proxy',
            'pfaf_id':int(record.pfaf_id),'bws_raw':float(record.bws_raw),
            'bws_score':score,'bws_category':int(record.bws_cat),
            'reference_budget_l_per_day':10,'fixed_budget_l_per_day':10,
            'reciprocal_budget_l_per_day':budget,'linear_budget_l_per_day':scarcity_budget(10,score,'linear'),
            'budget_status':'derived from assumed reference allocation, not water availability',
            'aqueduct_sha256':expected,'coordinate_file_sha256':sha256(weather),
            'source':'https://www.wri.org/data/aqueduct-global-maps-40-data',
            'licence':'CC-BY-4.0','attribution':'WRI Aqueduct 4.0; Kuzma et al. 2023; accessed 2026-12-17'})
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    return rows


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--raw',default='data/raw')
    p.add_argument('--output',default='results/checkpoint/tables/watershed_join.csv')
    a=p.parse_args();join(a.raw,a.output)
