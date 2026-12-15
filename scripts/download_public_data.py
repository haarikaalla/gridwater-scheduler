"""Download fixed public releases. Does not redistribute third-party data in Git."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gridwater.data import download
import json
from concurrent.futures import ThreadPoolExecutor

ROOT=Path(__file__).resolve().parents[1]/'data/raw'
SOURCES=[
 ('eia_2024_h1.csv','https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_2024_Jan_Jun.csv',None,'EIA public-domain data; attribution required'),
 ('weather_ciso.csv','https://noaa-global-hourly-pds.s3.amazonaws.com/2024/72494023234.csv',None,'NOAA public data; source metadata retained'),
 ('weather_erco.csv','https://noaa-global-hourly-pds.s3.amazonaws.com/2024/72243012960.csv',None,'NOAA public data; source metadata retained'),
 ('weather_isne.csv','https://noaa-global-hourly-pds.s3.amazonaws.com/2024/72509014739.csv',None,'NOAA public data; source metadata retained'),
 ('pai_task_table.tar.gz','https://aliopentrace.oss-cn-beijing.aliyuncs.com/v2020GPUTraces/pai_task_table.tar.gz','cd1d6dc3215d2a8607ccf6b6dd952b5db776df86926c73259fea7c1499ac40e5','Alibaba GPU2020 CC BY 4.0'),
]

def fetch(spec):
 name,url,digest,licence=spec
 record=download(url,ROOT/name,digest)
 record['licence_note']=licence
 print('Downloaded',name,flush=True)
 return record

if __name__=='__main__':
 ROOT.mkdir(parents=True,exist_ok=True)
 records=[]; errors=[]
 with ThreadPoolExecutor(max_workers=4) as pool:
  futures=[pool.submit(fetch,s) for s in SOURCES]
  for spec,f in zip(SOURCES,futures):
   try: records.append(f.result())
   except Exception as e: errors.append({'file':spec[0],'error':str(e)})
 (ROOT/'sources.json').write_text(json.dumps({'sources':records,'errors':errors},indent=2))
 if errors:
  print(json.dumps(errors,indent=2));sys.exit(1)
