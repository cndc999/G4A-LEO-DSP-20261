"""Unit tests for the new L1-L4 physics and advanced Doppler estimator.

The complete 490-second end-to-end checks are documented in reports/,
not repeated by unit tests (a full pass creates about 31 MB of IQ).
"""
import numpy as np
from src.data_generator.phase2.errors import (
    amplitude_from_range, clock_frequency, ionospheric_frequency,
    perturbed_ephemeris,
)
from src.common.geometry import design_pass, geodetic_to_ecef, orbit_state
from src.algorithm.phase2.estimate import (
    estimate_doppler_phase2, track_doppler_ridge,
)


def test_l1_amplitude_follows_inverse_range():
    value = amplitude_from_range(np.array([600e3, 1200e3]), 600e3, 1.0)
    assert np.allclose(value, [1.0, 0.5])


def test_l2_oscillator_ppm_and_drift_formula():
    t = np.array([0., 10., 20.])
    offset = clock_frequency(t, 137.5e6, 2.0, 0.1)
    assert np.allclose(offset, [274., 275., 276.])


def test_l4_static_elevation_has_zero_frequency_shift():
    t = np.linspace(0, 10, 101)
    df, stec = ionospheric_frequency(t, np.full(len(t), 45.),
                                    137.5e6, 30., 0.7, 350_000.)
    assert np.max(abs(df)) < 1e-8
    assert stec[0] > 0


def test_l4_changes_sign_when_elevation_reverses():
    t = np.linspace(0, 20, 201)
    el = 10 + 2*t
    df, _ = ionospheric_frequency(t, el, 137.5e6, 30., .7, 350_000.)
    assert np.all(df < 0)


def test_l3_ephemeris_velocity_matches_position_derivative():
    cfg = {"h_sat_m": 550000, "max_elev_deg": 60,
           "inc_deg": 53, "pass_side": "east"}
    rx = geodetic_to_ecef(21.0285, 105.8542)
    orbit = design_pass(cfg, rx)
    t = np.array([12.0, 50.0, 100.0])
    offsets = np.array([200., -800., 100.])
    dt = 0.01
    r, v = perturbed_ephemeris(orbit, t, offsets)
    rp, _ = perturbed_ephemeris(orbit, t+dt, offsets)
    rm, _ = perturbed_ephemeris(orbit, t-dt, offsets)
    assert np.max(np.linalg.norm(v-(rp-rm)/(2*dt), axis=1)) < 0.02


def test_dynamic_programming_rejects_discontinuous_peaks():
    t = np.arange(12.) * 0.25
    f0 = 900 - 1.5*np.arange(len(t))
    cand = np.column_stack([f0, 1800 + 50*np.mod(np.arange(len(t)), 2)])
    contrast = np.column_stack([np.full(len(t), 25.), np.full(len(t), 33.)])
    ridge, _ = track_doppler_ridge(t, cand, contrast)
    assert np.allclose(ridge, f0)


def test_stft_and_dechirp_track_known_linear_chirp():
    fs = 8000.
    n = np.arange(int(17*fs))
    ts = n/fs
    f0, rate = 1234.5, 0.7
    rng = np.random.default_rng(0)
    signal = np.exp(2j*np.pi*(f0*ts+.5*rate*ts**2))
    signal += 0.1*(rng.standard_normal(len(n))+1j*rng.standard_normal(len(n)))
    result = estimate_doppler_phase2(signal.astype(np.complex64), fs)
    expected = f0+rate*result["t_s"]
    assert np.mean(result["used"]) > 0.95
    assert np.median(abs(result["f_hat_hz"]-expected)) < 0.03
    assert np.median(abs(result["fdot_hzps"]-rate)) < 0.1
