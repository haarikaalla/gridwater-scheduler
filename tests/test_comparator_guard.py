import itertools
import unittest
import numpy as np
from gridwater.comparator_guard import paired_carbon_upper, historical_radius, select_guard


class ComparatorGuardTests(unittest.TestCase):
    def test_exact_shared_box_bound_at_all_vertices(self):
        d, f, radius = np.array([1., -2., .5]), np.array([.1, .3, .7]), .2
        worst = max(float(d @ np.array(c)) for c in itertools.product(*zip(np.maximum(0, f-radius), f+radius)))
        self.assertAlmostEqual(paired_carbon_upper(d, f, radius), worst)

    def test_guard_keeps_energy_budget_and_fails_closed(self):
        cfg = {'nominal_training_hours': 1., 'maximum_delay_hours': 2., 'delay_step_hours': .5,
               'deadline_hours': 4., 'pue': 1.1, 'consumptive_wue_l_per_it_kwh': 1.,
               'indirect_consumption_l_per_facility_kwh': .2}
        profiles = [{'power_limit':250, 'average_power':200, 'slowdown':1.},
                    {'power_limit':125, 'average_power':100, 'slowdown':1.5}]
        fc = np.full(96, .5); fc[50:60] = .05
        r, s, _ = select_guard(24, fc, profiles, .02, cfg, 0)
        self.assertEqual(r.start_h, 24)
        self.assertLessEqual(s['energy_kwh'], .165 + 1e-10)
        r, _, diag = select_guard(24, fc, profiles, 0, cfg, float('inf'))
        self.assertEqual(r.start_h, 24)
        self.assertEqual(diag['reason'], 'insufficient_calibration')
        r, _, _ = select_guard(24, fc, profiles, 0, cfg, 0)
        self.assertGreater(r.start_h, 24)

    def test_radius_is_causal_and_insufficient_history_is_explicit(self):
        values = np.random.default_rng(3).uniform(.1, .5, 48*30)
        radius, meta = historical_radius(values, 24*21)
        values[48*21:] = 1000
        self.assertEqual(historical_radius(values, 24*21)[0], radius)
        self.assertGreater(meta['calibration_blocks'], 19)
        self.assertTrue(np.isinf(historical_radius(values, 24)[0]))
