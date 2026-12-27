"""Unit and causality regression tests for forecasting, ACI calibration,
terminal water reservation, runtime uncertainty, robust lifecycle optimization,
and statistical helpers.
"""
import unittest
from dataclasses import replace
import numpy as np

from gridwater.adaptive_calibration import AdaptiveConstraintCalibrator
from gridwater.constraint_calibration import ConstraintCalibrator
from gridwater.fixtures import synthetic
from gridwater.forecasting import (
    FORECASTERS,
    evaluate_forecasters,
    forecast_values,
    residual_ar1_forecast,
    seasonal_ewma_forecast,
    seasonal_mean_forecast,
    seasonal_naive_forecast,
)
from gridwater.lifecycle import (
    causal_carbon_forecast,
    causal_carbon_upper_margin,
    footprint,
    select_robust_lifecycle,
)
from gridwater.model import Environment, Job, Policy, PowerMode, Site
from gridwater.simulator import simulate
from gridwater.stats import (
    causal_runtime_buffer,
    exact_sign_flip_p,
    holm_bonferroni,
    paired_comparison,
    wilson_or_clopper_pearson_ci,
)


class ForecastingTests(unittest.TestCase):
    def test_all_forecasters_causal_and_physical(self):
        env, *_ = synthetic(seed=7, days=30, jobs_per_day=4, test_days=2)
        origin = 20 * 24
        for method in FORECASTERS:
            pred = forecast_values(env.values[:origin], 12, method=method)
            self.assertEqual(pred.shape, (12, 3, 3))
            self.assertTrue(np.all(np.isfinite(pred)))
            self.assertTrue(np.all(pred[:, :, 0] >= 0.0))
            self.assertTrue(np.all(pred[:, :, 1] >= 1.0))
            self.assertTrue(np.all(pred[:, :, 2] >= 0.0))
            poisoned = env.values.copy()
            poisoned[origin:] += 5000.0
            pred2 = forecast_values(poisoned[:origin], 12, method=method)
            np.testing.assert_array_equal(pred, pred2)

    def test_seasonal_mean_reduces_noise_mae(self):
        rng = np.random.default_rng(11)
        t = np.arange(40 * 24)
        clean = np.stack([
            7 + 1.5 * np.sin(2 * np.pi * t / 24),
            1.2 + 0.05 * np.cos(2 * np.pi * t / 24),
            0.5 + 0.2 * np.sin(2 * np.pi * t / 24),
        ], axis=1)[:, None, :]
        noisy = clean + rng.normal(0, [0.5, 0.02, 0.05], size=clean.shape)
        noisy[:, :, 1] = np.maximum(1.0, noisy[:, :, 1])
        noisy[:, :, 0] = np.maximum(0.0, noisy[:, :, 0])
        noisy[:, :, 2] = np.maximum(0.0, noisy[:, :, 2])
        rows = {r["forecaster"]: r for r in evaluate_forecasters(noisy, 20 * 24, 38 * 24, horizon=12)}
        self.assertLess(rows["seasonal_mean"]["overall_mae"], rows["seasonal_naive"]["overall_mae"])

    def test_residual_ar1_tracks_positive_level_shift(self):
        values = np.ones((20 * 24, 1, 3))
        values[:, :, 0] = 5.0
        values[:, :, 1] = 1.2
        values[:, :, 2] = 0.4
        # Introduce persistent upward shift over the last 6 hours.
        values[-6:, 0, 0] = 8.0
        naive = seasonal_naive_forecast(values, 6)
        ar1 = residual_ar1_forecast(values, 6)
        self.assertGreater(float(ar1[0, 0, 0]), float(naive[0, 0, 0]))

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            seasonal_mean_forecast(np.ones((10, 1, 3)), 6, period=24)
        with self.assertRaises(ValueError):
            seasonal_ewma_forecast(np.ones((48, 1, 3)), 6, decay=1.5)
        with self.assertRaises(ValueError):
            forecast_values(np.ones((48, 1, 3)), 6, method="nonexistent")


