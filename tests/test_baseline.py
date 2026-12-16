"""Small deterministic smoke tests for the L0 data model and DSP.

Run with `python -m pytest -q`; no MATLAB, downloaded data or network needed.
"""
from pathlib import Path
import numpy as np
from src.common.geometry import (geodetic_to_ecef, ecef_to_geodetic, design_pass,
                                 orbit_state, doppler_light_time, doppler_from_ephemeris)
from src.algorithm.estimate import estimate_doppler, load_iq
from src.evaluator.validate import validate_case


CFG = {'h_sat_m': 550000, 'max_elev_deg': 60, 'inc_deg': 53, 'pass_side': 'east'}


def test_geo_wgs84_roundtrip():
    lat, lon, h = 21.0285, 105.8542, 0.0
    converted = ecef_to_geodetic(geodetic_to_ecef(lat, lon, h))
    assert abs(converted[0]-lat)<1e-8
    assert abs(converted[1]-lon)<1e-8
    assert abs(converted[2]-h)<0.001


def test_rotating_ecef_velocity_matches_position_derivative():
    receiver = geodetic_to_ecef(21.0285, 105.8542)
    orbit = design_pass(CFG, receiver)
    dt = 0.005
    t = np.array([28.1])
    r1, v1 = orbit_state(orbit,t)
    r_prev, _=orbit_state(orbit,t-dt)
    r_next, _=orbit_state(orbit,t+dt)
    v_numerical=(r_next-r_prev)/(2*dt)
    assert np.linalg.norm(v_numerical-v1)<0.002
    assert np.linalg.norm(r1)>6.9e6


def test_retarded_doppler_and_hermite_interpolation_consistent():
    receiver = geodetic_to_ecef(21.0285,105.8542)
    orbit = design_pass(CFG,receiver)
    t_ephem=np.arange(-1.0,201.0,1.0)
    r,v=orbit_state(orbit,t_ephem)
    eph=np.column_stack([t_ephem,r,v])
    t=np.array([0,10,30,100,169.5])
    exact,_=doppler_light_time(orbit,t,receiver,137.5e6)
    interpolated=doppler_from_ephemeris(eph,t,receiver,137.5e6)
    assert np.max(np.abs(exact-interpolated)) < .001


def test_fft_dechirp_frequency_estimate_from_synthetic_iq():
    fs, nsec, f0 = 8000, 16, 1234.5
    n=np.arange(fs*nsec)
    rng=np.random.default_rng(0)
    x=np.exp(2j*np.pi*f0*n/fs)+(.01+0.01j)*rng.standard_normal(len(n))
    d=estimate_doppler(x.astype('complex64'),float(fs))
    assert np.sum(d['used'])>=12
    assert np.median(np.abs(d['f_hat_hz'][d['used']]-f0))<.05


def test_iq_binary_interleaved_little_endian(tmp_path):
    values=np.array([[1.25,-2.5],[3.0,4.5]],dtype='<f4')
    p=tmp_path/'iq.bin'
    values.tofile(p)
    r=load_iq(p,2)
    assert np.allclose(r,[1.25-2.5j,3+4.5j])


def test_existing_demo_case_if_present():
    p=Path(__file__).resolve().parents[1]/'data'/'baseline'/'base_L0'
    if (p/'input'/'iq.bin').is_file():
        r=validate_case(p,save_report=False)
        assert r['valid']
        assert r['max_ephemeris_truth_doppler_error_hz']<.01
