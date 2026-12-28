"""Slot-based event replay; forecasts never access future observations."""
from dataclasses import asdict
import math
import numpy as np
from .cache import ModelCache
from .scheduler import decide


def simulate(jobs, sites, env, calibration, policy, start, stop):
    if not start >= calibration.period or not start < stop <= len(env.values):
        raise ValueError('Invalid evaluation window')
    if len(sites) != env.values.shape[1] or len({j.id for j in jobs}) != len(jobs):
        raise ValueError('Site dimension or duplicate job IDs')
    if any(j.release < start or j.deadline > stop or not 0 <= j.home < len(sites) for j in jobs):
        raise ValueError('Job outside evaluation window or invalid home')
    shape=env.values.shape[:2]
    it=np.zeros(shape); gpu=np.zeros(shape); memory=np.zeros(shape)
    caches=[ModelCache(s.cache_gb) for s in sites]
    used_water,used_it={},np.zeros(len(sites))
    dispatched=set(); expired=set(); placements=[]; solver_log=[]; hourly=[]; load_events={}
    total_transfer_energy=total_transfer_cost=total_transfer_carbon=0.
    for now in range(start,stop):
        for r,key,size in load_events.pop(now,[]):
            caches[r].insert(key,size)
        for j in jobs:
            if j.id not in dispatched and now >= j.deadline:
                expired.add(j.id)
        pending=[j for j in jobs if j.release<=now and j.id not in dispatched and j.id not in expired]
        if pending and (now-start)%policy.replan_every==0:
            d=decide(pending,sites,caches,policy,env,calibration,now,stop,it,gpu,memory,used_water,used_it)
            solver_log.append({'slot':now,'status':d.status,'gap':d.gap,'seconds':d.seconds,
                               'candidates':d.candidates,'messages':d.messages,'planned_unserved':d.planned_unserved,
                               'diagnostics':d.diagnostics})
            # Only current starts are committed. Future tentative plans are recomputed.
            for c in d.selected:
                if c.start != now:
                    continue
                j=c.job; r=c.region
                mode_map={m.name:m for m in policy.power_modes}
                mode_obj=mode_map.get(c.mode)
                planned_end=c.end
                if j.actual_duration is None and policy.runtime_buffer_slots == 0:
                    exec_end=c.end
                    actual_end=c.end
                    h=min(policy.horizon,stop-now)
                    it[now:now+h,r]+=c.it_kw
                    overrun_slots=0
                else:
                    slowdown=mode_obj.slowdown if mode_obj is not None else 1.0
                    ratio=mode_obj.power_ratio if mode_obj is not None else 1.0
                    base_dur=j.actual_duration if j.actual_duration is not None else j.duration
                    actual_dur=math.ceil(base_dur*slowdown)
                    actual_end=c.load_end+actual_dur
                    exec_end=min(stop,actual_end)
                    it[c.load_end:exec_end,r]+=j.gpus*j.kw_per_gpu*ratio
                    overrun_slots=max(0,(c.load_end+actual_dur)-planned_end)
                gpu[now:exec_end,r]+=j.gpus; memory[now:exec_end,r]+=j.memory_gb
                dispatched.add(j.id)
                if policy.cache:
                    if c.hit:
                        caches[r].touch(j.cache_key)
                    elif c.load_end < stop:
                        load_events.setdefault(c.load_end,[]).append((r,j.cache_key,j.model_gb))
                total_transfer_energy+=c.transfer_kwh
                total_transfer_cost+=c.transfer_gb*sites[r].transfer_cost_per_gb
                total_transfer_carbon+=c.transfer_kwh*env.carbon_kg_per_kwh[now,r]
                placements.append({'job_id':j.id,'release':j.release,'deadline':j.deadline,
                                   'region':sites[r].name,'region_index':r,'start':now,'end':actual_end,
                                   'observed_end':exec_end,'finished_in_window':bool(actual_end<=stop),
                                   'planned_end':planned_end,'overrun_slots':overrun_slots,
                                   'deadline_met':bool(actual_end<=j.deadline),
                                   'load_slots':c.load_end-now,'mode':c.mode,'cache_hit':c.hit,
                                   'transfer_gb':c.transfer_gb,'predicted_components':c.components,
                                   'explanation':'Selected feasible placement under '+policy.name+
                                   '; components are forecast estimates, not counterfactual causal effects.'})
        for r,s in enumerate(sites):
            dt=env.slot_hours
            it_kwh=(it[now,r]+s.idle_kw)*dt
            facility_kwh=it_kwh*env.values[now,r,1]
            direct=it_kwh*env.values[now,r,2]
            day=now//env.slots_per_day
            used_water[r,day]=used_water.get((r,day),0)+direct
            used_it[r]+=it[now,r]*dt
            excess=max(0.,env.values[now,r,0]+facility_kwh/dt-env.grid_cap_kw[now,r])
            hourly.append({'slot':now,'region':s.name,'it_kwh':it_kwh,'facility_kwh':facility_kwh,
                           'direct_water_l':direct,'indirect_water_l':facility_kwh*env.indirect_l_per_kwh[now,r],
                           'carbon_kg':facility_kwh*env.carbon_kg_per_kwh[now,r],
                           'energy_cost':facility_kwh*env.price_per_kwh[now,r],
                           'facility_kw':facility_kwh/dt,'grid_excess_kw':excess,
                           'gpu_used':gpu[now,r],'gpu_capacity':s.gpus,
                           'memory_gb':memory[now,r], 'water_budget_excess_l':max(0,used_water[r,day]-s.daily_water_l)})
    finished=[p for p in placements if p['finished_in_window']]
    deadline_misses=len(jobs)-len(finished)
    actual_deadline_misses=len(jobs)-sum(1 for p in placements if p['deadline_met'])
    overrun_jobs=sum(1 for p in placements if p['overrun_slots']>0)
    overrun_slots_total=sum(p['overrun_slots'] for p in placements)
    sums={key:sum(x[key] for x in hourly) for key in ['it_kwh','facility_kwh','direct_water_l','indirect_water_l','carbon_kg','energy_cost']}
    by_day={}
    for x in hourly:
        day=x['slot']//env.slots_per_day
        by_day[day]=bool(by_day.get(day,False) or x['grid_excess_kw']>1e-7 or x['water_budget_excess_l']>1e-7)
    completions=[(p['end']-p['release'])*env.slot_hours for p in finished]
    water_excess=[max(0,v-sites[r].daily_water_l) for (r,day),v in used_water.items()]
    region_energy={s.name:sum(x['facility_kwh'] for x in hourly if x['region']==s.name) for s in sites}
    summary={**sums,'policy':policy.name,'offered':len(jobs),'completed':len(finished),
             'dispatched':len(placements),'unfinished_at_stop':len(placements)-len(finished),
             'deadline_misses':deadline_misses,'deadline_miss_rate':deadline_misses/max(1,len(jobs)),
             'actual_deadline_misses':actual_deadline_misses,
             'actual_deadline_miss_rate':actual_deadline_misses/max(1,len(jobs)),
             'overrun_jobs':overrun_jobs,'overrun_slots':overrun_slots_total,
             'total_energy_kwh':sums['facility_kwh']+total_transfer_energy,
             'total_water_l':sums['direct_water_l']+sums['indirect_water_l'],
             'network_energy_kwh':total_transfer_energy,'network_cost':total_transfer_cost,
             'total_cost':sums['energy_cost']+total_transfer_cost,
             'total_carbon_kg':sums['carbon_kg']+total_transfer_carbon,
             'peak_facility_kw':max((sum(x['facility_kw'] for x in hourly if x['slot']==t) for t in range(start,stop)),default=0),
             'grid_violation_rate':sum(x['grid_excess_kw']>1e-7 for x in hourly)/len(hourly),
             'grid_excess_kwh':sum(x['grid_excess_kw']*env.slot_hours for x in hourly),
             'water_violation_rate':sum(x>1e-7 for x in water_excess)/max(1,len(water_excess)),
             'water_excess_l':sum(water_excess),'joint_day_violation_rate':sum(by_day.values())/len(by_day),
             'mean_completion_hours':float(np.mean(completions)) if completions else None,
             'p95_completion_hours':float(np.quantile(completions,.95)) if completions else None,
             'mean_queue_hours':float(np.mean([(p['start']-p['release'])*env.slot_hours for p in placements])) if placements else None,
             'gpu_utilization':sum(x['gpu_used'] for x in hourly)/sum(x['gpu_capacity'] for x in hourly),
             'cache_hit_rate':sum(p['cache_hit'] for p in placements)/max(1,len(placements)),
             'cache_evictions':sum(c.evictions for c in caches),'transfer_gb':sum(p['transfer_gb'] for p in placements),
             'solver_seconds':sum(x['seconds'] for x in solver_log),
             'solver_failures':sum(x['status'] not in ('optimal','heuristic') for x in solver_log),
             'coordination_messages':sum(x['messages'] for x in solver_log),'reschedules':len(solver_log),
             'scarcity_weighted_direct_water':sum(x['direct_water_l']*s.scarcity for s in sites for x in hourly if x['region']==s.name),
             'max_regional_it_kwh':float(max(used_it)), 'regional_facility_kwh':region_energy}
    return {'summary':summary,'placements':placements,'hourly':hourly,'solver_log':solver_log,
            'policy':asdict(policy),'unserved_jobs':[j.id for j in jobs if j.id not in dispatched],
            'daily_joint_events':[{'day':k,'violation':v} for k,v in sorted(by_day.items())]}

