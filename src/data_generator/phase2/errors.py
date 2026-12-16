"""Explicit physical error models for L1-L4 challenge signals.

All arrays use the same receive-time grid in seconds.
Frequency offsets are in Hz. Positions are ECEF meters.
"""
from __future__ import annotations

import numpy as np

from src.common.geometry import A_WGS84, C


LEVELS = {"L0": 0, "L1": 1, "L2": 2, "L3": 3, "L4": 4}


def amplitude_from_range(range_m: np.ndarray, range_tca_m: float,
                         amplitude_tca: float) -> np.ndarray:
    """Free-space voltage amplitude: A(t)/A(TCA) = rho(TCA)/rho(t)."""
    return amplitude_tca * range_tca_m / range_m


def clock_frequency(t_s: np.ndarray, fc_hz: float, ppm: float,
                    drift_hzps: float) -> np.ndarray:
    """Offset + linear drift: Delta f = fc*ppm*1e-6 + drift*(t-t_mid)."""
    t_mid = 0.5 * (t_s[0] + t_s[-1])
    return fc_hz * ppm * 1e-6 + drift_hzps * (t_s - t_mid)


def mapping_function(elevation_rad: np.ndarray, shell_height_m: float) -> np.ndarray:
    """Single thin shell: M(el)=[1-(Re cos(el)/(Re+h))^2]^(-1/2)."""
    q = A_WGS84 * np.cos(elevation_rad) / (A_WGS84 + shell_height_m)
    return 1.0 / np.sqrt(1.0 - q**2)


def ionospheric_frequency(t_s: np.ndarray, elevation_deg: np.ndarray,
                          fc_hz: float, vtec_tecu: float, k_top: float,
                          shell_height_m: float) -> tuple[np.ndarray, np.ndarray]:
    """Carrier frequency shift from the time derivative of STEC.

    STEC(t)=k_top*VTEC*1e16*M(el(t)) electrons/m^2.
    Delta f_iono=(40.3/(c*fc))*d(STEC)/dt, with the chosen carrier-phase sign.
    VTEC is constant over this short pass in this simplified test model.
    """
    mapping = mapping_function(np.deg2rad(elevation_deg), shell_height_m)
    stec = k_top * vtec_tecu * 1e16 * mapping
    slope = np.gradient(stec, t_s, edge_order=2)
    return 40.3 / (C * fc_hz) * slope, stec


def ric_basis(r_ecef: np.ndarray, v_ecef: np.ndarray) -> tuple[np.ndarray, ...]:
    """Radial / in-track / cross-track orthonormal frame at each time."""
    radial = r_ecef / np.linalg.norm(r_ecef, axis=1)[:, None]
    along_raw = v_ecef - np.sum(v_ecef * radial, axis=1)[:, None] * radial
    along = along_raw / np.linalg.norm(along_raw, axis=1)[:, None]
    cross = np.cross(radial, along)
    return radial, along, cross


def ric_displacement(r_ecef: np.ndarray, v_ecef: np.ndarray,
                     offsets_m: np.ndarray) -> np.ndarray:
    """Apply one pass-correlated displacement in RIC, rather than white orbit noise."""
    radial, along, cross = ric_basis(r_ecef, v_ecef)
    return offsets_m[0]*radial + offsets_m[1]*along + offsets_m[2]*cross


def perturbed_ephemeris(orbit, t_orbit_s: np.ndarray,
                        offsets_m: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return biased ephemeris and its velocity derivative, preserving consistency.

    The published position is r_true + D_RIC(t). Published velocity is
    v_true + d(D_RIC)/dt, evaluated by a central difference of the smooth offset.
    """
    from src.common.geometry import orbit_state

    dt = 0.01
    r, v = orbit_state(orbit, t_orbit_s)
    rp, vp = orbit_state(orbit, t_orbit_s + dt)
    rm, vm = orbit_state(orbit, t_orbit_s - dt)
    displacement = ric_displacement(r, v, offsets_m)
    displacement_rate = (
        ric_displacement(rp, vp, offsets_m)
        - ric_displacement(rm, vm, offsets_m)
    ) / (2.0 * dt)
    return r + displacement, v + displacement_rate