class AdaptiveCalibrationTests(unittest.TestCase):
    def test_stateless_causality_and_poison_immunity(self):
        env, sites, jobs, start, stop = synthetic(seed=3, days=60, jobs_per_day=8, test_days=6)
        kw = max(j.kw_per_gpu for j in jobs)
        cal = AdaptiveConstraintCalibrator.fit(
            env.values, 20 * 24, 48 * 24,
            [s.idle_kw for s in sites],
            [s.idle_kw + s.gpus * kw for s in sites],
            alpha=0.05, cal_horizon=12, forecaster="residual_ar1", gamma=0.05,
        )
        p1, u1 = cal.predict(env.values[:start + 24], 12)
        # Mutate future after origin and call again — must be bitwise identical.
        poisoned = env.values.copy()
        poisoned[start + 24:] = 999.0
        p2, u2 = cal.predict(poisoned[:start + 24], 12)
        np.testing.assert_array_equal(p1, p2)
        np.testing.assert_array_equal(u1, u2)
        # Calling again on original after poisoned query must remain identical.
        p3, u3 = cal.predict(env.values[:start + 24], 12)
        np.testing.assert_array_equal(u1, u3)

    def test_aci_tightens_after_shift_miscoverage(self):
        env, sites, jobs, start, stop = synthetic(seed=9, days=70, jobs_per_day=6, test_days=14)
        # Sustained upward ramp defeats one-day persistence and causes repeated miscoverage.
        ramp = np.linspace(0.0, 14.0, stop - start)[:, None]
        env.values[start:stop, :, 0] += ramp
        kw = max(j.kw_per_gpu for j in jobs)
        cal = AdaptiveConstraintCalibrator.fit(
            env.values, 20 * 24, 48 * 24,
            [s.idle_kw for s in sites],
            [s.idle_kw + s.gpus * kw for s in sites],
            alpha=0.10, cal_horizon=12, forecaster="seasonal_naive", gamma=0.05, window_blocks=20,
        )
        ev = cal.evaluate(env.values, start, stop)
        # Compare final alpha_t against initial alpha_t after repeated drift miscoverage.
        self.assertLess(ev["alpha_trajectory"][-1], ev["alpha_trajectory"][0])
        self.assertGreaterEqual(ev["mean_q"], cal.q - 1e-12)

    def test_works_with_milp_and_streaming(self):
        env, sites, jobs, start, stop = synthetic(seed=5, days=50, jobs_per_day=6, test_days=2)
        kw = max(j.kw_per_gpu for j in jobs)
        cal = AdaptiveConstraintCalibrator.fit(
            env.values, 16 * 24, 44 * 24,
            [s.idle_kw for s in sites],
            [s.idle_kw + s.gpus * kw for s in sites],
            alpha=0.05, cal_horizon=12, forecaster="seasonal_ewma", gamma=0.05,
        )
        r_milp = simulate(jobs, sites, env, cal, Policy(strategy="milp", risk="joint", horizon=12), start, stop)
        r_stream = simulate(jobs, sites, env, cal, Policy(strategy="streaming-cooperative", risk="joint", horizon=12), start, stop)
        self.assertGreaterEqual(r_milp["summary"]["completed"], 0)
        self.assertGreaterEqual(r_stream["summary"]["completed"], 0)
        self.assertEqual(r_milp["summary"]["solver_failures"], 0)

    def test_affine_envelope_monotonicity(self):
        env, sites, jobs, *_ = synthetic(seed=1, days=50)
        kw = max(j.kw_per_gpu for j in jobs)
        lo = [s.idle_kw for s in sites]
        hi = [s.idle_kw + s.gpus * kw for s in sites]
        cal = AdaptiveConstraintCalibrator.fit(env.values, 16 * 24, 40 * 24, lo, hi, cal_horizon=12)
        point, bound = cal.predict(env.values[:42 * 24], 12)
        self.assertTrue(np.all(bound[:, :, 1] >= point[:, :, 1] - 1e-12))
        self.assertTrue(np.all(bound[:, :, 1] >= 1.0 - 1e-12))
        self.assertTrue(np.all(bound[:, :, 2] >= point[:, :, 2] - 1e-12))


class TerminalWaterAndRuntimeTests(unittest.TestCase):
    def _flat_env(self, days=30, water_budget=12.0):
        v = np.ones((days * 24, 1, 3))
        v[:, 0, 0] = 5.0
        v[:, 0, 1] = 1.1
        v[:, 0, 2] = 1.0  # 1 L per IT kWh
        a = np.ones((days * 24, 1))
        env = Environment(v, a * 20, a * 0.2, a * 0.1, a * 0.1)
        site = Site("only", gpus=2, memory_gb=32, idle_kw=0.4, daily_water_l=water_budget, load_gb_per_slot=4)
        cal = ConstraintCalibrator.fit(v, 10 * 24, 24 * 24, [0.4], [2.4], alpha=0.1)
        return env, [site], cal

    def test_terminal_water_reserves_day_end_idle(self):
        # Daily idle water = 24 * 0.4 * 1.0 = 9.6 L.
        # Budget = 10.0 L -> only 0.4 L truly left for jobs!
        # A 1-hour 1 kW job uses 1.0 L > 0.4 L.
        # Without terminal reservation (horizon=6), the optimizer sees only 2.4 L idle and admits the job -> day-end violation!
        # With terminal reservation, it reserves full 9.6 L idle and rejects the job -> zero water violation!
        env, sites, cal = self._flat_env(water_budget=10.0)
        start = 26 * 24
        job = Job("early", start, start + 4, 1, gpus=1, kw_per_gpu=1.0, model_gb=0.0)
        for strat in ("milp", "streaming-cooperative"):
            no_term = simulate([job], sites, env, cal,
                               Policy(strategy=strat, horizon=6, reserve_terminal_water=False),
                               start, start + 24)
            with_term = simulate([job], sites, env, cal,
                                 Policy(strategy=strat, horizon=6, reserve_terminal_water=True),
                                 start, start + 24)
            self.assertEqual(no_term["summary"]["completed"], 1)
            self.assertGreater(no_term["summary"]["water_violation_rate"], 0.0)
            self.assertEqual(with_term["summary"]["completed"], 0)
            self.assertEqual(with_term["summary"]["water_violation_rate"], 0.0)

    def test_runtime_overrun_and_buffer(self):
        env, sites, cal = self._flat_env(water_budget=100.0)
        start = 26 * 24
        # Predicted duration 2, actual duration 4, deadline start + 5.
        job = Job("overrun-job", start, start + 5, 2, actual_duration=4, gpus=1, kw_per_gpu=0.5, model_gb=0.0)
        res = simulate([job], sites, env, cal, Policy(risk="point", horizon=8), start, start + 24)
        self.assertEqual(res["summary"]["completed"], 1)
        self.assertEqual(res["summary"]["overrun_jobs"], 1)
        self.assertEqual(res["summary"]["overrun_slots"], 2)
        self.assertEqual(res["placements"][0]["end"], start + 4)
        self.assertEqual(res["placements"][0]["planned_end"], start + 2)
        self.assertTrue(res["placements"][0]["deadline_met"])
        # Now with buffer=2, planned_end covers actual_end -> zero overrun slots!
        res_buf = simulate([job], sites, env, cal,
                           Policy(risk="point", horizon=8, runtime_buffer_slots=2), start, start + 24)
        self.assertEqual(res_buf["summary"]["completed"], 1)
        self.assertEqual(res_buf["summary"]["overrun_jobs"], 0)
        self.assertEqual(res_buf["summary"]["overrun_slots"], 0)
        # Actual IT energy must equal 24h idle + 4h * 0.5 kW = 9.6 + 2.0 = 11.6 kWh (buffer not billed!)
        self.assertAlmostEqual(res_buf["summary"]["it_kwh"], 11.6)


