import unittest
import numpy as np
from gridwater.fixtures import synthetic
from gridwater.research import ResearchCalibrator, water_accounting, scarcity_budget


class ResearchTests(unittest.TestCase):
    def test_family_sample_size_fails_closed(self):
        env, *_ = synthetic(days=44)
        with self.assertRaises(ValueError):
            ResearchCalibrator.fit_variant(env.values, 14*24, 40*24, .05, 'family-budgets')

    def test_online_prediction_never_uses_future(self):
        env, *_ = synthetic(days=100)
        cal = ResearchCalibrator.fit_variant(env.values, 20*24, 80*24, .05, 'rolling-joint')
        original = cal.predict(env.values[:90*24], 12)[1]
        env.values[90*24:] += 100
        np.testing.assert_array_equal(original, cal.predict(env.values[:90*24], 12)[1])

    def test_cvar_tail_cannot_tighten_quantile(self):
        env, *_ = synthetic(days=100)
        joint = ResearchCalibrator.fit_variant(env.values,480,1920,.05,'joint')
        tail = ResearchCalibrator.fit_variant(env.values,480,1920,.05,'score-cvar')
        self.assertGreaterEqual(tail.q,joint.q)

    def test_water_boundaries(self):
        x=water_accounting(10,1.2,.5,2,.8,3)
        self.assertEqual(x['direct_consumption_l'],5)
        self.assertEqual(x['indirect_consumption_l'],24)
        self.assertEqual(x['direct_withdrawal_l'],8)
        self.assertEqual(x['indirect_withdrawal_l'],36)
        with self.assertRaises(ValueError):water_accounting(10,1.2,.5,2,.1)
        self.assertIsNone(water_accounting(10,1.2,.5,2)['direct_withdrawal_l'])

    def test_budget_monotonic_and_invalid_missing(self):
        for rule in ['reciprocal','linear']:
            self.assertGreater(scarcity_budget(10,1,rule),scarcity_budget(10,5,rule))
        for score in [-9999,float('nan'),6]:
            with self.assertRaises(ValueError):scarcity_budget(10,score)


if __name__ == '__main__':unittest.main()
