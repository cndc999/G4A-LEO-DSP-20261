"""Input contract is checked in ONE place, not mixed into DSP or optimization.

A solver only accesses input/. Evaluator access to truth/ lives under
src/evaluator/. Keep separate responsibilities for cross-team testing.
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np

from src.algorithm.estimate import load_iq


REQUIRED = ("interface_version", "fc_hz", "fs_hz", "num_samples", "prior",
            "rx_height_m", "iq_format", "ephemeris_frame", "time_origin")


def read_case_input(case_dir: Path) -> tuple[dict, np.ndarray, np.ndarray]:
    """Read only the public input contract and IQ into memory."""
    folder = Path(case_dir)/"input"
    meta = json.loads((folder/"meta.json").read_text(encoding="utf-8"))
    assert all(key in meta for key in REQUIRED)
    assert meta["interface_version"] == "0.1-draft"
    assert meta["iq_format"] == "complex64_le_interleaved_iq"
    assert meta["ephemeris_frame"] == "ECEF_WGS84"
    assert meta["time_origin"] == "first_iq_sample_receive_time_s"
    assert not (folder/"ground_truth.json").exists()
    assert not (folder/"truth_doppler.csv").exists()
    ephemeris = np.loadtxt(folder/"ephemeris.csv", delimiter=",", skiprows=1)
    assert ephemeris.ndim == 2 and ephemeris.shape[1] == 7
    assert np.isfinite(ephemeris).all()
    assert np.min(np.diff(ephemeris[:, 0])) > 0
    assert ephemeris[0, 0] < 0
    assert ephemeris[-1, 0] >= (meta["num_samples"]-1)/meta["fs_hz"]
    assert all(key in meta["prior"] for key in ("lat_deg", "lon_deg", "radius_m"))
    iq = load_iq(folder/"iq.bin", int(meta["num_samples"]))
    return meta, ephemeris, iq
