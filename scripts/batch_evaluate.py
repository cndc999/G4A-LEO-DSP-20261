#!/usr/bin/env python3
"""Reproducible multi-seed experiment; report P50/P95, success and Doppler RMSE.

This benchmark executes full simulated passes and is intentionally opt-in.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.data_generator.generate import generate_case
from src.algorithm.position import run_algorithm
from src.evaluator.evaluate import evaluate_case


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", type=Path, default=ROOT/"configs"/"phase2_L1.json")
    parser.add_argument("--seeds", type=int, nargs="+", default=[101, 102, 103])
    parser.add_argument("--algorithm", choices=("baseline", "phase2"), default="phase2")
    parser.add_argument("--out", type=Path, default=ROOT/"artifacts"/"phase2_benchmark.csv")
    args = parser.parse_args()
    base = json.loads(args.config.read_text(encoding="utf-8"))
    rows = []
    for seed in args.seeds:
        cfg = {**base, "seed": seed, "case_id": f"{base['case_id']}_s{seed}"}
        case = ROOT/"data"/"tests"/cfg["case_id"]
        generate_case(cfg, case)
        result = run_algorithm(case, method=args.algorithm)
        metrics = evaluate_case(case)
        rows.append({
            "case_id": cfg["case_id"], "level": cfg["error_level"], "seed": seed,
            "success": result["success"],
            "horizontal_m": metrics.get("position_error_horizontal_m", float("nan")),
            "doppler_rmse_hz": metrics.get("doppler_rmse_hz", float("nan")),
            "n_used": result["n_used"], "runtime_s": result["runtime_s"],
        })
        print(rows[-1])
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    errors = np.asarray([row["horizontal_m"] for row in rows], dtype=float)
    summary = {
        "success_rate": float(np.mean([row["success"] for row in rows])),
        "median_position_error_m": float(np.nanmedian(errors)),
        "p95_position_error_m": float(np.nanpercentile(errors, 95)),
    }
    print("SUMMARY", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
