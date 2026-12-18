#!/usr/bin/env python3
"""Baseline vs MAP/GLS benchmark on the first N cases per level of the private plan.

Generates each case (truth included) under --work-dir, runs both algorithms,
evaluates, and appends one CSV row per (case, method); reruns skip finished rows.
NEES uses the solver covariance and the evaluator E/N error (2 dof, expect ~2).

    python scripts/run_map_benchmark.py --work-dir D:/tmp/map_mc --per-level 10
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.algorithm.position import run_algorithm
from src.data_generator.generate import generate_case
from src.evaluator.evaluate import evaluate_case
from src.evaluator.validate import validate_case


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--plan", type=Path, default=ROOT/"organizer_private"/"challenge_100_configs.json")
    parser.add_argument("--work-dir", type=Path, required=True, help="~30 MB of IQ per case")
    parser.add_argument("--per-level", type=int, default=10)
    parser.add_argument("--out", type=Path, default=ROOT/"artifacts"/"phase2_map_mc.csv")
    args = parser.parse_args()

    plan = json.loads(args.plan.read_text(encoding="utf-8"))
    selected = [c for level in ("L0", "L1", "L2", "L3", "L4")
                for c in [x for x in plan if x["error_level"] == level][:args.per_level]]
    done = set()
    if args.out.exists():
        done = {(r["case"], r["method"]) for r in csv.DictReader(args.out.open())}
    with args.out.open("a", newline="") as stream:
        writer = None
        for cfg in selected:
            case = args.work_dir/cfg["case_id"]
            if not (case/"truth"/"ground_truth.json").exists():
                generate_case(cfg, case)
                validate_case(case)
            truth = json.loads((case/"truth"/"ground_truth.json").read_text())
            for method in ("baseline", "phase2"):
                if (cfg["case_id"], method) in done:
                    continue
                start = time.time()
                result = run_algorithm(case, method=method)
                metrics = evaluate_case(case)
                row = {"case": cfg["case_id"], "lvl": cfg["error_level"],
                       "cn0": cfg["cn0_dbhz_tca"], "el": cfg["max_elev_deg"], "method": method,
                       "success": metrics.get("success"),
                       "horiz_m": metrics.get("position_error_horizontal_m"),
                       "err_3d_m": metrics.get("position_error_3d_m"),
                       "dop_rmse": metrics.get("doppler_rmse_hz"),
                       "resid_rms": metrics.get("residual_rms_hz"),
                       "n_used": result.get("n_used"), "n_total": result.get("n_total"),
                       "runtime_s": result.get("runtime_s"),
                       "model_rw": result.get("model_clock_random_walk"),
                       "model_iono": result.get("model_ionosphere"),
                       "vtec_hat": result.get("vtec_hat_tecu"),
                       "vtec_true": truth["vtec_tecu"]*truth["k_top"],
                       "nees_formal": None, "nees_consider": None,
                       "runtime": round(time.time()-start, 1)}
                if method == "phase2" and metrics.get("success"):
                    err = np.array([metrics["east_error_m"], metrics["north_error_m"]])
                    for kind in ("formal", "consider"):
                        cov = np.array(result[f"cov_en_{kind}_m2"])
                        row[f"nees_{kind}"] = float(err @ np.linalg.solve(cov, err))
                if writer is None:
                    writer = csv.DictWriter(stream, fieldnames=list(row))
                    if not done:
                        writer.writeheader()
                writer.writerow(row)
                stream.flush()
                print(row, flush=True)


if __name__ == "__main__":
    main()
