"""Ground-truth evaluator; no import from this module in the algorithm."""
from __future__ import annotations
import json
from pathlib import Path
import numpy as np
from src.common.geometry import enu_axes
from src.data_generator.generate import save_json


def evaluate_case(case_dir: Path) -> dict:
    case_dir = Path(case_dir)
    gt = json.loads((case_dir / 'truth' / 'ground_truth.json').read_text(encoding='utf-8'))
    result = json.loads((case_dir / 'output' / 'result.json').read_text(encoding='utf-8'))
    if not result.get('success', False):
        m = {'success': False, 'reason': 'Algorithm did not converge'}
        save_json(case_dir/'output'/'metrics.json', m)
        return m
    r_true, r_est = np.asarray(gt['rx_ecef_m']), np.asarray(result['ecef_m'])
    d = r_est - r_true
    east, north, up = enu_axes(gt['rx_lat_deg'], gt['rx_lon_deg'])
    enu = np.array([np.dot(d, east), np.dot(d, north), np.dot(d, up)])
    dd = np.loadtxt(case_dir/'output'/'doppler_estimates.csv', skiprows=1, delimiter=',')
    tr = np.loadtxt(case_dir/'truth'/'truth_doppler.csv', skiprows=1, delimiter=',')
    use = dd[:, 4] > 0
    errors = dd[use, 1] - np.interp(dd[use, 0], tr[:, 0], tr[:, 2])
    m = {
        'success': True,
        'position_error_horizontal_m': float(np.hypot(enu[0], enu[1])),
        'position_error_3d_m': float(np.linalg.norm(d)),
        'east_error_m': float(enu[0]), 'north_error_m': float(enu[1]),
        'up_error_m': float(enu[2]),
        'doppler_rmse_hz': float(np.sqrt(np.mean(errors**2))),
        'doppler_bias_hz': float(np.mean(errors)),
        'residual_rms_hz': float(result['residual_rms_hz']),
        'n_used': int(result['n_used']), 'n_total': int(result['n_total']),
        'runtime_s': float(result.get('runtime_s', 0.0))
    }
    save_json(case_dir / 'output' / 'metrics.json', m)
    return m
