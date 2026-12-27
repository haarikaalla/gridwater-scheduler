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


def causal_carbon_forecast(observations, arrival_h, step_h=.5, period_h=24, method='persistence',
                           decay=0.65, max_phi=0.85):
    """Strictly causal 1D carbon-intensity forecast with multiple estimators.

    All methods read only observations strictly before ``arrival_h``.
    """
    values = np.asarray(observations, dtype=float)
    idx = arrival_h / step_h
    period = round(period_h / step_h)
    if not math.isclose(idx, round(idx)) or idx < period:
        raise ValueError('Arrival must align after a complete history day')
    origin = round(idx)
    if origin > len(values) or period < 1:
        raise ValueError('Invalid forecast origin')
    history = values[:origin]
    if not np.all(np.isfinite(history)) or np.any(history < 0):
        raise ValueError('Invalid history')
    forecast = np.empty(len(values), dtype=float)
    forecast[:origin] = history
    n_future = len(values) - origin
    if n_future == 0:
        return forecast
    if method == 'persistence':
        day = history[-period:]
        forecast[origin:] = day[np.arange(n_future) % period]
        return forecast
    if method == 'damped_persistence':
        # Anchor daily shape to previous cycle, blend level smoothly toward recent 2h trend.
        day = history[-period:]
        base = day[np.arange(n_future) % period]
        # Latest residual against the same time-of-day one cycle ago.
        prev_ref = history[-period - 1] if len(history) > period else history[-period]
        latest_err = history[-1] - prev_ref
        steps = np.arange(1, n_future + 1, dtype=float)
        # Exponentially damp the level correction (half-life ~ 2 hours).
        damped = np.exp(-steps * step_h / 2.5) * latest_err
        forecast[origin:] = np.maximum(0.0, base + max_phi * damped)
        return forecast
    if method == 'ewma_hybrid':
        # Blend previous-day shape with recent level window (strictly causal).
        day = history[-period:]
        base = day[np.arange(n_future) % period]
        recent_n = min(len(history), max(2, round(2.0 / step_h)))
        recent_mean = float(np.mean(history[-recent_n:]))
        prev_n_start = max(0, origin - period - recent_n // 2)
        prev_n_end = max(prev_n_start + 1, origin - period + recent_n // 2)
        prev_mean = float(np.mean(history[prev_n_start:prev_n_end]))
        bias = recent_mean - prev_mean
        steps = np.arange(1, n_future + 1, dtype=float)
        forecast[origin:] = np.maximum(0.0, base + decay * bias * np.exp(-steps * step_h / 4.0))
        return forecast
    raise ValueError(f'Unknown carbon forecast method: {method}')


def causal_carbon_upper_margin(observations, arrival_h, step_h=.5, period_h=24, alpha=0.1,
                               method='damped_persistence'):
    """Non-parametric upper residual margin (positive one-sided quantile) from past history.

    Returns 0 when fewer than 1 full residual cycle is available before ``arrival_h``.
    """
    values = np.asarray(observations, dtype=float)
    origin = round(arrival_h / step_h)
    period = round(period_h / step_h)
    if origin <= period + 2:
        return 0.0
    history = values[:origin]
    # Walk-forward causal 1-step-to-4-hour errors strictly inside history.
    horizon_steps = min(round(4.0 / step_h), period // 2)
    errs = []
    for t in range(period, len(history) - 1):
        end = min(len(history), t + horizon_steps)
        # Construct an array whose future tail [t:end] is strictly zeroed so no future value can leak.
        causal_buf = np.zeros(end, dtype=float)
        causal_buf[:t] = history[:t]
        pred = causal_carbon_forecast(causal_buf, t * step_h,
                                      step_h=step_h, period_h=period_h, method=method)
        diff = history[t:end] - pred[t:end]
        errs.append(float(np.max(diff)))
    if not errs:
        return 0.0
    arr = np.sort(np.asarray(errs, dtype=float))
    rank = min(len(arr), max(1, math.ceil((len(arr) + 1) * (1.0 - alpha))))
    return max(0.0, float(arr[rank - 1]))


def select_robust_lifecycle(arrival_h, forecast, profiles, standby_kw, config,
                            carbon_upper_margin=0.0, water_series=None,
                            water_weight=0.0, carbon_weight=1.0, energy_weight=0.0):
    """Risk-buffered whole-run joint-budget optimizer for a dedicated reservation.

    Evaluates all feasible (start, power_limit) options meeting deadline and nominal work.
    Requires predicted energy, water, AND upper-bound carbon to be <= immediate nominal
    execution (guaranteeing immediate nominal remains feasible when carbon margin applies
    equally to deferral relative to immediate execution).
    """
    if carbon_upper_margin < 0 or not math.isfinite(carbon_upper_margin):
        raise ValueError('carbon_upper_margin must be finite and nonnegative')
    nominal = next(x for x in profiles if x['power_limit'] == 250)
    base = Reservation(arrival_h, arrival_h, arrival_h + config['nominal_training_hours'],
                       nominal['average_power'] / 1000, standby_kw, '250W')
    options = []
    for profile in profiles:
        duration = config['nominal_training_hours'] * profile['slowdown']
        for delay in np.arange(0, config['maximum_delay_hours'] + 1e-9, config['delay_step_hours']):
            if delay + duration > config['deadline_hours'] + 1e-9:
                continue
            if arrival_h + delay + duration > len(forecast) * 0.5 + 1e-9:
                continue
            options.append(Reservation(arrival_h, arrival_h + float(delay), arrival_h + float(delay) + duration,
                                       profile['average_power'] / 1000, standby_kw,
                                       str(int(profile['power_limit'])) + 'W'))

    def eval_res(r, fc):
        res = footprint(r, fc, pue=config['pue'],
                        wue=config['consumptive_wue_l_per_it_kwh'],
                        indirect=config['indirect_consumption_l_per_facility_kwh'])
        if water_series is not None:
            ws = np.asarray(water_series, dtype=float)
            active = overlap_hours(r.start_h, r.end_h, 0.5, len(ws)) * r.active_kw
            waiting = overlap_hours(r.arrival_h, r.start_h, 0.5, len(ws)) * r.standby_kw
            it_vec = active + waiting
            direct_l = float(it_vec @ ws)
            indirect_l = float((it_vec * config['pue']).sum() * config['indirect_consumption_l_per_facility_kwh'])
            res['direct_water_l'] = direct_l
            res['indirect_water_l'] = indirect_l
            res['water_l'] = direct_l + indirect_l
        return res

    # Conservative upper carbon curve penalizes waiting/deferring into uncertain future slots.
    origin = round(arrival_h / 0.5)
    upper_fc = forecast.copy()
    if carbon_upper_margin > 0:
        steps = np.arange(len(forecast) - origin, dtype=float)
        # Margin grows from 0 at arrival toward full margin at >= 1h ahead (no false penalty on immediate).
        ramp = np.minimum(1.0, steps / 2.0)
        upper_fc[origin:] = forecast[origin:] + carbon_upper_margin * ramp

    ref_point = eval_res(base, forecast)
    ref_upper = eval_res(base, upper_fc)
    feasible = []
    for r in options:
        sp = eval_res(r, forecast)
        su = eval_res(r, upper_fc)
        if (sp['energy_kwh'] <= ref_point['energy_kwh'] + 1e-12
                and sp['water_l'] <= ref_point['water_l'] + 1e-12
                and su['carbon_kg'] <= ref_upper['carbon_kg'] + 1e-12):
            obj = (carbon_weight * su['carbon_kg']
                   + water_weight * sp['water_l']
                   + energy_weight * sp['energy_kwh'])
            feasible.append((r, sp, obj))
    if not feasible:
        return base, ref_point
    best_r, best_s, _ = min(feasible, key=lambda x: (x[2], x[1]['energy_kwh'], x[1]['completion_h']))
    return best_r, best_s
