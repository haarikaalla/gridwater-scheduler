"""Rolling-horizon placement with an open-source HiGHS MILP backend."""
from dataclasses import dataclass, field
import math
import time
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import lil_matrix
from .forecast import seasonal_forecast


@dataclass
class Candidate:
    job: object
    region: int
    start: int
    end: int
    load_end: int
    mode: str
    it_kw: np.ndarray
    hit: bool
    transfer_gb: float
    transfer_kwh: float
    cost: float
    components: dict


@dataclass
class Decision:
    selected: list
    status: str
    gap: float | None
    seconds: float
    candidates: int
    messages: int = 0
    planned_unserved: int = 0
    diagnostics: dict = field(default_factory=dict)


def terminal_day_water_tail(env, policy, now, stop, reserved_it, site, r, day, horizon, point, upper, calibration=None):
    """Causal water reservation for fixed idle + running load from horizon end to day end.

    Returns 0 when ``policy.reserve_terminal_water`` is False or the day ends
    within the active planning horizon. Uses only observations strictly before ``now``
    for non-oracle policies.
    """
    if not policy.reserve_terminal_water:
        return 0.0
    day_end = min(stop, (day + 1) * env.slots_per_day)
    tail_start = now + horizon
    if tail_start >= day_end:
        return 0.0
    fixed_tail = reserved_it[tail_start:day_end, r] + site.idle_kw
    if policy.risk == 'oracle':
        wue_tail = env.values[tail_start:day_end, r, 2]
    else:
        total_ahead = day_end - now
        if calibration is not None and hasattr(calibration, 'forecaster'):
            from .forecasting import forecast_values
            full_pred = forecast_values(env.values[:now], total_ahead,
                                        method=calibration.forecaster, period=env.slots_per_day)
        else:
            full_pred = seasonal_forecast(env.values[:now], total_ahead, env.slots_per_day)
        wue_tail = full_pred[horizon:, r, 2].copy()
        if policy.risk in ('joint', 'robust'):
            margin = float(np.mean(np.maximum(0.0, upper[:, r, 2] - point[:, r, 2])))
            wue_tail = wue_tail + margin
    return float(np.sum(fixed_tail * wue_tail) * env.slot_hours)


def make_candidates(jobs, sites, caches, policy, now, horizon, point, carbon, price, indirect, dt):
    result = []
    for job in jobs:
        for r, site in enumerate(sites):
            if policy.strategy in ('independent', 'streaming-independent') and r != job.home:
                continue
            hit = policy.cache and caches[r].contains(job.cache_key, job.model_gb)
            load = 0 if hit or job.model_gb == 0 else math.ceil(job.model_gb/site.load_gb_per_slot)
            transfer_gb = 0 if hit else job.model_gb
            transfer_kwh = transfer_gb*site.transfer_kwh_per_gb
            for mode in policy.power_modes:
                duration = math.ceil(job.duration*mode.slowdown) + policy.runtime_buffer_slots
                for start in range(now, min(now+horizon, job.deadline)-duration-load+1):
                    end = start+load+duration
                    it = np.zeros(horizon)
                    it[start-now+load:end-now] = job.gpus*job.kw_per_gpu*mode.power_ratio
                    facility = it*point[:, r, 1]*dt
                    direct = it*point[:, r, 2]*dt
                    indirect_water = facility*indirect[:, r]
                    energy = float(sum(facility)+transfer_kwh)
                    water = float(sum(direct+indirect_water))
                    c = float(facility @ carbon[:, r]+transfer_kwh*carbon[start-now, r])
                    dollars = float(facility @ price[:, r]+transfer_gb*site.transfer_cost_per_gb)
                    delay = (end-job.release)*dt
                    grid_exposure = float(facility @ point[:, r, 0])
                    parts = {'energy_kwh': energy, 'water_l': water, 'carbon_kg': c,
                             'cost': dollars, 'completion_hours': delay,
                             'power_mode': mode.name, 'cache_hit': hit,
                             'grid_exposure_kwh_kw': grid_exposure}
                    score = (policy.energy_weight*energy + policy.water_weight*water
                             + policy.carbon_weight*c + policy.cost_weight*dollars
                             + policy.delay_weight*delay + policy.grid_weight*grid_exposure)
                    result.append(Candidate(job, r, start, end, start+load, mode.name,
                                            it, hit, transfer_gb, transfer_kwh, score, parts))
    if policy.objective == 'waterwise-strict-approx':
        from .waterwise_approx import apply_objective
        apply_objective(result, sites)
    return result