class RobustLifecycleAndStatsTests(unittest.TestCase):
    def test_causal_carbon_methods_immune_to_future(self):
        rng = np.random.default_rng(42)
        series = 0.2 + 0.05 * np.sin(2 * np.pi * np.arange(96) / 48) + rng.uniform(0, 0.02, 96)
        poisoned = series.copy()
        poisoned[48:] = 9.99
        for method in ("persistence", "damped_persistence", "ewma_hybrid"):
            f1 = causal_carbon_forecast(series, 24.0, method=method)
            f2 = causal_carbon_forecast(poisoned, 24.0, method=method)
            np.testing.assert_array_equal(f1[48:], f2[48:])
            m1 = causal_carbon_upper_margin(series, 24.0, method=method)
            m2 = causal_carbon_upper_margin(poisoned, 24.0, method=method)
            self.assertEqual(m1, m2)
            self.assertGreaterEqual(m1, 0.0)

    def test_robust_lifecycle_respects_water_and_carbon_tradeoff(self):
        profiles = [
            {"power_limit": 250, "average_power": 200.0, "slowdown": 1.0},
            {"power_limit": 125, "average_power": 100.0, "slowdown": 1.25},
        ]
        cfg = {
            "nominal_training_hours": 1.0,
            "deadline_hours": 6.0,
            "maximum_delay_hours": 4.0,
            "delay_step_hours": 0.5,
            "pue": 1.1,
            "consumptive_wue_l_per_it_kwh": 1.15,
            "indirect_consumption_l_per_facility_kwh": 0.5,
        }
        forecast = np.full(96, 0.2)
        # Drop carbon sharply at +2h while spiking WUE at +2h -> tests non-proportional trade-off.
        forecast[52:56] = 0.05
        water_series = np.full(96, 0.5)
        water_series[52:56] = 5.0
        r, s = select_robust_lifecycle(24.0, forecast, profiles, 0.02, cfg,
                                       carbon_upper_margin=0.05, water_series=water_series)
        # High water at +2h must prevent deferring into the spiked-WUE window.
        self.assertEqual(r.start_h, 24.0)
        self.assertEqual(r.mode, "125W")

    def test_stats_helpers(self):
        self.assertEqual(exact_sign_flip_p([1, 1, 1, 1, 1, 1]), 2 / 64)
        self.assertEqual(exact_sign_flip_p([0, 0, 0, 0]), 1.0)
        adj = holm_bonferroni([0.01, 0.04, 0.2])
        self.assertAlmostEqual(adj[0], 0.03)
        self.assertAlmostEqual(adj[1], 0.08)
        self.assertAlmostEqual(adj[2], 0.20)
        lo, hi = wilson_or_clopper_pearson_ci([False] * 10)
        self.assertEqual(lo, 0.0)
        self.assertTrue(0.25 < hi < 0.35)
        pc = paired_comparison([3, 4, 5, 6], [1, 2, 3, 4])
        self.assertEqual(pc["mean_difference"], 2.0)
        self.assertEqual(pc["ci95_low"], 2.0)
        self.assertEqual(pc["ci95_high"], 2.0)
        self.assertEqual(causal_runtime_buffer([-1, 0, 0, 1, 2, 2, 3], alpha=0.1), 3)
        self.assertEqual(causal_runtime_buffer([], alpha=0.1), 0)


if __name__ == "__main__":
    unittest.main()
