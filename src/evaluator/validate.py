"""Independent evaluator-side checks; truth/ is accessed only from this module.

One public interface for L0-L4. L3 intentionally biases public ephemeris, so
that mismatch is reported as a measured challenge, not as a physics failure.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from src.common.geometry import (
    Orbit, doppler_from_ephemeris, doppler_light_time, geodetic_to_ecef,
)
from src.data_generator.generate import save_json
from src.data_generator.phase2.errors import LEVELS


REQUIRED_META = (
    "interface_version", "case_id", "error_level", "fc_hz", "fs_hz",
    "num_samples", "prior", "rx_height_m", "iq_format", "ephemeris_frame",
    "time_origin", "doppler_sign_convention",
)


def validate_case(case_dir: Path, *, save_report: bool = True) -> dict:
    """Validate units, boundaries, truth isolation, and known physics.

    Schema validation is concentrated here instead of repeated through each
    generator/algorithm function. This function can read truth/; solvers cannot.
    """
    case_dir = Path(case_dir)
    input_dir = case_dir / "input"
    truth_dir = case_dir / "truth"
    meta = json.loads((input_dir / "meta.json").read_text(encoding="utf-8"))
    truth = json.loads((truth_dir / "ground_truth.json").read_text(encoding="utf-8"))
    assert all(key in meta for key in REQUIRED_META)
    assert meta["interface_version"] == "0.1-draft"
    assert meta["error_level"] in LEVELS
    assert meta["iq_format"] == "complex64_le_interleaved_iq"
    assert meta["ephemeris_frame"] == "ECEF_WGS84"
    assert meta["time_origin"] == "first_iq_sample_receive_time_s"
    assert meta["doppler_sign_convention"] == "approaching_positive"
    assert set(meta).isdisjoint({"rx_lat_deg", "rx_lon_deg", "rx_ecef_m", "seed"})

    count = int(meta["num_samples"])
    fs, fc = float(meta["fs_hz"]), float(meta["fc_hz"])
    assert count > 0 and fs > 0 and fc > 0
    assert (input_dir / "iq.bin").stat().st_size == count*8
    assert not (input_dir / "ground_truth.json").exists()
    assert not (input_dir / "truth_doppler.csv").exists()

    eph = np.loadtxt(input_dir / "ephemeris.csv", delimiter=",", skiprows=1)
    dop = np.loadtxt(truth_dir / "truth_doppler.csv", delimiter=",", skiprows=1)
    assert eph.ndim == 2 and eph.shape[1] == 7
    assert dop.ndim == 2 and dop.shape[1] == 3
    assert np.isfinite(eph).all() and np.isfinite(dop).all()
    assert np.min(np.diff(eph[:, 0])) > 0
    assert np.allclose(np.diff(eph[:, 0]), eph[1, 0]-eph[0, 0], atol=1e-7, rtol=0)
    duration = (count-1)/fs
    assert eph[0, 0] < 0 and eph[-1, 0] >= duration
    assert dop[0, 0] == 0 and dop[-1, 0] >= duration
    assert np.max(np.abs(dop[:, 2])) < 0.45*fs

    true_rx = geodetic_to_ecef(truth["rx_lat_deg"], truth["rx_lon_deg"], truth["rx_h_m"])
    assert np.linalg.norm(true_rx-np.asarray(truth["rx_ecef_m"])) < 0.01
    prior = meta["prior"]
    prior_xyz = geodetic_to_ecef(prior["lat_deg"], prior["lon_deg"], truth["rx_h_m"])
    prior_dist = float(np.linalg.norm(prior_xyz-true_rx))
    assert prior_dist <= float(prior["radius_m"])

    # Compare truth Doppler against the *true* synthetic orbit for all levels.
    state = truth["orbit"]
    orbit = Orbit(state["a_m"], state["n_radps"],
                  np.asarray(state["p"]), np.asarray(state["q"]), state["wE_radps"])
    index = np.arange(0, len(dop), max(1, len(dop)//200))
    times = dop[index, 0]
    true_fd, _ = doppler_light_time(
        orbit, state["t_start_orb_s"]+times, true_rx, fc,
    )
    true_physics_error = float(np.max(np.abs(true_fd-dop[index, 1])))
    assert true_physics_error < 0.01

    # Report how much a biased L3 ephemeris differs from the true orbit.
    public_fd = doppler_from_ephemeris(eph, times, true_rx, fc)
    public_bias = float(np.max(np.abs(public_fd-true_fd)))
    if LEVELS[meta["error_level"]] < LEVELS["L3"]:
        assert public_bias < 0.01

    report = {
        "valid": True, "case_id": meta["case_id"],
        "error_level": meta["error_level"],
        "interface_version": meta["interface_version"],
        "num_samples": count, "duration_s": duration,
        "prior_truth_distance_m": prior_dist,
        "max_ephemeris_truth_doppler_error_hz": public_bias,
        "max_true_physics_error_hz": true_physics_error,
        "public_ephemeris_intentionally_biased": LEVELS[meta["error_level"]] >= 3,
        "max_abs_instantaneous_f_hz": float(np.max(np.abs(dop[:, 2]))),
    }
    if save_report:
        save_json(case_dir / "output" / "validation.json", report)
    return report
