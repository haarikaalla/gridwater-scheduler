"""Bounded-memory regional bids with atomic coordinator reservations.

This is a deterministic control algorithm, not an LLM or learned multi-agent
policy. It retains global fixed-load infeasibility and hard environmental limits.
"""
import time
import numpy as np


def streaming_decide(jobs, sites, caches, policy, env, calibration, now, stop,
                     reserved_it, reserved_gpu, reserved_memory, used_water, used_it,
                     point, upper, carbon, price, indirect):
    from .scheduler import Decision, make_candidates, terminal_day_water_tail
    tic = time.perf_counter()
    h = min(policy.horizon, stop-now)
    sl = slice(now, now+h)
    dt = env.slot_hours
    fixed = reserved_it[sl].copy()+np.array([s.idle_kw for s in sites])
    gpu_left = np.array([s.gpus for s in sites])-reserved_gpu[sl]
    mem_left = np.array([s.memory_gb for s in sites])-reserved_memory[sl]
    grid_left = env.grid_cap_kw[sl]-upper[:, :, 0]-fixed*upper[:, :, 1]
    domain = hasattr(calibration, 'load_max') and policy.risk in ('joint', 'robust')
    if domain and np.any(fixed < calibration.load_min-1e-8):
        raise ValueError('Fixed load below calibrated domain')
    load_left = calibration.load_max-fixed if domain else np.full_like(fixed,np.inf)
    days = sorted(set(t//env.slots_per_day for t in range(now, now+h)))
    masks = [np.arange(now, now+h)//env.slots_per_day == d for d in days]
    water_left = np.array([[s.daily_water_l-used_water.get((r,d),0)-
                           np.sum(fixed[m,r]*upper[m,r,2])*dt-
                           terminal_day_water_tail(env, policy, now, stop, reserved_it, s, r, d, h, point, upper, calibration)
                           for d,m in zip(days,masks)] for r,s in enumerate(sites)])
    energy_left = (np.full(len(sites),np.inf) if policy.max_site_it_kwh is None else
                   policy.max_site_it_kwh-used_it-np.sum(reserved_it[sl],axis=0)*dt)
    total_water_left = (np.inf if policy.water_target_l is None else
                       policy.water_target_l-np.sum(fixed*(point[:,:,2]+point[:,:,1]*indirect))*dt)
    groups = {'grid_kw':grid_left,'gpu':gpu_left,'memory_gb':mem_left,
              'daily_direct_water_l':water_left,'calibrated_load_kw':load_left,
              'site_it_kwh':energy_left,'plan_total_water_l':np.array([total_water_left])}
    violations = {k:int(np.sum(v < -1e-8)) for k,v in groups.items()}
    diag = {'negative_rows_by_resource':violations,
            'negative_fixed_resource_rows':sum(violations.values()),
            'bid_protocol':'one feasible regional offer per pending job; atomic reservations',
            'calibrated_load_domain_enforced':domain}
    if sum(violations.values()):
        return Decision([], 'fixed-load-infeasible', None, time.perf_counter()-tic,0,
                        planned_unserved=len(jobs),diagnostics=diag)
    chosen=[];messages=0;count=0;peak=0;no_candidates=0;pruned=0
    order=sorted(jobs,key=lambda j:(j.deadline,j.release,j.id))
    for job in order:
        # Necessary capacity condition only; never discard a feasible option.
        regions=[job.home] if policy.strategy=='streaming-independent' else list(range(len(sites)))
        if not np.any((gpu_left[:,regions]>=job.gpus-1e-8) &
                      (mem_left[:,regions]>=job.memory_gb-1e-8)):
            pruned+=1
            continue
        candidates=make_candidates([job],sites,caches,policy,now,h,point,carbon,price,indirect,dt)
        count+=len(candidates);peak=max(peak,len(candidates));no_candidates+=not bool(candidates)
        def consumption(c):
            r=c.region
            active=np.zeros(h,dtype=bool);active[c.start-now:c.end-now]=True
            water=np.array([np.sum(c.it_kw[m]*upper[m,r,2])*dt for m in masks])
            return active,water
        def feasible(c):
            r=c.region;active,water=consumption(c)
            return (np.all(c.it_kw*upper[:,r,1] <= grid_left[:,r]+1e-8) and
                    np.all(c.it_kw <= load_left[:,r]+1e-8) and
                    np.all(job.gpus <= gpu_left[active,r]+1e-8) and
                    np.all(job.memory_gb <= mem_left[active,r]+1e-8) and
                    np.all(water <= water_left[r]+1e-8) and
                    np.sum(c.it_kw)*dt <= energy_left[r]+1e-8 and
                    c.components['water_l'] <= total_water_left+1e-8)
        bids=[]
        for r in range(len(sites)):
            if policy.strategy=='streaming-independent' and r!=job.home:
                continue
            messages+=1
            options=[c for c in candidates if c.region==r and feasible(c)]
            if options:
                bids.append(min(options,key=lambda c:c.cost))
        if not bids:
            continue
        c=min(bids,key=lambda c:c.cost);r=c.region;active,water=consumption(c)
        # One coordinator owns these arrays; check-and-reserve is atomic in replay.
        gpu_left[active,r]-=job.gpus;mem_left[active,r]-=job.memory_gb
        grid_left[:,r]-=c.it_kw*upper[:,r,1];load_left[:,r]-=c.it_kw
        water_left[r]-=water;energy_left[r]-=np.sum(c.it_kw)*dt
        total_water_left-=c.components['water_l'];chosen.append(c)
    diag.update(peak_live_candidates=peak,jobs_without_candidates=no_candidates,
                tentative_assignments=len(chosen),jobs_pruned_by_capacity=pruned)
    return Decision(chosen,'heuristic',None,time.perf_counter()-tic,count,messages,
                    len(jobs)-len(chosen),diag)
