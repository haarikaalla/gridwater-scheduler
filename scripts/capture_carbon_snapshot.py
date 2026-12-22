"""Capture a read-only public carbon snapshot. Never writes to a scheduler."""
import argparse,hashlib,json,sys,urllib.request
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gridwater.carbon_feed import normalize,utc


def capture(start,end,destination,offline_source=None):
    destination=Path(destination)
    if destination.exists():raise ValueError('Never overwrite a source snapshot')
    begin,finish=utc(start),utc(end)
    url='https://api.carbonintensity.org.uk/intensity/'+begin.strftime('%Y-%m-%dT%H:%MZ')+'/'+finish.strftime('%Y-%m-%dT%H:%MZ')
    if offline_source is None:
        request=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'GridWater-research/1.0'})
        with urllib.request.urlopen(request,timeout=60) as response:raw=response.read()
    else:raw=Path(offline_source).read_bytes()
    records=normalize(json.loads(raw),start,end)
    destination.mkdir(parents=True)
    (destination/'response.json').write_bytes(raw)
    manifest={'source_url':url,'source':'NESO Carbon Intensity API, Great Britain',
      'licence':'CC BY 4.0','licence_source':'https://api.carbonintensity.org.uk/',
      'requested_start':start,'requested_end':end,'retrieved_utc':datetime.now(timezone.utc).isoformat(),
      'retrieval_mode':'network' if offline_source is None else 'archived bytes',
      'source_sha256':hashlib.sha256(raw).hexdigest(),'intervals':len(records),
      'scope':'grid generation carbon estimate; not device or facility measurement',
      'forecast_issuance_verified':False}
    (destination/'manifest.json').write_text(json.dumps(manifest,indent=2))
    (destination/'normalized.json').write_text(json.dumps(records,indent=2))
    return records,manifest

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--start',required=True);p.add_argument('--end',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    records,manifest=capture(a.start,a.end,a.output);print(json.dumps(manifest,indent=2))
