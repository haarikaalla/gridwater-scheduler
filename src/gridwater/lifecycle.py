"""Allocated whole-run footprint for a dedicated device reservation.

This module is separate from always-on fleet accounting. It never adds standby
energy to the existing fleet simulator. All water values below are derived.
"""
from dataclasses import dataclass,asdict
import math
import numpy as np


@dataclass(frozen=True)
class Reservation:
    arrival_h: float
    start_h: float
    end_h: float
    active_kw: float
    standby_kw: float
    mode: str = 'nominal'

    def __post_init__(self):
        if not all(math.isfinite(x) for x in [self.arrival_h,self.start_h,self.end_h,self.active_kw,self.standby_kw]):
            raise ValueError('Reservation must be finite')
        if not 0<=self.arrival_h<=self.start_h<self.end_h or min(self.active_kw,self.standby_kw)<0:
            raise ValueError('Invalid reservation')


def overlap_hours(begin,end,step,n):
    if not 0<=begin<=end<=n*step+1e-9:raise ValueError('Interval outside observations')
    starts=np.arange(n)*step
    return np.maximum(0.,np.minimum(end,starts+step)-np.maximum(begin,starts))


def footprint(reservation,carbon_kg_per_kwh,step_h=.5,pue=1.1,wue=1.15,indirect=.77600941572):
    carbon=np.asarray(carbon_kg_per_kwh,dtype=float)
    if carbon.ndim!=1 or not len(carbon) or not np.all(np.isfinite(carbon)) or np.any(carbon<0):
        raise ValueError('Need finite nonnegative carbon intensities')
    if not all(math.isfinite(x) for x in [step_h,pue,wue,indirect]) or step_h<=0 or pue<1 or min(wue,indirect)<0:
        raise ValueError('Invalid coefficient or time unit')
    r=reservation
    active=overlap_hours(r.start_h,r.end_h,step_h,len(carbon))*r.active_kw
    waiting=overlap_hours(r.arrival_h,r.start_h,step_h,len(carbon))*r.standby_kw
    it=active+waiting;facility=it*pue
    return {'energy_kwh':float(facility.sum()),'it_energy_kwh':float(it.sum()),
        'waiting_it_kwh':float(waiting.sum()),'active_it_kwh':float(active.sum()),
        'carbon_kg':float(facility@carbon),'direct_water_l':float(it.sum()*wue),
        'indirect_water_l':float(facility.sum()*indirect),
        'water_l':float(it.sum()*wue+facility.sum()*indirect),
        'delay_h':r.start_h-r.arrival_h,'completion_h':r.end_h-r.arrival_h,
        'mode':r.mode,'scope':'allocated reservation; modeled facility multiplier'}


def causal_day_forecast(observations,arrival_h,step_h=.5,period_h=24):
    values=np.asarray(observations,dtype=float)
    idx=arrival_h/step_h;period=round(period_h/step_h)
    if not math.isclose(idx,round(idx)) or idx<period:raise ValueError('Arrival must align after a complete history day')
    origin=round(idx)
    if origin>len(values) or period<1:raise ValueError('Invalid forecast origin')
    # Map every future timestamp onto the last completed daily cycle.
    history=values[origin-period:origin]
    if not np.all(np.isfinite(history)) or np.any(history<0):raise ValueError('Invalid history')
    forecast=np.empty(len(values));forecast[:origin]=values[:origin]
    forecast[origin:]=history[np.arange(len(values)-origin)%period]
    return forecast


def select(method,arrival_h,forecast,profiles,standby_kw,config):
    nominal=next(x for x in profiles if x['power_limit']==250)
    base=Reservation(arrival_h,arrival_h,arrival_h+config['nominal_training_hours'],
                     nominal['average_power']/1000,standby_kw,'250W')
    options=[]
    for profile in profiles:
        duration=config['nominal_training_hours']*profile['slowdown']
        for delay in np.arange(0,config['maximum_delay_hours']+1e-9,config['delay_step_hours']):
            if delay+duration>config['deadline_hours']+1e-9:continue
            if arrival_h+delay+duration>len(forecast)*.5+1e-9:continue
            options.append(Reservation(arrival_h,arrival_h+float(delay),arrival_h+float(delay)+duration,
                                       profile['average_power']/1000,standby_kw,str(int(profile['power_limit']))+'W'))
    def evaluate(r):
        return footprint(r,forecast,pue=config['pue'],wue=config['consumptive_wue_l_per_it_kwh'],
                         indirect=config['indirect_consumption_l_per_facility_kwh'])
    reference=evaluate(base);scores=[(r,evaluate(r)) for r in options]
    if method=='immediate-nominal':return base,reference
    if method=='carbon-window-nominal':
        candidates=[(r,s) for r,s in scores if r.mode=='250W']
        # Intentionally excludes waiting in this legacy comparator's objective.
        def active_carbon(pair):
            r=pair[0]
            return float(overlap_hours(r.start_h,r.end_h,.5,len(forecast))@forecast)/(r.end_h-r.start_h)
        r,s=min(candidates,key=lambda pair:(active_carbon(pair),pair[0].start_h))
    elif method=='lifecycle-carbon-nominal':
        r,s=min(((r,s) for r,s in scores if r.mode=='250W'),key=lambda pair:(pair[1]['carbon_kg'],pair[1]['completion_h']))
    elif method=='immediate-capped':
        r,s=min(((r,s) for r,s in scores if r.start_h==r.arrival_h),key=lambda pair:(pair[1]['energy_kwh'],pair[1]['completion_h']))
    elif method=='joint-budget-capped':
        candidates=[(r,s) for r,s in scores if all(s[k]<=reference[k]+1e-12 for k in ['energy_kwh','water_l','carbon_kg'])]
        if not candidates:raise ValueError('Immediate reference must remain feasible')
        r,s=min(candidates,key=lambda pair:(pair[1]['carbon_kg'],pair[1]['energy_kwh'],pair[1]['completion_h']))
    else:raise ValueError('Unknown lifecycle method')
    return r,s
