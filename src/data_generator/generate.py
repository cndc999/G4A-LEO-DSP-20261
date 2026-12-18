"""Reproducible L0-L4 synthetic LEO data; all answers stay under truth/.

L0: circular orbit + geometric Doppler + AWGN.
L1: free-space amplitude variation (variable SNR).
L2: oscillator ppm offset, linear drift and TCXO power-law noise (h0, h-2).
L3: public ephemeris displaced from true orbit in RIC.
L4: thin-shell ionospheric carrier phase-rate; VTEC drifts in time and the
    shell height / k_top differ from what a solver would assume.

Levels are cumulative. Each case has its own input/, truth/, and output/.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from scipy.optimize import minimize_scalar

from src.common.geometry import (
    design_pass, doppler_light_time, elevation_deg, geodetic_to_ecef,
    curvature_radii, orbit_state, pass_window,
)
from src.data_generator.phase2.errors import (
    LEVELS, amplitude_from_range, clock_frequency,
    ionospheric_frequency, perturbed_ephemeris, tcxo_clock_noise,
)


def save_json(path: Path, obj: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def select_prior(cfg: dict, lat: float, lon: float, h: float) -> dict:
    """Pick a deterministic imperfect initial location inside the prior radius."""
    rng = np.random.default_rng(int(cfg["seed"]) + 1000)
    azimuth = rng.uniform(0, 2*np.pi)
    distance = float(cfg["prior_radius_m"]) * rng.uniform(0.4, 0.75)
    radius_n, radius_e = curvature_radii(lat, h)
    return {
        "lat_deg": float(lat + np.rad2deg(distance*np.cos(azimuth)/radius_n)),
        "lon_deg": float(lon + np.rad2deg(distance*np.sin(azimuth)/radius_e)),
        "radius_m": float(cfg["prior_radius_m"]),
    }


def generate_case(cfg: dict, case_dir: Path) -> dict:
    """Generate one test case, including input files and evaluator-only truth.

    Parameters use SI units. The config is trusted and versioned; schema and
    signal validity are verified by the dedicated evaluator/validate.py module.
    """
    case_dir = Path(case_dir)
    input_dir, truth_dir = case_dir / "input", case_dir / "truth"
    input_dir.mkdir(parents=True, exist_ok=True)
    truth_dir.mkdir(parents=True, exist_ok=True)

    level = str(cfg["error_level"])
    stage = LEVELS[level]
    seed = int(cfg["seed"])
    fc, fs = float(cfg["fc_hz"]), float(cfg["fs_hz"])
    lat, lon, h = (float(cfg[key]) for key in ("rx_lat_deg", "rx_lon_deg", "rx_h_m"))
    receiver = geodetic_to_ecef(lat, lon, h)
    orbit = design_pass(cfg, receiver)
    t_start, t_end = pass_window(orbit, receiver, lat, lon, cfg["el_mask_deg"])
    duration = t_end - t_start
    count = int(np.floor(duration*fs)) + 1

    # Auxiliary grids: a fine, uniform time axis keeps phase synthesis smooth.
    dt_f = float(cfg["f_inst_dt_s"])
    dt_eph = float(cfg["ephemeris_dt_s"])
    grid_end = np.ceil(duration/dt_eph)*dt_eph + 1.0
    tg = np.arange(int(round(grid_end/dt_f))+1) * dt_f
    f_geo, ranges = doppler_light_time(orbit, t_start+tg, receiver, fc)

    tca_fit = minimize_scalar(
        lambda t: -elevation_deg(orbit, np.array([t]), receiver, lat, lon)[0],
        bounds=(t_start, t_end), method="bounded", options={"xatol": 1e-6},
    )
    tca_orb = float(tca_fit.x)
    peak_elevation = float(-tca_fit.fun)
    _, tca_range = doppler_light_time(orbit, np.array([tca_orb]), receiver, fc)
    tca_range = float(tca_range[0])
    tca_s = tca_orb - t_start
    a_tca = float(cfg["a_tca"])

    # L1: free-space spreading of received voltage. Noise power stays constant.
    amplitude_grid = np.full_like(tg, a_tca)
    if stage >= LEVELS["L1"]:
        amplitude_grid = amplitude_from_range(ranges, tca_range, a_tca)

    # L2: frequency offset, smooth drift and TCXO random noise (h0 white FM,
    # h-2 random-walk FM). The noise is a clock-time error dt(t); its frequency
    # is fc*d(dt)/dt per grid step, so the synthesized phase equals 2*pi*fc*dt.
    ppm = 0.0
    drift_hzps = 0.0
    h0 = h_m2 = 0.0
    df_clock = np.zeros_like(tg)
    if stage >= LEVELS["L2"]:
        ppm = float(cfg.get("clock_ppm", np.random.default_rng(seed+202).uniform(-2, 2)))
        drift_hzps = float(cfg.get("clock_drift_hzps", 0.0))
        h0, h_m2 = float(cfg.get("clock_h0", 0.0)), float(cfg.get("clock_h_m2", 0.0))
        df_clock = clock_frequency(tg, fc, ppm, drift_hzps)
        if h0 > 0 or h_m2 > 0:
            clock_dt = tcxo_clock_noise(tg, h0, h_m2, np.random.default_rng(seed+404))
            df_clock = df_clock + fc*np.append(np.diff(clock_dt)/dt_f, 0.0)

    # L4: model one thin shell; this is not an IRI/GNSS-TEC measurement.
    df_iono = np.zeros_like(tg)
    vtec_rate = float(cfg.get("vtec_rate_tecu_per_s", 0.0))
    if stage >= LEVELS["L4"]:
        elevation = elevation_deg(orbit, t_start+tg, receiver, lat, lon)
        vtec = float(cfg.get("vtec_tecu", 30.0)) + vtec_rate*(tg - 0.5*tg[-1])
        df_iono, _ = ionospheric_frequency(
            tg, elevation, fc, vtec,
            float(cfg.get("k_top", 0.7)), float(cfg.get("iono_shell_m", 350_000.0)),
        )

    f_inst = f_geo + df_clock + df_iono
    # The 8-kHz IQ stream has the Nyquist band [-4 kHz, +4 kHz].
    # Configurations for challenge creation must preserve a safe frequency band.
    max_frequency = float(np.max(np.abs(f_inst)))
    if max_frequency >= 0.45*fs:
        raise ValueError("Signal would alias; increase fs or reduce the clock offset")

    # Agreement section 4: N0 = A^2/10^(C/N0/10), E|w|^2 = N0*fs (complex samples).
    # The AWGN is circular complex Gaussian: w = sqrt(sigma^2/2)*(N1+j*N2).
    cn0_dbhz = float(cfg["cn0_dbhz_tca"])
    sigma2 = a_tca**2 / 10.0**(cn0_dbhz/10.0) * fs
    noise_rng = np.random.default_rng(seed)
    block_length = int(fs)
    phase = 0.0
    with (input_dir / "iq.bin").open("wb") as stream:
        for first in range(0, count, block_length):
            last = min(first+block_length, count)
            t_samples = np.arange(first, last, dtype=float) / fs
            local_frequency = np.interp(t_samples, tg, f_inst)
            local_amplitude = np.interp(t_samples, tg, amplitude_grid)
            local_phase = phase + 2*np.pi/fs*np.cumsum(local_frequency)
            noise = np.sqrt(sigma2/2) * (
                noise_rng.standard_normal(last-first)
                + 1j*noise_rng.standard_normal(last-first)
            )
            samples = local_amplitude*np.exp(1j*local_phase) + noise
            packed = np.column_stack([samples.real, samples.imag]).astype("<f4")
            packed.tofile(stream)
            phase = float(np.remainder(local_phase[-1], 2*np.pi))

    # L3: the satellite trajectory in input/ differs from the truth trajectory.
    t_ephem = np.arange(-dt_eph, np.ceil(duration/dt_eph)*dt_eph+1.5*dt_eph, dt_eph)
    r_public, v_public = orbit_state(orbit, t_start+t_ephem)
    offsets = np.zeros(3)
    if stage >= LEVELS["L3"]:
        rng = np.random.default_rng(seed+303)
        std = np.asarray(cfg.get("ephemeris_ric_sigma_m", [200, 1000, 300]), dtype=float)
        offsets = rng.normal(size=3)*std
        r_public, v_public = perturbed_ephemeris(orbit, t_start+t_ephem, offsets)
    ephemeris = np.column_stack([t_ephem, r_public, v_public])
    np.savetxt(
        input_dir / "ephemeris.csv", ephemeris, fmt="%.12f", delimiter=",",
        header="t_s,x_m,y_m,z_m,vx_mps,vy_mps,vz_mps", comments="",
    )

    # Ground-truth Doppler is computed from the unperturbed orbit and full errors.
    dt_truth = float(cfg["truth_doppler_dt_s"])
    truth_t = np.arange(int(np.ceil(duration/dt_truth))+1)*dt_truth
    true_geo = np.interp(truth_t, tg, f_geo)
    # f_inst is reported as the mean frequency over each truth interval (phase
    # difference / time): with white-FM clock noise a point sample is ill-defined.
    # Trapezoid rule matches the linear interpolation used for the IQ phase.
    phase_cycles = np.concatenate([[0.0], np.cumsum(0.5*(f_inst[1:]+f_inst[:-1]))*dt_f])
    half = 0.5*dt_truth
    t_lo, t_hi = np.clip(truth_t-half, 0, tg[-1]), np.clip(truth_t+half, 0, tg[-1])
    true_inst = (np.interp(t_hi, tg, phase_cycles) - np.interp(t_lo, tg, phase_cycles)) / (t_hi-t_lo)
    np.savetxt(
        truth_dir / "truth_doppler.csv",
        np.column_stack([truth_t, true_geo, true_inst]),
        fmt="%.10f", delimiter=",", header="t_s,f_D_hz,f_inst_hz", comments="",
    )

    meta = {
        "interface_version": cfg["interface_version"],
        "case_id": cfg["case_id"], "error_level": level,
        "fc_hz": fc, "fs_hz": fs, "num_samples": count,
        "t0_utc": cfg["t0_utc"], "rx_height_m": h,
        "prior": select_prior(cfg, lat, lon, h),
        "el_mask_deg": float(cfg["el_mask_deg"]),
        "cn0_dbhz_tca": cn0_dbhz,
        "snr_db_over_fs_tca": float(cn0_dbhz-10*np.log10(fs)),
        "iq_format": "complex64_le_interleaved_iq",
        "ephemeris_frame": "ECEF_WGS84",
        "time_origin": "first_iq_sample_receive_time_s",
        "doppler_sign_convention": "approaching_positive",
    }
    gt = {
        "rx_lat_deg": lat, "rx_lon_deg": lon, "rx_h_m": h,
        "rx_ecef_m": receiver.tolist(), "seed": seed,
        "t_tca_s": tca_s, "rho_tca_m": tca_range,
        "el_max_deg": peak_elevation, "duration_s": duration,
        "clock_offset_hz": float(fc*ppm*1e-6),
        "clock_drift_hzps": drift_hzps,
        "clock_h0": h0, "clock_h_m2": h_m2,
        "ephemeris_ric_offset_m": offsets.tolist(),
        "vtec_tecu": float(cfg.get("vtec_tecu", 0.0)) if stage >= 4 else 0.0,
        "k_top": float(cfg.get("k_top", 0.0)) if stage >= 4 else 0.0,
        "vtec_rate_tecu_per_s": vtec_rate if stage >= 4 else 0.0,
        "iono_shell_m": float(cfg.get("iono_shell_m", 350_000.0)),
        "orbit": {
            "a_m": orbit.a_m, "n_radps": orbit.n_radps,
            "p": orbit.p.tolist(), "q": orbit.q.tolist(),
            "wE_radps": orbit.wE_radps, "t_start_orb_s": t_start,
        },
    }
    save_json(input_dir / "meta.json", meta)
    save_json(truth_dir / "ground_truth.json", gt)
    return {
        "case_id": cfg["case_id"], "error_level": level,
        "duration_s": duration, "num_samples": count,
        "iq_mb": count*8/1e6, "max_abs_f_hz": max_frequency,
        "max_elev_deg": peak_elevation,
    }
