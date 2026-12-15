"""Validated scenario files and auditable source downloads (no silent fallback)."""
from dataclasses import asdict
from pathlib import Path
import csv
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
import numpy as np
from .model import Environment, Site, Job


def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()


def download(url, destination, expected_sha256=None):
    if not url.startswith('https://'):
        raise ValueError('Only HTTPS source downloads are supported')
    destination=Path(destination)
    destination.parent.mkdir(parents=True,exist_ok=True)
    tmp=destination.with_suffix(destination.suffix+'.part')
    try:
        with urllib.request.urlopen(url,timeout=90) as source, tmp.open('wb') as out:
            for block in iter(lambda:source.read(1024*1024),b''):
                out.write(block)
        if destination.suffix == '.csv':
            with tmp.open('rb') as check:
                prefix=check.read(512).lstrip().lower()
            if b'<html' in prefix or b'<!doctype html' in prefix:
                raise ValueError('Source returned HTML instead of CSV')
        digest=sha256(tmp)
        if expected_sha256 and digest != expected_sha256:
            raise ValueError('Source checksum mismatch')
        tmp.replace(destination)
    finally:
        tmp.unlink(missing_ok=True)
    return {'url':url,'file':destination.name,'sha256':digest,
            'retrieved_utc':datetime.now(timezone.utc).isoformat()}


def save_scenario(path,env,sites,jobs,start,stop,train_end,calibration_end):
    path=Path(path);path.mkdir(parents=True,exist_ok=True)
    np.savez_compressed(path/'environment.npz',values=env.values,grid_cap_kw=env.grid_cap_kw,
                        carbon_kg_per_kwh=env.carbon_kg_per_kwh,price_per_kwh=env.price_per_kwh,
                        indirect_l_per_kwh=env.indirect_l_per_kwh)
    meta={'sites':[asdict(s) for s in sites],'jobs':[asdict(j) for j in jobs],
          'start':start,'stop':stop,'train_end':train_end,'calibration_end':calibration_end,
          'slot_hours':env.slot_hours,'slots_per_day':env.slots_per_day,'provenance':env.provenance,
          'environment_sha256':sha256(path/'environment.npz')}
    (path/'scenario.json').write_text(json.dumps(meta,indent=2))


def load_scenario(path):
    path=Path(path)
    meta=json.loads((path/'scenario.json').read_text())
    if sha256(path/'environment.npz') != meta['environment_sha256']:
        raise ValueError('Scenario checksum mismatch')
    if not (48<=meta['train_end']<meta['calibration_end']<=meta['start']<meta['stop']):
        raise ValueError('Chronological split invalid')
    with np.load(path/'environment.npz',allow_pickle=False) as arrays:
        env=Environment(**{k:arrays[k] for k in arrays.files},slot_hours=meta['slot_hours'],
                        slots_per_day=meta['slots_per_day'],provenance=meta['provenance'])
    return env,[Site(**s) for s in meta['sites']],[Job(**j) for j in meta['jobs']],meta


def parse_eia(path, authorities, start_iso, hours):
    """Read observed demand only; no forecast or capacity interpretation."""
    start=datetime.fromisoformat(start_iso).replace(tzinfo=timezone.utc)
    values=np.full((hours,len(authorities)),np.nan)
    seen=set()
    with open(path,newline='',encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            ba=row['Balancing Authority']
            if ba not in authorities:
                continue
            stamp=datetime.strptime(row['UTC Time at End of Hour'],'%m/%d/%Y %I:%M:%S %p').replace(tzinfo=timezone.utc)
            # Convert interval-ending timestamp to interval beginning.
            h=int((stamp-start).total_seconds()/3600)-1
            if not 0<=h<hours:
                continue
            r=authorities.index(ba)
            if (h,r) in seen:
                raise ValueError('Duplicate EIA interval')
            seen.add((h,r))
            raw=row['Demand (MW)'].replace(',','').strip()
            if raw:
                values[h,r]=float(raw)*1000
    if not np.all(np.isfinite(values)) or np.any(values<0):
        raise ValueError(f'EIA missing/invalid data: {np.sum(~np.isfinite(values))} of {values.size}; no imputation performed')
    return values


def parse_noaa(path,start_iso,hours):
    start=datetime.fromisoformat(start_iso).replace(tzinfo=timezone.utc)
    buckets={}
    with open(path,newline='') as f:
        for row in csv.DictReader(f):
            stamp=datetime.fromisoformat(row['DATE']).replace(tzinfo=timezone.utc)
            hour=int((stamp-start).total_seconds()//3600)
            if not 0<=hour<hours:
                continue
            raw,quality=row['TMP'].split(',')[:2]
            if quality not in ('0','1','4','5','9') or raw=='+9999':
                continue
            buckets.setdefault(hour,[]).append(float(raw)/10)
    values=np.array([np.mean(buckets[h]) if h in buckets else np.nan for h in range(hours)])
    return values
