"""Optional read-only NVML sampler; never changes power caps or launches workloads."""
import argparse,csv,json,math,sys,time
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from gridwater.measurement import integrate_power
from gridwater.data import sha256


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--seconds',type=float,default=10);p.add_argument('--interval',type=float,default=1);p.add_argument('--device',type=int,default=0);a=p.parse_args()
    if not all(math.isfinite(x) for x in [a.seconds,a.interval]) or a.interval<=0 or a.seconds<2*a.interval or a.device<0:raise ValueError('Invalid sampling configuration')
    out=Path(a.output)
    if out.exists():raise ValueError('Never overwrite measurement records')
    out.mkdir(parents=True)
    report={'status':'unavailable','requested_seconds':a.seconds,'interval_seconds':a.interval,'device_index':a.device,
      'recorded_utc':datetime.now(timezone.utc).isoformat(),'actuation':False,
      'scope':'GPU device only; no water or facility meter','source':'NVIDIA NVML via optional nvidia-ml-py binding'}
    initialized=False;rows=[]
    try:
        import pynvml
        pynvml.nvmlInit();initialized=True;handle=pynvml.nvmlDeviceGetHandleByIndex(a.device)
        start=time.monotonic();deadline=start+a.seconds
        while True:
            before=time.monotonic();power=pynvml.nvmlDeviceGetPowerUsage(handle)/1000;after=time.monotonic()
            rows.append({'timestamp_utc':datetime.now(timezone.utc).isoformat(),'elapsed_seconds':(before+after)/2-start,'power_w':power,'read_latency_seconds':after-before})
            if after>=deadline:break
            time.sleep(min(a.interval,deadline-after))
        report.update(integrate_power(rows,max_gap_seconds=2*a.interval+1),status='measured-power-samples')
        with (out/'samples.csv').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
        report['samples_sha256']=sha256(out/'samples.csv')
    except Exception as ex:
        report.update(status='unavailable' if not rows else 'failed-incomplete',error_type=type(ex).__name__,reason=str(ex),valid_energy_measurement=False)
        # Preserve interrupted observations as diagnostic evidence, never a complete run.
        if rows:(out/'partial_samples.json').write_text(json.dumps(rows,indent=2))
    finally:
        if initialized:
            try:pynvml.nvmlShutdown()
            except Exception as ex:report['shutdown_warning']=str(ex)
        (out/'status.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(report,indent=2))
    if report['status']!='measured-power-samples':sys.exit(2)

if __name__=='__main__':main()
