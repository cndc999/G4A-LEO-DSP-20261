#!/usr/bin/env python3
"""Create a repeatable L0-L4 case with the shared Project 5 folder structure.

Usage, from repository root:
    python scripts/generate_data.py --validate
    python scripts/generate_data.py --seed 202 --case-id base_L0_seed202

This generator does NOT run a positioning algorithm or create result.json.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data_generator.generate import generate_case


def main() -> None:
    p = argparse.ArgumentParser(description="Synthetic LEO L0-L4 data generator")
    p.add_argument("--config", type=Path, default=ROOT / "configs" / "baseline_L0.json")
    p.add_argument("--case-id", default=None, help="Override case_id from config")
    p.add_argument("--seed", type=int, default=None, help="Override random seed")
    p.add_argument("--case-dir", type=Path, default=None, help="Custom output path")
    p.add_argument("--validate", action="store_true", help="Validate generated physics and interface")
    args = p.parse_args()
    cfg = json.loads(args.config.read_text(encoding="utf-8"))
    if args.case_id is not None:
        cfg["case_id"] = args.case_id
    if args.seed is not None:
        cfg["seed"] = args.seed
    out = args.case_dir if args.case_dir else ROOT / "data" / ("baseline" if cfg["error_level"] == "L0" else "phase2") / cfg["case_id"]
    print("GENERATING", out, flush=True)
    data = generate_case(cfg, out)
    print(json.dumps(data, indent=2, ensure_ascii=False))
    if args.validate:
        from src.evaluator.validate import validate_case
        print("VALIDATION", json.dumps(validate_case(out), indent=2, ensure_ascii=False))
    print("DONE. Share only input/ with other algorithm teams. Keep truth/ for evaluator.")


if __name__ == "__main__":
    main()
