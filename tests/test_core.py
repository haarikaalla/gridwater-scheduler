import unittest
import json
from dataclasses import replace
import tempfile
from pathlib import Path
import numpy as np
from gridwater.model import Job, Site, Policy, Environment, PowerMode
from gridwater.forecast import Calibrator, finite_quantile, seasonal_forecast
from gridwater.cache import ModelCache
from gridwater.fixtures import synthetic
from gridwater.simulator import simulate
from gridwater.scheduler import decide
from gridwater.data import save_scenario,load_scenario
from gridwater.evaluation import paired_bootstrap,block_bootstrap,pareto_mask


def constant_problem():
    v=np.ones((1000,1,3));v[:,:,0]=5;v[:,:,1]=1.2;v[:,:,2]=.5
    a=np.ones((1000,1))
    env=Environment(v,a*20,a*.2,a*.1,a*.1)
    site=Site('one',gpus=2,memory_gb=32,idle_kw=.1,daily_water_l=100,load_gb_per_slot=2)
    cal=Calibrator.fit(v,240,720)
    return env,[site],cal


class CalibrationTests(unittest.TestCase):
    def test_quantile_rank_not_interpolation(self):
        self.assertEqual(finite_quantile(range(9),.1),8)
        with self.assertRaises(ValueError):finite_quantile(range(8),.1)
    def test_joint_score_covers_whole_path(self):
        env,_,_=constant_problem()
        env.values[500,0,0]=100
        cal=Calibrator.fit(env.values,240,720)
        self.assertEqual(len(cal.scores),20)
        self.assertGreater(max(cal.scores),cal.q)
    def test_future_cannot_change_fitted_forecast(self):
        env,_,_=constant_problem()
        a=Calibrator.fit(env.values,240,720)
        point,upper=a.predict(env.values[:750],12)
        changed=env.values.copy();changed[750:]+=200
        b=Calibrator.fit(changed,240,720)
        np.testing.assert_array_equal(upper,b.predict(changed[:750],12)[1])
        with self.assertRaises(ValueError):a.predict(changed[:750],25)
    def test_negative_scores_never_shrink_upper(self):
        cal=Calibrator(np.ones((1,3)),[-1]*20,.1)
        p,u=cal.predict(np.ones((24,1,3)),12)
        np.testing.assert_array_equal(p,u)


class CacheTests(unittest.TestCase):
    def test_lru_capacity_and_isolation(self):
        c=ModelCache(4);c.insert('a/v1',2);c.insert('b/v1',2);c.touch('a/v1');c.insert('c/v1',2)
        self.assertTrue(c.contains('a/v1',2));self.assertFalse(c.contains('b/v1',2))
        self.assertFalse(c.contains('tenant2/a/v1',2));self.assertFalse(c.contains('a/v2',2))
        self.assertFalse(c.insert('oversize',8));self.assertEqual(c.evictions,1)
        c.invalidate('a/v1');self.assertFalse(c.contains('a/v1',2))
    def test_not_resident_before_loading_finishes(self):
        env,sites,cal=constant_problem()
        sites=[replace(sites[0],gpus=4)]
        jobs=[Job('a',720,726,1,model_gb=4),Job('b',721,728,1,model_gb=4)]
        res=simulate(jobs,sites,env,cal,Policy(cache=True,delay_weight=100),720,744)
        self.assertFalse(res['placements'][1]['cache_hit'])


