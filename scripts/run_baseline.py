#!/usr/bin/env python3
"""One-command LEO reference L0: generator -> algorithm -> evaluator -> HTML."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data_generator.generate import generate_case
from src.algorithm.position import run_algorithm
from src.evaluator.evaluate import evaluate_case
from src.evaluator.validate import validate_case


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--config', type=Path, default=ROOT/'configs'/'baseline_L0.json')
    p.add_argument('--case-dir', type=Path, default=ROOT/'data'/'baseline'/'base_L0')
    p.add_argument('--mode', choices=['all', 'generate', 'validate', 'algorithm', 'evaluate', 'demo'],
                   default='all')
    p.add_argument('--html', type=Path, default=ROOT/'artifacts'/'leo_orbit_demo.html')
    a = p.parse_args()
    if a.mode in ('all', 'generate'):
        cfg = json.loads(a.config.read_text(encoding='utf-8'))
        print('GENERATOR', json.dumps(generate_case(cfg, a.case_dir), indent=2))
    if a.mode in ('all', 'validate'):
        print('VALIDATOR', json.dumps(validate_case(a.case_dir), indent=2))
    if a.mode in ('all', 'algorithm'):
        result = run_algorithm(a.case_dir)
        print('ALGORITHM', json.dumps({k: result[k] for k in
                                     ('success', 'lat_deg', 'lon_deg', 'residual_rms_hz',
                                      'n_used', 'n_total')}, indent=2))
    if a.mode in ('all', 'evaluate'):
        print('EVALUATOR', json.dumps(evaluate_case(a.case_dir), indent=2))
    if a.mode in ('all', 'demo'):
        from src.visualization.html_demo import build_demo
        build_demo(a.case_dir, a.html)
        print('HTML DEMO', a.html)


if __name__ == '__main__':
    main()
