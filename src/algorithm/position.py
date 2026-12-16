"""Position from IQ-derived Doppler and satellite ECEF ephemeris only."""
from __future__ import annotations
import time
from pathlib import Path
import numpy as np
from scipy.optimize import least_squares
from src.common.geometry import (geodetic_to_ecef, ecef_to_geodetic, curvature_radii,
                                 interp_eph_hermite, doppler_from_ephemeris)
from src.algorithm.estimate import estimate_doppler
from src.algorithm.input import read_case_input
from src.algorithm.phase2.estimate import estimate_doppler_phase2
from src.data_generator.generate import save_json



def _candidate(t: np.ndarray, fhat: np.ndarray, eph: np.ndarray, fc: float,
               h: float, lat_start: float, lon_start: float,
               quality: np.ndarray | None = None, robust: bool = False) -> dict:
    """Optimize EN displacements in meters and clock (offset + drift) in Hz."""
    Nlat, Nlon = curvature_radii(lat_start, h)
    s = (t - 0.5*(t[0] + t[-1])) / (0.5*(t[-1] - t[0]))

    def ll(theta):
        de_m, dn_m = theta[:2]
        return lat_start + np.rad2deg(dn_m / Nlat), lon_start + np.rad2deg(de_m / Nlon)

    def model(theta):
        lat, lon = ll(theta)
        rx = geodetic_to_ecef(lat, lon, h)
        return doppler_from_ephemeris(eph, t, rx, fc) + theta[2] + theta[3]*s

    theta0 = np.zeros(4, dtype=float)
    initial_geo = model(theta0)
    ck = np.polynomial.polynomial.polyfit(s, fhat - initial_geo, 1)
    theta0[2], theta0[3] = ck[0], ck[1]
    # Quality only reflects spectral contrast, not a calibrated measurement sigma.
    # Robust loss protects the solver against isolated frequency outliers.
    scale = np.sqrt(np.ones_like(fhat) if quality is None else quality)
    fit = least_squares(lambda z: scale*(model(z)-fhat), theta0,
                        loss='huber' if robust else 'linear', f_scale=0.05,
                        method='trf', jac='3-point',
                        x_scale=np.array([20000.0, 20000.0, 20.0, 5.0]),
                        ftol=1e-11, xtol=1e-11, gtol=1e-11, max_nfev=120)
    lat, lon = ll(fit.x)
    rx = geodetic_to_ecef(lat, lon, h)
    rms = float(np.sqrt(np.mean((model(fit.x)-fhat)**2)))
    return {'success': bool(fit.success), 'lat_deg': float(lat),
            'lon_deg': float(lon), 'h_m': float(h), 'ecef_m': rx.tolist(),
            'clock_offset_hz': float(fit.x[2]), 'clock_rate_coef_hz': float(fit.x[3]),
            'residual_rms_hz': rms, 'nfev': int(fit.nfev)}


def _distance_to_prior_m(sol: dict, lat: float, lon: float) -> float:
    anchor = geodetic_to_ecef(lat, lon, sol['h_m'])
    return float(np.linalg.norm(np.array(sol['ecef_m']) - anchor))


def run_algorithm(case_dir: Path, *, method: str = 'baseline') -> dict:
    """Run baseline FFT or Phase-2 STFT pipeline on the SAME input contract."""
    case_dir = Path(case_dir)
    started = time.perf_counter()
    meta, eph, iq = read_case_input(case_dir)
    estimator = estimate_doppler_phase2 if method == 'phase2' else estimate_doppler
    D = estimator(iq, float(meta['fs_hz']))
    use = D['used']
    t, fhat = D['t_s'][use], D['f_hat_hz'][use]
    if len(t) < 12:
        out = case_dir/'output'
        out.mkdir(parents=True, exist_ok=True)
        result = {'interface_version': meta['interface_version'], 'success': False,
                  'reason': 'Fewer than 12 reliable Doppler estimates',
                  'n_used': int(len(t)), 'n_total': int(len(use)),
                  'runtime_s': float(time.perf_counter()-started)}
        save_json(out/'result.json', result)
        return result
    prior = meta['prior']
    lat_p, lon_p = float(prior['lat_deg']), float(prior['lon_deg'])
    fc, h = float(meta['fc_hz']), float(meta['rx_height_m'])

    # Try both sides of the approximate orbital plane. The prior chooses the
    # plausible side; one pass can admit an approximate mirror solution.
    idx_tca = int(np.argmax(np.abs(D['fdot_hzps'])))
    satr, satv = interp_eph_hermite(eph, np.array([D['t_s'][idx_tca]]))
    normvec = np.cross(satr[0], satv[0])
    normvec = normvec / np.linalg.norm(normvec)
    rp = geodetic_to_ecef(lat_p, lon_p, h)
    mirror_ecef = rp - 2*np.dot(rp, normvec)*normvec
    lat_m, lon_m, _ = ecef_to_geodetic(mirror_ecef)
    robust = method == 'phase2'
    weights = D['quality'][use] if robust else None
    prior_solution = _candidate(t, fhat, eph, fc, h, lat_p, lon_p, weights, robust)
    mirror_solution = _candidate(t, fhat, eph, fc, h, lat_m, lon_m, weights, robust)
    dist1 = _distance_to_prior_m(prior_solution, lat_p, lon_p)
    dist2 = _distance_to_prior_m(mirror_solution, lat_p, lon_p)
    in1, in2 = dist1 <= prior['radius_m'], dist2 <= prior['radius_m']
    if (in1 and not in2) or (in1 == in2 and prior_solution['residual_rms_hz'] <= mirror_solution['residual_rms_hz']):
        result, rejected, start, prior_dist = prior_solution, mirror_solution, 'prior', dist1
    else:
        result, rejected, start, prior_dist = mirror_solution, prior_solution, 'mirror', dist2
    result.update({'success': bool(result['success']), 'start': start,
                   'prior_dist_m': prior_dist, 'interface_version': meta['interface_version'],
                   'n_used': int(np.sum(use)), 'n_total': int(len(use)),
                   'runtime_s': float(time.perf_counter()-started),
                   'method': ('STFT ridge+dechirp, weighted Huber least-squares'
                              if robust else 'two-stage FFT+dechirp, nonlinear least-squares'),
                   'mirror': {'lat_deg': rejected['lat_deg'], 'lon_deg': rejected['lon_deg'],
                              'residual_rms_hz': rejected['residual_rms_hz']}})
    out = case_dir / 'output'
    out.mkdir(parents=True, exist_ok=True)
    save_json(out / 'result.json', result)
    estimates = np.column_stack([D['t_s'], D['f_hat_hz'], D['fdot_hzps'], D['snr_db'],
                                 use.astype(int)])
    np.savetxt(out / 'doppler_estimates.csv', estimates, delimiter=',',
               header='t_s,f_hat_hz,fdot_hzps,snr_db,used', comments='',
               fmt=['%.6f', '%.8f', '%.6f', '%.4f', '%d'])
    return result