class SchedulingTests(unittest.TestCase):
    def test_accounting_units_no_double_pue(self):
        env,sites,cal=constant_problem()
        job=Job('j',720,724,2,kw_per_gpu=1,model_gb=0)
        res=simulate([job],sites,env,cal,Policy(),720,744)
        self.assertEqual(res['summary']['completed'],1)
        self.assertAlmostEqual(res['summary']['it_kwh'],4.4)
        self.assertAlmostEqual(res['summary']['facility_kwh'],5.28)
        self.assertAlmostEqual(res['summary']['direct_water_l'],2.2)
        self.assertAlmostEqual(res['summary']['indirect_water_l'],.528)
    def test_overlap_capacity_and_deadline(self):
        env,sites,cal=constant_problem()
        jobs=[Job(str(i),720,724,3,gpus=2,model_gb=0) for i in range(3)]
        res=simulate(jobs,sites,env,cal,Policy(),720,744)
        self.assertEqual(res['summary']['completed'],1)
        self.assertEqual(res['summary']['deadline_miss_rate'],2/3)
        self.assertTrue(all(h['gpu_used']<=2 and h['memory_gb']<=32 for h in res['hourly']))
        self.assertTrue(all(p['end']<=p['deadline'] for p in res['placements']))
    def test_daily_budget_not_reset_by_rescheduling(self):
        env,sites,cal=constant_problem()
        sites=[replace(sites[0],idle_kw=0,daily_water_l=1)]
        jobs=[Job('a',720,725,2,kw_per_gpu=1,model_gb=0),Job('b',725,730,2,kw_per_gpu=1,model_gb=0)]
        res=simulate(jobs,sites,env,cal,Policy(),720,744)
        self.assertEqual(res['summary']['completed'],1)
        self.assertLessEqual(res['summary']['direct_water_l'],1+1e-8)
    def test_day_boundary_allocates_each_day(self):
        env,sites,cal=constant_problem()
        sites=[replace(sites[0],idle_kw=0,daily_water_l=.5)]
        jobs=[Job('a',743,746,2,kw_per_gpu=1,model_gb=0)]
        res=simulate(jobs,sites,env,cal,Policy(),720,768)
        self.assertEqual(res['summary']['completed'],1)
        self.assertEqual(res['summary']['water_violation_rate'],0)
    def test_grid_infeasible_no_unsafe_fallback(self):
        env,sites,cal=constant_problem();env.grid_cap_kw[:]=5.01
        res=simulate([Job('a',720,724,1)],sites,env,cal,Policy(),720,744)
        self.assertEqual(res['summary']['completed'],0)
        self.assertGreater(res['summary']['solver_failures'],0)
        self.assertGreater(res['summary']['grid_violation_rate'],0) # idle already violates
    def test_enumeration_matches_small_milp(self):
        env,sites,cal=constant_problem()
        sites=[replace(sites[0],idle_kw=0)]
        job=Job('j',720,724,1,model_gb=0)
        z=np.zeros((1000,1))
        result=decide([job],sites,[ModelCache(4)],Policy(risk='point',horizon=4),env,cal,720,724,z,z,z,{},np.zeros(1))
        # All four starts have identical environmental cost; earlier completion is strictly cheaper.
        self.assertEqual(result.selected[0].start,720)
        self.assertEqual(result.status,'optimal')
        self.assertEqual(result.gap,0)
    def test_greedy_coordinator_reserves_atomically(self):
        env,sites,cal=constant_problem()
        jobs=[Job(str(i),720,724,3,gpus=2,model_gb=0) for i in range(3)]
        res=simulate(jobs,sites,env,cal,Policy(strategy='cooperative'),720,744)
        self.assertEqual(res['summary']['completed'],1)
        self.assertGreater(res['summary']['coordination_messages'],0)
    def test_power_slowdown_not_linear_energy_saving(self):
        env,sites,cal=constant_problem()
        p=Policy(power_modes=(PowerMode('eco',.7,2),),delay_weight=0)
        res=simulate([Job('j',720,728,2,kw_per_gpu=1,model_gb=0)],sites,env,cal,p,720,744)
        self.assertAlmostEqual(res['summary']['it_kwh'],2.8+2.4)
    def test_fairness_cap(self):
        env,sites,cal=constant_problem()
        jobs=[Job(str(i),720,730,1,kw_per_gpu=1,model_gb=0) for i in range(4)]
        res=simulate(jobs,sites,env,cal,Policy(max_site_it_kwh=2),720,744)
        self.assertLessEqual(res['summary']['max_regional_it_kwh'],2+1e-8)
    def test_idle_counted_even_when_nothing_completes(self):
        env,sites,cal=constant_problem()
        res=simulate([],sites,env,cal,Policy(),720,744)
        self.assertAlmostEqual(res['summary']['facility_kwh'],2.88)
    def test_water_target_and_invalid_input(self):
        env,sites,cal=constant_problem()
        res=simulate([Job('j',720,725,2)],sites,env,cal,Policy(water_target_l=0),720,744)
        self.assertEqual(res['summary']['completed'],0)
        with self.assertRaises(ValueError):Job('bad',0,2,0)
        with self.assertRaises(ValueError):Policy(energy_weight=-1)


class DataAndEvaluationTests(unittest.TestCase):
    def test_scenario_roundtrip_and_tamper(self):
        env,sites,jobs,start,stop=synthetic(test_days=1)
        with tempfile.TemporaryDirectory() as d:
            save_scenario(d,env,sites,jobs,start,stop,240,start-24)
            loaded=load_scenario(d)
            np.testing.assert_array_equal(loaded[0].values,env.values)
            with open(Path(d)/'environment.npz','ab') as f:f.write(b'tamper')
            with self.assertRaises(ValueError):load_scenario(d)
    def test_violation_results_serialize(self):
        env,sites,cal=constant_problem()
        env.values[720,0,0]=25
        res=simulate([Job('j',720,725,1,model_gb=0)],sites,env,cal,Policy(risk='point'),720,744)
        json.dumps(res,allow_nan=False)
        self.assertEqual(res['daily_joint_events'][0]['violation'],True)
    def test_statistics_known_constant_difference(self):
        effect=paired_bootstrap([2,3,4],[1,2,3])
        self.assertEqual(effect['ci95'],[1,1])
        self.assertEqual(block_bootstrap([2]*28),[2,2])
        self.assertEqual(pareto_mask([[1,3],[2,2],[3,3]]).tolist(),[True,True,False])

if __name__=='__main__':unittest.main()
