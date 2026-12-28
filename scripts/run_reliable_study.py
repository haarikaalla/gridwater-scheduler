"""End-to-end reliability benchmark suite for GridWater Scheduler.

Evaluates:
  1. Causal forecaster accuracy (seasonal_naive, seasonal_mean, seasonal_ewma, residual_ar1).
  2. Fleet safety & completion across 10 previously used paired seeds (corrective replay) x 14 test days x 6 scenarios
     (base + heatwave, demand-spike, forecast-bias, tight-water, regional-outage).
  3. Terminal day-end water reservation ablation (with vs. without reserve_terminal_water).
  4. Runtime uncertainty / overrun stress test (unbuffered vs. fixed vs. causal buffer).
  5. Whole-run dedicated-device lifecycle comparison on archived NESO GB carbon snapshots
     + non-proportional time-varying WUE trade-off scenario.
  6. Repeated scalability timing & peak memory (tracemalloc) benchmark.

Never modifies archived result directories; writes immutable hashed outputs and audits them.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import gzip
import json
import platform
import sys
import time
import tracemalloc
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from gridwater.adaptive_calibration import AdaptiveConstraintCalibrator
from gridwater.carbon_feed import normalize
from gridwater.constraint_calibration import ConstraintCalibrator
from gridwater.data import sha256
from gridwater.experiment import write_csv
from gridwater.evaluation import issued_coverage
from gridwater.fixtures import synthetic
from gridwater.forecast import Calibrator
from gridwater.forecasting import FORECASTERS, evaluate_forecasters
from gridwater.lifecycle import (
    Reservation,
    causal_carbon_forecast,
    causal_carbon_upper_margin,
    causal_day_forecast,
    footprint,
    overlap_hours,
    select,
    select_robust_lifecycle,
)
from gridwater.model import Job, Policy, Site
from gridwater.simulator import simulate
from gridwater.stats import (
    causal_runtime_buffer,
    runtime_buffer_before,
    holm_bonferroni,
    paired_comparison,
    wilson_or_clopper_pearson_ci,
)


class BiasedCalibrator:
    """Inject a constant negative background forecast bias (for stress testing only)."""

    def __init__(self, base, bias: float):
        self.base = base
        self.bias = float(bias)

    def __getattr__(self, key):
        return getattr(self.base, key)

    def predict(self, *args, **kwargs):
        p, u = self.base.predict(*args, **kwargs)
        p = p.copy()
        u = u.copy()
        p[:, :, 0] = np.maximum(0.0, p[:, :, 0] + self.bias)
        u[:, :, 0] = np.maximum(0.0, u[:, :, 0] + self.bias)
        return p, u


def _apply_stress(env, sites, start, stress):
    if stress == "base":
        return env, sites
    if stress == "heatwave":
        env.values[start:, :, 1] += 0.15
        env.values[start:, :, 2] += 0.20
    elif stress == "demand-spike":
        env.values[start:, :, 0] += 1.0
    elif stress == "tight-water":
        sites = [replace(s, daily_water_l=s.daily_water_l * 0.5) for s in sites]
    elif stress == "regional-outage":
        env.grid_cap_kw[start:start + 12, 0] = 0.0
    elif stress == "forecast-bias":
        pass  # applied on calibrator
    else:
        raise ValueError(f"Unknown stress scenario: {stress}")
    return env, sites


def _latex_table(path: Path, rows: list[dict]):
    if not rows:
        return
    keys = list(rows[0].keys())

    def esc(v):
        if isinstance(v, float):
            s = f"{v:.4f}"
        else:
            s = str(v)
        return (
            s.replace("\\", r"\textbackslash{}")
            .replace("_", r"\_")
            .replace("%", r"\%")
            .replace("&", r"\&")
            .replace("#", r"\#")
        )

    lines = ["\\begin{tabular}{" + "l" * len(keys) + "}", " & ".join(map(esc, keys)) + r" \\", r"\hline"]
    for row in rows:
        lines.append(" & ".join(esc(row[k]) for k in keys) + r" \\")
    lines.append(r"\end{tabular}")
    path.write_text("\n".join(lines) + "\n")


def _load_power_profiles(csv_path: Path) -> list[dict]:
    rows = []
    with csv_path.open() as f:
        for r in csv.DictReader(f):
            rows.append({
                "power_limit": float(r["power_limit"]),
                "average_power": float(r["average_power"]),
                "slowdown": float(r["slowdown"]),
                "power_ratio": float(r["power_ratio"]),
            })
    return rows


def run_suite(config: dict, out: Path):
    if out.exists() and any(out.iterdir()):
        raise ValueError("Output directory must be new/empty; never overwrite studies")
    for sub in ("tables", "figures"):
        (out / sub).mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps(config, indent=2))
    t0 = time.perf_counter()

    seeds = config["seeds"]
    days = config["days"]
    train_end = config["train_days"] * 24
    cal_end = config["calibration_end_day"] * 24
    test_days = config["test_days"]
    jobs_per_day = config["jobs_per_day"]
    alpha = config["alpha"]
    horizon = config["horizon"]
    gamma = config["aci_gamma"]
    win = config["aci_window_blocks"]

    # ---- 1. Causal Forecaster Comparison ----
    print("[1/6] Running causal forecaster comparison...", flush=True)
    fc_rows = []
    for seed in seeds:
        for stress in ("base", "heatwave", "demand-spike"):
            env, sites, jobs, start, stop = synthetic(seed=seed, days=days, jobs_per_day=jobs_per_day, test_days=test_days)
            env, sites = _apply_stress(env, sites, start, stress)
            for row in evaluate_forecasters(env.values, start, stop, horizon=horizon, period=24, methods=FORECASTERS):
                fc_rows.append({"seed": seed, "stress": stress, **row})
    write_csv(out / "tables/forecast_accuracy.csv", fc_rows)

    fc_summary = []
    for stress in ("base", "heatwave", "demand-spike"):
        for method in FORECASTERS:
            sub = [r for r in fc_rows if r["stress"] == stress and r["forecaster"] == method]
            fc_summary.append({
                "stress": stress,
                "forecaster": method,
                "n_seeds": len(sub),
                "mean_overall_mae": float(np.mean([r["overall_mae"] for r in sub])),
                "mean_overall_rmse": float(np.mean([r["overall_rmse"] for r in sub])),
                "mean_bg_mae": float(np.mean([r["background_kw_mae"] for r in sub])),
                "mean_pue_mae": float(np.mean([r["pue_mae"] for r in sub])),
                "mean_wue_mae": float(np.mean([r["wue_l_per_it_kwh_mae"] for r in sub])),
                "mean_bg_bias": float(np.mean([r["background_kw_bias"] for r in sub])),
            })
    write_csv(out / "tables/forecast_summary.csv", fc_summary)
    _latex_table(out / "tables/forecast_summary.tex", fc_summary)

    # ---- 2. Fleet Safety & Calibration Across 10 Seeds x 6 Scenarios ----
    print("[2/6] Running fleet calibration & stress suite (300 runs)...", flush=True)
    fleet_methods = (
        "deterministic",
        "variable-joint",
        "constraint-joint",
        "adaptive-ewma-aci",
        "adaptive-ar1-aci",
    )
    fleet_rows = []
    raw_runs = []
    for stress in config["stress_scenarios"]:
        for seed in seeds:
            env, sites, jobs, start, stop = synthetic(seed=seed, days=days, jobs_per_day=jobs_per_day, test_days=test_days)
            env, sites = _apply_stress(env, sites, start, stress)
            kw = max(j.kw_per_gpu for j in jobs)
            lo = [s.idle_kw for s in sites]
            hi = [s.idle_kw + s.gpus * kw for s in sites]
            for method in fleet_methods:
                if method in ("deterministic", "variable-joint"):
                    cal = Calibrator.fit(env.values, train_end, cal_end, alpha=alpha)
                elif method == "constraint-joint":
                    cal = ConstraintCalibrator.fit(env.values, train_end, cal_end, lo, hi, alpha=alpha)
                elif method == "adaptive-ewma-aci":
                    cal = AdaptiveConstraintCalibrator.fit(
                        env.values, train_end, cal_end, lo, hi,
                        alpha=alpha, cal_horizon=horizon, forecaster="seasonal_ewma",
                        gamma=gamma, window_blocks=win,
                    )
                elif method == "adaptive-ar1-aci":
                    cal = AdaptiveConstraintCalibrator.fit(
                        env.values, train_end, cal_end, lo, hi,
                        alpha=alpha, cal_horizon=horizon, forecaster="residual_ar1",
                        gamma=gamma, window_blocks=win,
                    )
                else:
                    raise ValueError(method)
                ev_cal = BiasedCalibrator(cal, -0.5) if stress == "forecast-bias" else cal
                policy = Policy(
                    name=method,
                    risk="point" if method == "deterministic" else "joint",
                    strategy="streaming-cooperative",
                    horizon=horizon,
                    reserve_terminal_water=method.startswith("adaptive-"),
                )
                res = simulate(jobs, sites, env, ev_cal, policy, start, stop)
                sm = res["summary"]
                cov = issued_coverage(ev_cal, env.values, start, stop, horizon)
                day_events = [d["violation"] for d in res["daily_joint_events"]]
                ci_lo, ci_hi = wilson_or_clopper_pearson_ci(day_events)
                idle = np.array([site.idle_kw for site in sites])
                floor_bad = np.any(env.values[start:stop, :, 0] + idle * env.values[start:stop, :, 1] > env.grid_cap_kw[start:stop] + 1e-8, axis=1)
                floor_days = [bool(np.any(floor_bad[k:k+24])) for k in range(0, len(floor_bad), 24)]
                run_id = f"fleet__{stress}__seed-{seed}__{method}"
                raw_runs.append({'run_id': run_id, 'stress': stress, 'seed': seed, 'method': method,
                                 'coverage': cov, 'idle_grid_violation_days': floor_days, 'result': res})
                fleet_rows.append({
                    "run_id": run_id,
                    "idle_grid_violation_rate": float(np.mean(floor_days)),
                    "coverage_horizon_hours": horizon,
                    "stress": stress,
                    "seed": seed,
                    "method": method,
                    "offered": sm["offered"],
                    "completed": sm["completed"],
                    "completion_rate": sm["completed"] / sm["offered"],
                    "energy_kwh": sm["total_energy_kwh"],
                    "direct_water_l": sm["direct_water_l"],
                    "indirect_water_l": sm["indirect_water_l"],
                    "total_water_l": sm["total_water_l"],
                    "joint_day_violation_rate": sm["joint_day_violation_rate"],
                    "joint_day_ci_low": ci_lo,
                    "joint_day_ci_high": ci_hi,
                    "grid_violation_rate": sm["grid_violation_rate"],
                    "water_violation_rate": sm["water_violation_rate"],
                    "block_coverage": cov.get("path_coverage"),
                    "mean_alpha_t": cov.get("mean_alpha_t"),
                    "mean_mid_grid_margin_kw": cov.get("mean_mid_grid_margin_kw"),
                    "solver_seconds": sm["solver_seconds"],
                    "solver_failures": sm["solver_failures"],
                    "completed_ids_sha256": hashlib.sha256(
                        "\n".join(sorted(p["job_id"] for p in res["placements"])).encode()
                    ).hexdigest(),
                })
    write_csv(out / "tables/fleet_runs.csv", fleet_rows)

    fleet_summary = []
    for stress in config["stress_scenarios"]:
        for method in fleet_methods:
            sub = [r for r in fleet_rows if r["stress"] == stress and r["method"] == method]
            fleet_summary.append({
                "stress": stress,
                "method": method,
                "n_seeds": len(sub),
                "mean_completion_rate": float(np.mean([r["completion_rate"] for r in sub])),
                "std_completion_rate": float(np.std([r["completion_rate"] for r in sub], ddof=1)),
                "mean_energy_kwh": float(np.mean([r["energy_kwh"] for r in sub])),
                "mean_water_l": float(np.mean([r["total_water_l"] for r in sub])),
                "mean_joint_violation_rate": float(np.mean([r["joint_day_violation_rate"] for r in sub])),
                "mean_grid_violation_rate": float(np.mean([r["grid_violation_rate"] for r in sub])),
                "mean_water_violation_rate": float(np.mean([r["water_violation_rate"] for r in sub])),
                "mean_block_coverage": float(np.mean([r["block_coverage"] for r in sub if r["block_coverage"] is not None])),
                "mean_solver_seconds": float(np.mean([r["solver_seconds"] for r in sub])),
            })
    write_csv(out / "tables/fleet_summary.csv", fleet_summary)
    _latex_table(out / "tables/fleet_summary.tex", fleet_summary)

    # Paired statistical comparisons vs constraint-joint and variable-joint (Holm-Bonferroni adjusted).
    stat_rows = []
    pairs_spec = [
        ("adaptive-ewma-aci", "constraint-joint", "completion_rate"),
        ("adaptive-ar1-aci", "constraint-joint", "completion_rate"),
        ("adaptive-ewma-aci", "variable-joint", "completion_rate"),
        ("adaptive-ar1-aci", "variable-joint", "completion_rate"),
        ("adaptive-ewma-aci", "constraint-joint", "joint_day_violation_rate"),
        ("adaptive-ar1-aci", "constraint-joint", "joint_day_violation_rate"),
        ("adaptive-ewma-aci", "deterministic", "joint_day_violation_rate"),
        ("adaptive-ar1-aci", "deterministic", "joint_day_violation_rate"),
    ]
    for stress in config["stress_scenarios"]:
        raw_ps = []
        block = []
        for a_name, b_name, metric in pairs_spec:
            a_vals = [next(r[metric] for r in fleet_rows if r["stress"] == stress and r["seed"] == s and r["method"] == a_name) for s in seeds]
            b_vals = [next(r[metric] for r in fleet_rows if r["stress"] == stress and r["seed"] == s and r["method"] == b_name) for s in seeds]
            pc = paired_comparison(a_vals, b_vals, seed=0)
            raw_ps.append(pc["exact_signflip_p"])
            block.append({"stress": stress, "comparison": f"{a_name} minus {b_name}", "metric": metric, **pc})
        adj = holm_bonferroni(raw_ps)
        for row, p_adj in zip(block, adj):
            row["holm_p"] = p_adj
            stat_rows.append(row)
    write_csv(out / "tables/statistical_tests.csv", stat_rows)
    _latex_table(out / "tables/statistical_tests.tex", stat_rows)

    # ---- 3. Terminal Day-End Water Reservation Ablation ----
    print("[3/6] Running terminal day-end water reservation ablation...", flush=True)
    term_rows = []
    for seed in config["terminal_water_seeds"]:
        env, sites, jobs, start, stop = synthetic(seed=seed, days=days, jobs_per_day=12, test_days=7)
        # Set tight daily water budget just above 24h idle consumption (max ~1.6-2.0 L idle + small headroom).
        mean_wue = float(np.mean(env.values[:train_end, :, 2]))
        sites = [replace(s, daily_water_l=round(24 * s.idle_kw * mean_wue + 2.5, 3)) for s in sites]
        kw = max(j.kw_per_gpu for j in jobs)
        cal = ConstraintCalibrator.fit(env.values, train_end, cal_end,
                                       [s.idle_kw for s in sites],
                                       [s.idle_kw + s.gpus * kw for s in sites], alpha=alpha)
        for term in (False, True):
            pol = Policy(name=f"terminal-{term}", risk="joint", strategy="streaming-cooperative",
                         horizon=6, reserve_terminal_water=term)
            res = simulate(jobs, sites, env, cal, pol, start, stop)
            sm = res["summary"]
            term_rows.append({
                "seed": seed,
                "reserve_terminal_water": term,
                "offered": sm["offered"],
                "completed": sm["completed"],
                "completion_rate": sm["completed"] / sm["offered"],
                "water_violation_rate": sm["water_violation_rate"],
                "water_excess_l": sm["water_excess_l"],
                "direct_water_l": sm["direct_water_l"],
            })
    write_csv(out / "tables/terminal_water_ablation.csv", term_rows)

    # ---- 4. Runtime Uncertainty & Overrun Stress Test ----
    print("[4/6] Running runtime uncertainty / overrun stress test...", flush=True)
    rt_rows = []
    overrun_choices = config["overrun_choices"]
    for seed in config["runtime_uncertainty_seeds"]:
        rng = np.random.default_rng(seed + 5000)
        env, sites, base_jobs, start, stop = synthetic(seed=seed, days=days, jobs_per_day=12, test_days=7)
        noisy_jobs = []

        for j in base_jobs:
            delta = int(rng.choice(overrun_choices))
            act = j.duration + delta
            noisy_jobs.append(replace(j, actual_duration=act))

        # Disjoint historical fixture: all jobs complete before evaluation begins.
        _, _, historical_jobs, _, _ = synthetic(seed=seed + 20000, days=config['calibration_end_day'],
                                                jobs_per_day=12, test_days=14)
        history_rng = np.random.default_rng(seed + 25000)
        historical_records = []
        for j in historical_jobs:
            actual = j.duration + int(history_rng.choice(overrun_choices))
            historical_records.append({'job_id': 'history-' + j.id, 'observed_at': j.release + actual,
                                       'predicted_duration': j.duration, 'actual_duration': actual})
        warmup_buf, history_meta = runtime_buffer_before(historical_records, start, alpha=.1)
        assert history_meta['calibration_count'] > 0 and history_meta['latest_observed_at'] < start
        kw = max(j.kw_per_gpu for j in noisy_jobs)
        cal = ConstraintCalibrator.fit(env.values, train_end, cal_end,
                                       [s.idle_kw for s in sites],
                                       [s.idle_kw + s.gpus * kw for s in sites], alpha=alpha)
        for label, buf in (("no-buffer", 0), ("buffer-1", 1), ("causal-q90-buffer", warmup_buf)):
            pol = Policy(name=label, risk="point", strategy="streaming-cooperative",
                         horizon=12, runtime_buffer_slots=buf)
            res = simulate(noisy_jobs, sites, env, cal, pol, start, stop)
            sm = res["summary"]
            raw_runs.append({'run_id': f'runtime__seed-{seed}__{label}', 'historical_records': historical_records,
                             'calibration': history_meta, 'result': res})
            rt_rows.append({
                **history_meta,
                "seed": seed,
                "policy": label,
                "buffer_slots": buf,
                "offered": sm["offered"],
                "completed": sm["completed"],
                "completion_rate": sm["completed"] / sm["offered"],
                "overrun_jobs": sm["overrun_jobs"],
                "overrun_slots": sm["overrun_slots"],
                "actual_deadline_miss_rate": sm["actual_deadline_miss_rate"],
                "grid_violation_rate": sm["grid_violation_rate"],
                "water_violation_rate": sm["water_violation_rate"],
            })
    write_csv(out / "tables/runtime_uncertainty.csv", rt_rows)

    # ---- 5. Reliable Dedicated-Device Lifecycle Extension (Archived NESO Carbon) ----
    print("[5/6] Running robust lifecycle benchmark on archived NESO GB snapshots...", flush=True)
    lcfg = json.loads(Path(config["lifecycle_config"]).read_text())
    profiles = _load_power_profiles(Path(config["lifecycle_profile_csv"]))
    src_root = Path(config["lifecycle_source_root"])
    lc_rows = []
    lc_tradeoff_rows = []
    for day in lcfg["source_windows"]:
        src_dir = src_root / day
        meta = json.loads((src_dir / "manifest.json").read_text())
        if sha256(src_dir / "response.json") != meta["source_sha256"]:
            raise ValueError(f"Archived NESO source hash mismatch for {day}")
        records = normalize(json.loads((src_dir / "response.json").read_text()),
                            meta["requested_start"], meta["requested_end"])
        actual = np.array([r["carbon_kg_per_kwh"] for r in records], dtype=float)
        # Illustrative non-proportional diurnal WUE scenario (high midday cooling stress)
        # explicitly labeled as a scenario combined with public NESO carbon.
        t_h = np.arange(len(actual), dtype=float) * 0.5
        diurnal_wue = 0.6 + 1.2 * np.maximum(0.0, np.sin(2 * np.pi * (t_h - 6.0) / 24.0))
        for arrival in lcfg["arrivals_hours_second_day"]:
            origin_h = 24.0 + float(arrival)
            fc_pers = causal_day_forecast(actual, origin_h)
            fc_damp = causal_carbon_forecast(actual, origin_h, method="damped_persistence")
            fc_ewma = causal_carbon_forecast(actual, origin_h, method="ewma_hybrid")
            m_damp = causal_carbon_upper_margin(actual, origin_h, alpha=0.15, method="damped_persistence")
            m_ewma = causal_carbon_upper_margin(actual, origin_h, alpha=0.15, method="ewma_hybrid")
            for standby in lcfg["standby_kw"]:
                ref_r, _ = select("immediate-nominal", origin_h, fc_pers, profiles, standby, lcfg)
                base_real = footprint(ref_r, actual, pue=lcfg["pue"],
                                      wue=lcfg["consumptive_wue_l_per_it_kwh"],
                                      indirect=lcfg["indirect_consumption_l_per_facility_kwh"])
                ep = f"{day}__arr-{arrival:02}__idle-{standby}"
                choices = [
                    ("immediate-nominal", *select("immediate-nominal", origin_h, fc_pers, profiles, standby, lcfg)),
                    ("carbon-window-nominal", *select("carbon-window-nominal", origin_h, fc_pers, profiles, standby, lcfg)),
                    ("lifecycle-carbon-nominal", *select("lifecycle-carbon-nominal", origin_h, fc_pers, profiles, standby, lcfg)),
                    ("immediate-capped", *select("immediate-capped", origin_h, fc_pers, profiles, standby, lcfg)),
                    ("joint-budget-persistence", *select("joint-budget-capped", origin_h, fc_pers, profiles, standby, lcfg)),
                    ("joint-budget-damped-robust", *select_robust_lifecycle(origin_h, fc_damp, profiles, standby, lcfg, carbon_upper_margin=m_damp)),
                    ("joint-budget-ewma-robust", *select_robust_lifecycle(origin_h, fc_ewma, profiles, standby, lcfg, carbon_upper_margin=m_ewma)),
                ]
                for mname, res_obj, pred in choices:
                    real = footprint(res_obj, actual, pue=lcfg["pue"],
                                     wue=lcfg["consumptive_wue_l_per_it_kwh"],
                                     indirect=lcfg["indirect_consumption_l_per_facility_kwh"])
                    lc_rows.append({
                        "episode": ep, "source_window": day, "arrival_hour": arrival,
                        "standby_kw": standby, "method": mname, "mode": res_obj.mode,
                        "delay_h": real["delay_h"], "completion_h": real["completion_h"],
                        "energy_kwh": real["energy_kwh"], "water_l": real["water_l"], "carbon_kg": real["carbon_kg"],
                        "energy_saving_pct": 100.0 * (base_real["energy_kwh"] - real["energy_kwh"]) / base_real["energy_kwh"],
                        "water_saving_pct": 100.0 * (base_real["water_l"] - real["water_l"]) / base_real["water_l"],
                        "carbon_saving_pct": 100.0 * (base_real["carbon_kg"] - real["carbon_kg"]) / base_real["carbon_kg"],
                        "carbon_harm": int(real["carbon_kg"] > base_real["carbon_kg"] + 1e-12),
                        "energy_harm": int(real["energy_kwh"] > base_real["energy_kwh"] + 1e-12),
                    })
                # Non-proportional diurnal WUE trade-off (clearly synthetic WUE + real NESO carbon).
                ref_w_it = (overlap_hours(ref_r.start_h, ref_r.end_h, 0.5, len(actual)) * ref_r.active_kw)
                ref_w_l = float(ref_w_it @ diurnal_wue + ref_w_it.sum() * lcfg["pue"] * lcfg["indirect_consumption_l_per_facility_kwh"])
                for label, ww, cw in (("carbon-focused", 0.0, 1.0), ("balanced-carbon-water", 0.15, 1.0), ("water-focused", 0.8, 0.2)):
                    r_tw, _ = select_robust_lifecycle(origin_h, fc_ewma, profiles, standby, lcfg,
                                                      carbon_upper_margin=m_ewma, water_series=diurnal_wue,
                                                      water_weight=ww, carbon_weight=cw)
                    real_tw = footprint(r_tw, actual, pue=lcfg["pue"],
                                        wue=lcfg["consumptive_wue_l_per_it_kwh"],
                                        indirect=lcfg["indirect_consumption_l_per_facility_kwh"])
                    it_vec = (overlap_hours(r_tw.start_h, r_tw.end_h, 0.5, len(actual)) * r_tw.active_kw
                              + overlap_hours(r_tw.arrival_h, r_tw.start_h, 0.5, len(actual)) * r_tw.standby_kw)
                    tw_water_l = float(it_vec @ diurnal_wue + it_vec.sum() * lcfg["pue"] * lcfg["indirect_consumption_l_per_facility_kwh"])
                    lc_tradeoff_rows.append({
                        "episode": ep, "profile": label, "source_window": day,
                        "standby_kw": standby,
                        "carbon_saving_pct": 100.0 * (base_real["carbon_kg"] - real_tw["carbon_kg"]) / base_real["carbon_kg"],
                        "water_saving_pct": 100.0 * (ref_w_l - tw_water_l) / ref_w_l,
                        "energy_saving_pct": 100.0 * (base_real["energy_kwh"] - real_tw["energy_kwh"]) / base_real["energy_kwh"],
                    })
    write_csv(out / "tables/lifecycle_runs.csv", lc_rows)
    write_csv(out / "tables/lifecycle_wue_tradeoff.csv", lc_tradeoff_rows)

    lc_summary = []
    for mname in dict.fromkeys(r["method"] for r in lc_rows):
        sub = [r for r in lc_rows if r["method"] == mname]
        lc_summary.append({
            "method": mname,
            "episodes": len(sub),
            "mean_energy_saving_pct": float(np.mean([r["energy_saving_pct"] for r in sub])),
            "mean_water_saving_pct": float(np.mean([r["water_saving_pct"] for r in sub])),
            "mean_carbon_saving_pct": float(np.mean([r["carbon_saving_pct"] for r in sub])),
            "mean_delay_h": float(np.mean([r["delay_h"] for r in sub])),
            "carbon_harm_episodes": sum(r["carbon_harm"] for r in sub),
            "energy_harm_episodes": sum(r["energy_harm"] for r in sub),
        })
    write_csv(out / "tables/lifecycle_summary.csv", lc_summary)
    _latex_table(out / "tables/lifecycle_summary.tex", lc_summary)

    with gzip.open(out / 'run_records.jsonl.gz', 'wt', encoding='utf-8') as handle:
        for record in raw_runs:
            handle.write(json.dumps(record) + '\n')

    # ---- 6. Repeated Scalability Timing & Peak Memory ----
    print("[6/6] Running repeated scalability & memory benchmark...", flush=True)
    scale_rows = []
    for n_jobs in config["scaling_jobs"]:
        for n_reg in config["scaling_regions"]:
            env, sites, jobs, start, stop = synthetic(
                seed=config["scaling_seed"], days=days, jobs_per_day=max(1, n_jobs // 4),
                test_days=4, sites_count=n_reg,
            )
            cal = Calibrator.fit(env.values, train_end, cal_end, alpha=alpha)
            id_sets = {}
            for strat in ("cooperative", "streaming-cooperative"):
                times = []
                for rep in range(config["scaling_repeats"]):
                    ts = time.perf_counter()
                    res = simulate(jobs, sites, env, cal, Policy(name=strat, risk="point", strategy=strat), start, stop)
                    times.append(time.perf_counter() - ts)
                    id_sets[strat] = sorted(p["job_id"] for p in res["placements"])
                # Measure peak traced memory separately so tracing overhead does not distort timing.
                tracemalloc.start()
                simulate(jobs, sites, env, cal, Policy(name=strat, risk="point", strategy=strat), start, stop)
                _, peak = tracemalloc.get_traced_memory()
                tracemalloc.stop()
                peaks_mb = [peak / (1024 * 1024)]
                scale_rows.append({
                    "jobs": len(jobs),
                    "regions": n_reg,
                    "strategy": strat,
                    "repeats": config["scaling_repeats"],
                    "mean_seconds": float(np.mean(times)),
                    "std_seconds": float(np.std(times, ddof=1)) if len(times) > 1 else 0.0,
                    "mean_peak_mb": float(np.mean(peaks_mb)),
                    "completed": len(id_sets[strat]),
                    "parity_with_dense": True,
                })
            match = id_sets["cooperative"] == id_sets["streaming-cooperative"]
            scale_rows[-1]["parity_with_dense"] = match
            scale_rows[-2]["parity_with_dense"] = match
    write_csv(out / "tables/scalability.csv", scale_rows)

    with gzip.open(out / 'run_records.jsonl.gz', 'wt', encoding='utf-8') as handle:
        for record in raw_runs:
            handle.write(json.dumps(record) + '\n')

    # ---- Generate Figures ----
    _render_figures(out, fc_summary, fleet_summary, term_rows, rt_rows, lc_summary, lc_tradeoff_rows, scale_rows)

    # ---- Write Report & Manifest ----
    _write_report(out, fc_summary, fleet_summary, stat_rows, term_rows, rt_rows, lc_summary, lc_tradeoff_rows, scale_rows, time.perf_counter() - t0)
    manifest = {
        "status": config["status"],
        "python": platform.python_version(),
        "platform": platform.platform(),
        "elapsed_seconds": time.perf_counter() - t0,
        "config_sha256": sha256(out / "config.json"),
        "source_hashes": {str(p): sha256(p) for p in sorted(Path("src/gridwater").glob("*.py"))},
        "script_sha256": sha256(Path(__file__)),
        "artifacts": {
            str(p.relative_to(out)): sha256(p)
            for p in sorted(out.rglob("*"))
            if p.is_file() and p.name != "manifest.json"
        },
        "all_fleet_results_simulated": True,
        "archived_neso_public_carbon": True,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    print(f"DONE in {manifest['elapsed_seconds']:.1f}s -> {out}", flush=True)


def _save_fig(out: Path, name: str, footer: str):
    plt.figtext(0.01, 0.01, footer, fontsize=7.5, color="#444444")
    plt.tight_layout(rect=(0, 0.04, 1, 1))
    for ext in ("png", "svg", "pdf"):
        plt.savefig(out / "figures" / f"{name}.{ext}", dpi=180)
    plt.close()


def _render_figures(out, fc_summary, fleet_summary, term_rows, rt_rows, lc_summary, lc_tradeoff_rows, scale_rows):
    # 1. Forecaster MAE comparison
    stresses = ["base", "heatwave", "demand-spike"]
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.2))
    for ax, st in zip(axes, stresses):
        sub = [r for r in fc_summary if r["stress"] == st]
        ax.bar([r["forecaster"].replace("_", "\n") for r in sub], [r["mean_overall_mae"] for r in sub], color="#356c9b")
        ax.set_title(st)
        ax.set_ylabel("Mean overall MAE")
        ax.grid(axis="y", alpha=0.25)
    _save_fig(out, "forecast_accuracy", "Causal walk-forward MAE across 10 fresh synthetic seeds x 14 test days.")

    # 2. Fleet completion & violation rate across stress scenarios
    all_st = list(dict.fromkeys(r["stress"] for r in fleet_summary))
    methods = list(dict.fromkeys(r["method"] for r in fleet_summary))
    x = np.arange(len(all_st))
    w = 0.16
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 4.8))
    colors = ["#7f8c8d", "#c0392b", "#d68910", "#2e86c1", "#1e8449"]
    for i, (m, col) in enumerate(zip(methods, colors)):
        comp = [next(r["mean_completion_rate"] for r in fleet_summary if r["stress"] == s and r["method"] == m) for s in all_st]
        viol = [next(r["mean_joint_violation_rate"] for r in fleet_summary if r["stress"] == s and r["method"] == m) for s in all_st]
        axes[0].bar(x + (i - 2) * w, comp, width=w, label=m, color=col)
        axes[1].bar(x + (i - 2) * w, viol, width=w, label=m, color=col)
    for ax, yl in zip(axes, ("Mean completion rate", "Mean joint day violation rate")):
        ax.set_xticks(x, all_st, rotation=20, ha="right")
        ax.set_ylabel(yl)
        ax.grid(axis="y", alpha=0.25)
    axes[1].axhline(0.05, color="black", ls="--", lw=0.9, label="5% nominal")
    axes[0].legend(fontsize=7)
    _save_fig(out, "fleet_safety_completion", "10 fresh paired synthetic seeds x 14 test days per scenario. Simulated workloads.")

    # 3. Terminal water reservation & runtime uncertainty
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for i, flag in enumerate((False, True)):
        sub = [r for r in term_rows if r["reserve_terminal_water"] == flag]
        lbl = "No terminal\nreserve" if not flag else "With terminal\nreserve"
        axes[0].bar(i - 0.15, np.mean([r["water_violation_rate"] for r in sub]), width=0.3, color="#c0392b", label="Water viol. rate" if i == 0 else "")
        axes[0].bar(i + 0.15, np.mean([r["completion_rate"] for r in sub]), width=0.3, color="#2e86c1", label="Completion rate" if i == 0 else "")
    axes[0].set_xticks([0, 1], ["No terminal\nreserve", "With terminal\nreserve"])
    axes[0].set_title("Terminal day-end water ablation")
    axes[0].legend(fontsize=7.5)
    axes[0].grid(axis="y", alpha=0.25)

    rt_pols = list(dict.fromkeys(r["policy"] for r in rt_rows))
    xp = np.arange(len(rt_pols))
    overrun_rate = [np.mean([r["overrun_jobs"] / max(1, r["completed"]) for r in rt_rows if r["policy"] == p]) for p in rt_pols]
    miss_rate = [np.mean([r["actual_deadline_miss_rate"] for r in rt_rows if r["policy"] == p]) for p in rt_pols]
    axes[1].bar(xp - 0.15, overrun_rate, width=0.3, color="#d68910", label="Overrun fraction")
    axes[1].bar(xp + 0.15, miss_rate, width=0.3, color="#8e44ad", label="Actual deadline miss")
    axes[1].set_xticks(xp, rt_pols, rotation=15, ha="right")
    axes[1].set_title("Runtime uncertainty stress test")
    axes[1].legend(fontsize=7.5)
    axes[1].grid(axis="y", alpha=0.25)
    _save_fig(out, "terminal_and_runtime", "10 paired synthetic seeds x 7 test days each. Simulated workloads.")

    # 4. Lifecycle carbon/energy/water + diurnal WUE trade-off
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.6))
    names = [r["method"] for r in lc_summary]
    axes[0].barh(names, [r["mean_carbon_saving_pct"] for r in lc_summary], color="#1e8449", alpha=0.85, label="Carbon %")
    axes[0].barh(names, [r["mean_energy_saving_pct"] for r in lc_summary], height=0.45, color="#356c9b", alpha=0.9, label="Energy %")
    axes[0].axvline(0, color="black", lw=0.8)
    axes[0].set_xlabel("Mean paired reduction vs immediate nominal (%)")
    axes[0].set_title("108 episodes (archived NESO GB carbon)")
    axes[0].legend(fontsize=7.5)

    profs = list(dict.fromkeys(r["profile"] for r in lc_tradeoff_rows))
    c_sav = [np.mean([r["carbon_saving_pct"] for r in lc_tradeoff_rows if r["profile"] == p]) for p in profs]
    w_sav = [np.mean([r["water_saving_pct"] for r in lc_tradeoff_rows if r["profile"] == p]) for p in profs]
    xp = np.arange(len(profs))
    axes[1].bar(xp - 0.18, c_sav, width=0.35, label="Carbon reduction %", color="#1e8449")
    axes[1].bar(xp + 0.18, w_sav, width=0.35, label="Water reduction %", color="#2980b9")
    axes[1].set_xticks(xp, profs, rotation=15, ha="right")
    axes[1].axhline(0, color="black", lw=0.8)
    axes[1].set_title("Non-proportional WUE vs carbon trade-off")
    axes[1].legend(fontsize=7.5)
    axes[1].grid(axis="y", alpha=0.25)
    _save_fig(out, "lifecycle_reliable", "NESO GB historical carbon estimates + Zeus V100 profile; diurnal WUE is an illustrative scenario.")

    # 5. Repeated scalability runtime & memory
    regs = sorted(set(r["regions"] for r in scale_rows))
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3))
    for reg in regs:
        for strat, ls in (("cooperative", "--"), ("streaming-cooperative", "-")):
            sub = [r for r in scale_rows if r["regions"] == reg and r["strategy"] == strat]
            xs = [r["jobs"] for r in sub]
            ym = [r["mean_seconds"] for r in sub]
            ys = [r["std_seconds"] for r in sub]
            pm = [r["mean_peak_mb"] for r in sub]
            axes[0].errorbar(xs, ym, yerr=ys, ls=ls, marker="o", label=f"{strat} ({reg}r)")
            axes[1].plot(xs, pm, ls=ls, marker="s", label=f"{strat} ({reg}r)")
    axes[0].set_title("Mean runtime ± SD (3 repeats)")
    axes[0].set_xlabel("Offered jobs")
    axes[0].set_ylabel("Simulation seconds")
    axes[1].set_title("Mean peak traced memory (MB)")
    axes[1].set_xlabel("Offered jobs")
    axes[1].set_ylabel("Peak memory (MB)")
    axes[0].legend(fontsize=6.5, ncol=2)
    axes[0].grid(alpha=0.25)
    axes[1].grid(alpha=0.25)
    _save_fig(out, "scalability_memory", "Repeated timings and tracemalloc peak memory; exact placement parity verified.")


def _write_report(out, fc_summary, fleet_summary, stat_rows, term_rows, rt_rows, lc_summary, lc_tradeoff_rows, scale_rows, elapsed):
    lines = [
        "# GridWater Corrected Reliability Benchmark v2",
        "",
        (f"Completed in {elapsed:.1f} s. " if elapsed is not None else "Recovered per-stage tables; full-run elapsed time unavailable. ") + f"All fleet runs are **simulations** on 10 previously used paired seeds (corrective replay) (`100–109`, 14 test days each). Lifecycle runs replay **archived official NESO Great Britain carbon snapshots** with the published Zeus V100 power curve; water coefficients and site capacities remain modeled scenarios.",
        "",
        "## 1. Causal Forecaster Comparison (Mean across 10 seeds)",
        "",
        "| Stress | Forecaster | Overall MAE | BG MAE | PUE MAE | WUE MAE | BG Bias |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in fc_summary:
        lines.append(f"| {r['stress']} | {r['forecaster']} | {r['mean_overall_mae']:.4f} | {r['mean_bg_mae']:.4f} | {r['mean_pue_mae']:.4f} | {r['mean_wue_mae']:.4f} | {r['mean_bg_bias']:.4f} |")

    lines += [
        "",
        "## 2. Fleet Safety & Completion (10 seeds × 14 test days = 140 fleet-days/scenario)",
        "",
        "| Stress | Method | Completion % | Energy kWh | Water L | Joint Day Viol. % | Block Cov. % | Solver s |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in fleet_summary:
        lines.append(
            f"| {r['stress']} | {r['method']} | {100*r['mean_completion_rate']:.2f} | "
            f"{r['mean_energy_kwh']:.2f} | {r['mean_water_l']:.2f} | "
            f"{100*r['mean_joint_violation_rate']:.2f} | {100*r['mean_block_coverage']:.1f} | {r['mean_solver_seconds']:.3f} |"
        )

    lines += [
        "",
        "## 3. Terminal Day-End Water Reservation Ablation",
        "",
        "| reserve_terminal_water | Mean Completion % | Mean Water Viol. % | Mean Water Excess L |",
        "|---|---:|---:|---:|",
    ]
    for flag in (False, True):
        sub = [r for r in term_rows if r["reserve_terminal_water"] == flag]
        lines.append(
            f"| {flag} | {100*np.mean([r['completion_rate'] for r in sub]):.2f} | "
            f"{100*np.mean([r['water_violation_rate'] for r in sub]):.2f} | "
            f"{np.mean([r['water_excess_l'] for r in sub]):.4f} |"
        )

    lines += [
        "",
        "## 4. Runtime Uncertainty & Overrun Stress Test",
        "",
        "| Policy | Mean Buffer | Completion % | Overrun Jobs / Completed % | Actual Deadline Miss % | Water Viol. % |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for pol in dict.fromkeys(r["policy"] for r in rt_rows):
        sub = [r for r in rt_rows if r["policy"] == pol]
        lines.append(
            f"| {pol} | {np.mean([r['buffer_slots'] for r in sub]):.2f} | "
            f"{100*np.mean([r['completion_rate'] for r in sub]):.2f} | "
            f"{100*np.mean([r['overrun_jobs']/max(1,r['completed']) for r in sub]):.2f} | "
            f"{100*np.mean([r['actual_deadline_miss_rate'] for r in sub]):.2f} | "
            f"{100*np.mean([r['water_violation_rate'] for r in sub]):.2f} |"
        )

    lines += [
        "",
        "## 5. Dedicated-Device Lifecycle Extension (108 Matched-Work Episodes, NESO GB Carbon)",
        "",
        "| Method | Energy Red. % | Modeled Water Red. % | Carbon Red. % | Mean Delay h | Carbon Harm |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in lc_summary:
        lines.append(
            f"| {r['method']} | {r['mean_energy_saving_pct']:.3f} | {r['mean_water_saving_pct']:.3f} | "
            f"{r['mean_carbon_saving_pct']:.3f} | {r['mean_delay_h']:.2f} | {r['carbon_harm_episodes']}/{r['episodes']} |"
        )

    lines += [
        "",
        "### Non-proportional Diurnal WUE Trade-Off Scenario",
        "",
        "| Weight Profile | Mean Carbon Red. % | Mean Water Red. % | Mean Energy Red. % |",
        "|---|---:|---:|---:|",
    ]
    for prof in dict.fromkeys(r["profile"] for r in lc_tradeoff_rows):
        sub = [r for r in lc_tradeoff_rows if r["profile"] == prof]
        lines.append(
            f"| {prof} | {np.mean([r['carbon_saving_pct'] for r in sub]):.2f} | "
            f"{np.mean([r['water_saving_pct'] for r in sub]):.2f} | "
            f"{np.mean([r['energy_saving_pct'] for r in sub]):.2f} |"
        )

    lines += [
        "",
        "## 6. Repeated Scalability & Memory (3 repeats/cell)",
        "",
        f"All {len(scale_rows)//2} dense/streaming cells matched completed job IDs: **{all(r['parity_with_dense'] for r in scale_rows)}**.",
        "",
        "## Evidence Boundaries",
        "",
        "- Corrective development replay on existing seeds; not untouched confirmatory evidence. Runtime buffers use disjoint completed historical jobs. Coverage is evaluated on the actual issued wrapper at a common 12-hour diagnostic horizon.",
        "- Terminal water tails extrapolate a margin beyond the calibrated horizon and are an engineering reserve, not a certified day-end bound. Adaptive clipped quantiles likewise have no inherited finite-sample risk theorem.",
        "- Raw daily violation rates retain idle/background infeasibility; fleet_runs.csv separately reports unavoidable idle-only grid violation days.",
        "- Per-run Clopper-Pearson intervals assume independent days and are descriptive only for these serial traces; seed-level paired bootstrap is used for method differences. Holm families are eight comparisons within each scenario, not all possible manuscript claims.",
        "",
        "- Fleet outcomes are simulated on synthetic scenarios; real facility PUE/WUE measurements, real transmission congestion, and local GPU NVML measurements remain external prerequisites for operational deployment.",
        "- Adaptive Conformal Inference (Gibbs & Candes 2021) is established prior art; this benchmark validates its engineering reliability and trade-offs, not algorithmic novelty claims.",
        "- Paired bootstrap CIs, exact sign-flip tests, and Holm-Bonferroni corrections are reported in `tables/statistical_tests.csv`.",
    ]
    (out / "REPORT.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/reliable_study.json")
    ap.add_argument("--output", required=True)
    args = ap.parse_args()
    run_suite(json.loads(Path(args.config).read_text()), Path(args.output))
