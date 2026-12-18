#!/usr/bin/env python3
"""Run a single end-to-end L0-L4 case from repo root.

Examples:
    python scripts/run_phase2.py --config configs/phase2_L2.json
    python scripts/run_phase2.py --config configs/phase2_L4.json --algorithm phase2
    python scripts/run_phase2.py --mode algorithm --case-dir data/tests/other_team_case
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.algorithm.position import run_algorithm
from src.data_generator.generate import generate_case
from src.evaluator.evaluate import evaluate_case
from src.evaluator.validate import validate_case


def main() -> None:
    parser = argparse.ArgumentParser(description="LEO Phase-2 pipeline")
    parser.add_argument("--config", type=Path, default=ROOT/"configs"/"baseline_L0.json")
    parser.add_argument("--case-dir", type=Path)
    parser.add_argument("--algorithm", choices=("baseline", "phase2"), default="phase2")
    parser.add_argument("--mode", choices=("all", "generate", "validate", "algorithm", "evaluate"), default="all")
    args = parser.parse_args()

    config = None
    if args.mode in ("all", "generate") or args.case_dir is None:
        config = json.loads(args.config.read_text(encoding="utf-8"))

    if args.case_dir is not None:
        case_dir = args.case_dir
    else:
        family = "baseline" if config["error_level"] == "L0" else "advanced"
        case_dir = ROOT/"data"/family/config["case_id"]

    if args.mode in ("all", "generate"):
        print("GENERATOR", json.dumps(generate_case(config, case_dir), indent=2))
    if args.mode in ("all", "validate"):
        print("VALIDATOR", json.dumps(validate_case(case_dir), indent=2))
    if args.mode in ("all", "algorithm"):
        result = run_algorithm(case_dir, method=args.algorithm)
        print("ALGORITHM", json.dumps(result, indent=2))
    if args.mode in ("all", "evaluate"):
        print("EVALUATOR", json.dumps(evaluate_case(case_dir), indent=2))
    print("CASE", case_dir)


if __name__ == "__main__":
    main()
