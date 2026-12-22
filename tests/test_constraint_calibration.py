import unittest
from dataclasses import replace
import numpy as np
from gridwater.constraint_calibration import ConstraintCalibrator
from gridwater.forecast import Calibrator
from gridwater.fixtures import synthetic
from gridwater.model import Policy
from gridwater.simulator import simulate


class ConstraintCalibrationTests(unittest.TestCase):
    def test_affine_endpoint_implication(self):
        rng=np.random.default_rng(2)
        # Arbitrary affine errors and margins: both endpoints bound every interior.
        for _ in range(100):
            b,p=rng.normal(size=2);lo,hi=.1,2.
            e=np.array([b+p*lo,b+p*hi]);m=e+rng.uniform(0,2,2)
            u=np.linspace(lo,hi,501)
            envelope=m[0]+(u-lo)/(hi-lo)*(m[1]-m[0])
            self.assertTrue(np.all(b+p*u<=envelope+1e-12))

    def test_anticorrelation_is_preserved_and_no_future_leak(self):
        rng=np.random.default_rng(5);p=1.5+rng.uniform(-.2,.2,(2400,1))
        values=np.stack([8-p,p,np.ones_like(p)*.5],axis=2)
        c=ConstraintCalibrator.fit(values,480,1920,[1.],[1.1])
        old=Calibrator.fit(values,480,1920,.05)
        _,u=c.predict(values[:2200],12);_,v=old.predict(values[:2200],12)
        self.assertTrue(np.all(u[:,:,0]+u[:,:,1]<v[:,:,0]+v[:,:,1]))
        prior=u.copy();values[2200:]+=100
        np.testing.assert_array_equal(prior,c.predict(values[:2200],12)[1])
        self.assertTrue(np.all(u[:,:,1]>=1))

    def test_streaming_matches_dense_cooperative(self):
        env,sites,jobs,start,stop=synthetic(4,days=44,jobs_per_day=8,test_days=1)
        c=Calibrator.fit(env.values,14*24,40*24,.1)
        for risk in ['point','joint']:
            a=simulate(jobs,sites,env,c,Policy(risk=risk,strategy='cooperative'),start,stop)
            b=simulate(jobs,sites,env,c,Policy(risk=risk,strategy='streaming-cooperative'),start,stop)
            self.assertEqual(a['placements'],b['placements'])
            self.assertAlmostEqual(a['summary']['total_energy_kwh'],b['summary']['total_energy_kwh'])

    def test_enforces_load_domain_and_global_outage(self):
        env,sites,jobs,start,stop=synthetic(4,days=100,jobs_per_day=4,test_days=1)
        c=ConstraintCalibrator.fit(env.values,480,1920,[.1]*3,[.11]*3)
        for strategy in ['milp','streaming-cooperative']:
            result=simulate(jobs,sites,env,c,Policy(strategy=strategy),start,stop)
            self.assertEqual(result['summary']['completed'],0)
        env.grid_cap_kw[start:stop,0]=0
        base=Calibrator.fit(env.values,480,1920,.05)
        result=simulate(jobs,sites,env,base,Policy(risk='point',strategy='streaming-cooperative'),start,stop)
        self.assertEqual(result['summary']['completed'],0)
        self.assertGreater(result['summary']['grid_violation_rate'],0)
        self.assertTrue(all(x['status']=='fixed-load-infeasible' for x in result['solver_log']))

    def test_invalid_domains_fail_closed(self):
        env,*_=synthetic(days=100)
        for lo,hi in [([.1]*3,[.1]*3),([.1]*3,[float('nan')]*3),([.1],[1.])]:
            with self.assertRaises(ValueError):ConstraintCalibrator.fit(env.values,480,1920,lo,hi)

if __name__=='__main__':unittest.main()