def decide(jobs, sites, caches, policy, env, calibration, now, stop, reserved_it,
           reserved_gpu, reserved_memory, used_water, used_it):
    tic = time.perf_counter()
    horizon = min(policy.horizon, stop-now)
    if policy.risk == 'oracle':
        point = upper = env.values[now:now+horizon].copy()
        carbon = env.carbon_kg_per_kwh[now:now+horizon]
        price = env.price_per_kwh[now:now+horizon]
        indirect = env.indirect_l_per_kwh[now:now+horizon]
    else:
        point, upper = calibration.predict(env.values[:now], horizon, policy.risk)
        def past(a):
            return seasonal_forecast(a[:now, :, None], horizon, env.slots_per_day)[:, :, 0]
        carbon, price, indirect = map(past, (env.carbon_kg_per_kwh, env.price_per_kwh, env.indirect_l_per_kwh))
    if policy.strategy in ('streaming-cooperative', 'streaming-independent'):
        from .coordination import streaming_decide
        return streaming_decide(jobs, sites, caches, policy, env, calibration, now, stop,
                                reserved_it, reserved_gpu, reserved_memory, used_water, used_it,
                                point, upper, carbon, price, indirect)
    candidates = make_candidates(jobs, sites, caches, policy, now, horizon, point, carbon,
                                 price, indirect, env.slot_hours)
    n, nj = len(candidates), len(jobs)
    if not jobs:
        return Decision([], 'empty', None, time.perf_counter()-tic, 0)
    # Constraint builder: finite bounds; resource rows also used by greedy strategies.
    lower, upper_bounds, entries, resource_rows = [], [], [], []
    def add(coeff, lo, hi, resource=False):
        idx = len(lower)
        lower.append(lo); upper_bounds.append(hi); entries.append(coeff)
        if resource:
            resource_rows.append(idx)
    job_index = {j.id: k for k, j in enumerate(jobs)}
    for j in jobs:
        coeff = {k: 1 for k, c in enumerate(candidates) if c.job.id == j.id}
        coeff[n+job_index[j.id]] = 1
        add(coeff, 1, 1)
    h_slice = slice(now, now+horizon)
    dt = env.slot_hours
    for r, site in enumerate(sites):
        fixed = reserved_it[h_slice, r] + site.idle_kw
        domain = hasattr(calibration, 'load_max') and policy.risk in ('joint', 'robust')
        if domain and np.any(fixed < calibration.load_min[r]-1e-8):
            raise ValueError('Fixed load below calibrated domain')
        for h in range(horizon):
            t = now+h
            active = {k: c for k, c in enumerate(candidates) if c.region == r and c.start <= t < c.end}
            if domain:
                add({k: c.it_kw[h] for k, c in active.items()}, -np.inf,
                    calibration.load_max[r]-fixed[h], True)
            add({k: c.job.gpus for k, c in active.items()}, -np.inf,
                site.gpus-reserved_gpu[t, r], True)
            add({k: c.job.memory_gb for k, c in active.items()}, -np.inf,
                site.memory_gb-reserved_memory[t, r], True)
            add({k: c.it_kw[h]*upper[h, r, 1] for k, c in active.items()}, -np.inf,
                env.grid_cap_kw[t, r]-upper[h, r, 0]-fixed[h]*upper[h, r, 1], True)
        days = sorted(set(t//env.slots_per_day for t in range(now, now+horizon)))
        for day in days:
            mask = np.array([t//env.slots_per_day == day for t in range(now, now+horizon)])
            tail = terminal_day_water_tail(env, policy, now, stop, reserved_it, site, r, day, horizon, point, upper, calibration)
            remaining = site.daily_water_l-used_water.get((r, day), 0)-sum(fixed[mask]*upper[mask, r, 2])*dt-tail
            coeff = {k: float(sum(c.it_kw[mask]*upper[mask, r, 2])*dt)
                     for k, c in enumerate(candidates) if c.region == r}
            add(coeff, -np.inf, remaining, True)
        if policy.max_site_it_kwh is not None:
            remaining = policy.max_site_it_kwh-used_it[r]-sum(reserved_it[h_slice, r])*dt
            add({k: float(sum(c.it_kw)*dt) for k, c in enumerate(candidates) if c.region == r},
                -np.inf, remaining, True)
    if policy.water_target_l is not None:
        # Additional per-plan total-water limit, explicitly distinct from daily direct budget.
        fixed_water = 0.
        for r, site in enumerate(sites):
            fixed = reserved_it[h_slice, r]+site.idle_kw
            fixed_water += sum(fixed*(point[:, r, 2]+point[:, r, 1]*indirect[:, r]))*dt
        add({k: c.components['water_l'] for k, c in enumerate(candidates)}, -np.inf,
            policy.water_target_l-fixed_water, True)
    a = lil_matrix((len(lower), n+nj), dtype=float)
    for i, coeff in enumerate(entries):
        for k, v in coeff.items():
            a[i, k] = v
    a = a.tocsc()
    lb, ub = np.array(lower), np.array(upper_bounds)
    negative_rows = [i for i in resource_rows if ub[i] < -1e-8]
    diagnostic = {'negative_fixed_resource_rows': len(negative_rows),
                  'minimum_fixed_resource_slack': float(min(ub[resource_rows], default=0)),
                  'jobs_without_candidates': sum(not any(c.job.id == j.id for c in candidates) for j in jobs)}
    # All candidate resource coefficients are nonnegative, so no assignment can
    # repair a negative fixed-load bound. This is exact presolve, not relaxation.
    if negative_rows:
        return Decision([], 'fixed-load-infeasible', None, time.perf_counter()-tic,
                        n, planned_unserved=nj, diagnostics=diagnostic)
    if policy.strategy != 'milp':
        residual = ub[resource_rows].copy()
        if np.any(residual < -1e-8):
            return Decision([], 'fixed-load-infeasible', None, time.perf_counter()-tic, n)
        ra = a[resource_rows, :n].toarray()
        order = sorted(jobs, key=lambda j: (j.deadline, j.release, j.id)) if policy.strategy in ('edf','cooperative') else sorted(jobs, key=lambda j: (j.release,j.id))
        chosen, messages = [], 0
        for j in order:
            options = [k for k,c in enumerate(candidates) if c.job.id == j.id]
            if policy.strategy in ('fcfs', 'edf'):
                options.sort(key=lambda k: (candidates[k].start, candidates[k].cost, candidates[k].region))
            elif policy.strategy == 'round-robin':
                preferred = (job_index[j.id]+now) % len(sites)
                options.sort(key=lambda k: (candidates[k].start, (candidates[k].region-preferred)%len(sites)))
            else:
                # Each region offers its best feasible bid; coordinator reserves atomically.
                bids=[]
                for r in range(len(sites)):
                    feasible=[k for k in options if candidates[k].region==r and np.all(ra[:,k]<=residual+1e-8)]
                    messages += 1
                    if feasible:
                        bids.append(min(feasible,key=lambda k:candidates[k].cost))
                options=sorted(bids,key=lambda k:candidates[k].cost)
            for k in options:
                if np.all(ra[:, k] <= residual+1e-8):
                    chosen.append(candidates[k]); residual -= ra[:, k]
                    break
        return Decision(chosen, 'heuristic', None, time.perf_counter()-tic, n, messages, nj-len(chosen))
    # Lexicographic admission priority: one rejection costs more than ALL assignment costs.
    penalty = (max((c.cost for c in candidates), default=0)+1)*(nj+1)
    objective = np.array([c.cost for c in candidates]+[penalty]*nj)
    result = milp(objective, integrality=np.ones(n+nj), bounds=Bounds(0,1),
                  constraints=LinearConstraint(a,lb,ub), options={'time_limit':policy.time_limit,'mip_rel_gap':0})
    statuses = {0:'optimal',1:'time-limit',2:'infeasible',3:'unbounded',4:'solver-error'}
    selected=[]
    unserved=nj
    # Never execute a fractional, invalid or infeasible incumbent.
    if result.x is not None:
        rounded=np.rint(result.x)
        values=a @ rounded
        valid=(np.max(np.abs(result.x-rounded))<1e-5 and np.all(values>=lb-1e-7)
               and np.all(values<=ub+1e-7) and np.all(rounded>=0) and np.all(rounded<=1))
        if valid:
            selected=[c for k,c in enumerate(candidates) if rounded[k]>.5]
            unserved=int(sum(rounded[n:]))
        else:
            return Decision([], 'invalid-incumbent', None, time.perf_counter()-tic,n)
    gap=getattr(result,'mip_gap',None)
    return Decision(selected,statuses.get(result.status,'unknown'),float(gap) if gap is not None else None,
                    time.perf_counter()-tic,n,planned_unserved=unserved,diagnostics=diagnostic)

