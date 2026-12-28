import unittest
import numpy as np
from gridwater.stats import runtime_buffer_before
from gridwater.evaluation import issued_coverage


class EvidenceCorrections(unittest.TestCase):
    def test_job_truncated_at_stop_is_not_completed(self):
        from gridwater.fixtures import synthetic
        from gridwater.forecast import Calibrator
        from gridwater.model import Job, Policy
        from gridwater.simulator import simulate
        env, sites, _, start, _ = synthetic(seed=4, days=44, test_days=1)
        cal = Calibrator.fit(env.values, 20*24, 40*24, alpha=.1)
        job = Job('long', start, start+4, 1, actual_duration=10, model_gb=0)
        result = simulate([job], sites, env, cal, Policy(name='cutoff', risk='oracle',
                          strategy='streaming-cooperative', horizon=4), start, start+4)
        self.assertEqual(result['summary']['dispatched'], 1)
        self.assertEqual(result['summary']['completed'], 0)
        self.assertEqual(result['summary']['unfinished_at_stop'], 1)
        self.assertFalse(result['placements'][0]['deadline_met'])

    def test_runtime_ignores_unobserved_jobs(self):
        history = [{'observed_at': 9, 'predicted_duration': 2, 'actual_duration': 3},
                   {'observed_at': 11, 'predicted_duration': 2, 'actual_duration': 900}]
        buffer, meta = runtime_buffer_before(history, 10)
        self.assertEqual(buffer, 1)
        self.assertEqual(meta['calibration_count'], 1)
        history[1]['actual_duration'] = 100000
        self.assertEqual(runtime_buffer_before(history, 10)[0], buffer)
        self.assertEqual(runtime_buffer_before(history, 9)[0], 0)

    def test_coverage_evaluates_issued_wrapper(self):
        class Cal:
            def __init__(self, bias): self.bias = bias
            def predict(self, history, horizon, mode):
                p = np.ones((horizon, 1, 3))
                return p, p + self.bias
        values = np.ones((48, 1, 3))
        self.assertEqual(issued_coverage(Cal(0), values, 24, 48, 12)['path_coverage'], 1)
        self.assertEqual(issued_coverage(Cal(-.5), values, 24, 48, 12)['path_coverage'], 0)

    def test_endpoint_coverage_uses_combined_load(self):
        class Cal:
            load_min = np.array([0.])
            load_max = np.array([1.])
            def predict(self, history, horizon, mode):
                b = np.tile([2., 1., 1.], (horizon, 1, 1))
                return b, b
        a = np.tile([1., 2., 1.], (48, 1, 1))
        self.assertEqual(issued_coverage(Cal(), a, 24, 48, 12)['path_coverage'], 1)
