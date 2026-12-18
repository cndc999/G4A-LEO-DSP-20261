"""MAP/GLS solver: model selection picks the ionosphere term only when it is present."""
import numpy as np

from src.algorithm.phase2.position_map import iono_rate, solve_map
from src.common.geometry import design_pass, doppler_light_time, geodetic_to_ecef, orbit_state, pass_window

LAT, LON, FC = 21.0285, 105.8542, 137.5e6


def _scenario(vtec_tecu):
    rx = geodetic_to_ecef(LAT, LON, 0.0)
    orbit = design_pass({"h_sat_m": 550e3, "inc_deg": 53, "max_elev_deg": 60, "pass_side": "east"}, rx)
    t0, t1 = pass_window(orbit, rx, LAT, LON, 10.0)
    te = np.arange(-1.0, t1 - t0 + 2.0)
    r, v = orbit_state(orbit, t0 + te)
    eph = np.column_stack([te, r, v])
    t = np.arange(0.5, t1 - t0 - 0.5, 1.0)
    f, _ = doppler_light_time(orbit, t0 + t, rx, FC)
    f = f + 150.0 + vtec_tecu*iono_rate(eph, t, rx, LAT, LON, FC)
    f += 0.01*np.random.default_rng(1).standard_normal(len(t))
    prior = {"lat_deg": LAT + 0.2, "lon_deg": LON - 0.1, "radius_m": 50000.0}
    return solve_map(t, f, eph, FC, 0.0, prior["lat_deg"], prior["lon_deg"], prior), rx


def test_without_ionosphere_selects_simple_model():
    sol, rx = _scenario(0.0)
    assert not sol["model_ionosphere"]
    assert np.linalg.norm(np.array(sol["ecef_m"]) - rx) < 10.0


def test_ionosphere_is_estimated_when_present():
    sol, rx = _scenario(30.0)
    assert sol["model_ionosphere"]
    assert abs(sol["vtec_hat_tecu"] - 30.0) < 3.0
    assert np.linalg.norm(np.array(sol["ecef_m"]) - rx) < 30.0
