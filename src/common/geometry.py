"""Pure synthetic LEO orbit and WGS-84 geometry (SI units, ECEF output)."""
from __future__ import annotations
from dataclasses import dataclass
import numpy as np
from scipy.optimize import brentq

C = 299_792_458.0
MU = 3.986004418e14
OMEGA_E = 7.2921159e-5
A_WGS84 = 6_378_137.0
F_WGS84 = 1 / 298.257223563
E2 = F_WGS84 * (2 - F_WGS84)


def geodetic_to_ecef(lat_deg: float, lon_deg: float, h_m: float = 0.0) -> np.ndarray:
    phi, lam = np.deg2rad([lat_deg, lon_deg])
    N = A_WGS84 / np.sqrt(1 - E2 * np.sin(phi) ** 2)
    return np.array([(N + h_m) * np.cos(phi) * np.cos(lam),
                     (N + h_m) * np.cos(phi) * np.sin(lam),
                     (N * (1 - E2) + h_m) * np.sin(phi)], dtype=float)


def ecef_to_geodetic(r: np.ndarray) -> tuple[float, float, float]:
    x, y, z = np.asarray(r, dtype=float)
    lam = np.arctan2(y, x)
    p = np.hypot(x, y)
    phi = np.arctan2(z, p * (1 - E2))
    for _ in range(8):
        N = A_WGS84 / np.sqrt(1 - E2 * np.sin(phi) ** 2)
        h = p / max(np.cos(phi), 1e-14) - N
        phi = np.arctan2(z, p * (1 - E2 * N / (N + h)))
    N = A_WGS84 / np.sqrt(1 - E2 * np.sin(phi) ** 2)
    h = p / np.cos(phi) - N
    return float(np.rad2deg(phi)), float(np.rad2deg(lam)), float(h)


def enu_axes(lat_deg: float, lon_deg: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    phi, lam = np.deg2rad([lat_deg, lon_deg])
    e = np.array([-np.sin(lam), np.cos(lam), 0.0])
    n = np.array([-np.sin(phi) * np.cos(lam), -np.sin(phi) * np.sin(lam), np.cos(phi)])
    u = np.array([np.cos(phi) * np.cos(lam), np.cos(phi) * np.sin(lam), np.sin(phi)])
    return e, n, u


def curvature_radii(lat_deg: float, h_m: float) -> tuple[float, float]:
    phi = np.deg2rad(lat_deg)
    N = A_WGS84 / np.sqrt(1 - E2 * np.sin(phi) ** 2)
    M = A_WGS84 * (1 - E2) / (1 - E2 * np.sin(phi) ** 2) ** 1.5
    return M + h_m, (N + h_m) * np.cos(phi)


@dataclass(frozen=True)
class Orbit:
    a_m: float
    n_radps: float
    p: np.ndarray
    q: np.ndarray
    wE_radps: float = OMEGA_E


def design_pass(cfg: dict, r_rx: np.ndarray) -> Orbit:
    """Port of team-04 analytic pass design; t=0 approximates pass closest approach."""
    a = A_WGS84 + float(cfg['h_sat_m'])
    rho_rx = np.linalg.norm(r_rx)
    rhat = r_rx / rho_rx
    lat, lon = np.arcsin(rhat[2]), np.arctan2(rhat[1], rhat[0])
    ee = np.array([-np.sin(lon), np.cos(lon), 0.0])
    en = np.array([-np.sin(lat) * np.cos(lon), -np.sin(lat) * np.sin(lon), np.cos(lat)])
    el = np.deg2rad(float(cfg['max_elev_deg']))
    inc = np.deg2rad(float(cfg['inc_deg']))
    gamma = np.arcsin(np.clip(rho_rx * np.cos(el) / a, -1, 1))
    psi = np.pi / 2 - el - gamma
    if psi <= 0:
        raise ValueError('Invalid pass geometry: nonpositive central angle')
    ez = (np.sin(psi) * rhat[2] - np.cos(inc)) / np.cos(psi)
    if abs(ez) > np.cos(lat):
        raise ValueError('Orbit inclination cannot achieve this pass at receiver latitude')
    angle = np.arcsin(np.clip(ez / np.cos(lat), -1, 1))
    if cfg['pass_side'] == 'west':
        angle = np.pi - angle
    elif cfg['pass_side'] != 'east':
        raise ValueError('pass_side must be east or west')
    eoff = np.cos(angle) * ee + np.sin(angle) * en
    p = np.cos(psi) * rhat + np.sin(psi) * eoff
    normal = np.sin(psi) * rhat - np.cos(psi) * eoff
    q = np.cross(normal, p)
    if abs(np.linalg.norm(p) - 1) > 1e-9 or abs(np.linalg.norm(q) - 1) > 1e-9:
        raise AssertionError('Internal orbit unit vectors are invalid')
    return Orbit(a, float(np.sqrt(MU / a ** 3)), p, q)


def orbit_state(orbit: Orbit, t_s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    t = np.atleast_1d(np.asarray(t_s, dtype=float))
    theta = orbit.n_radps * t
    c, s = np.cos(theta)[:, None], np.sin(theta)[:, None]
    r_eci = orbit.a_m * (c * orbit.p + s * orbit.q)
    v_eci = orbit.a_m * orbit.n_radps * (-s * orbit.p + c * orbit.q)
    ct, st = np.cos(orbit.wE_radps * t), np.sin(orbit.wE_radps * t)
    r_ecef = np.column_stack([ct * r_eci[:, 0] + st * r_eci[:, 1],
                               -st * r_eci[:, 0] + ct * r_eci[:, 1], r_eci[:, 2]])
    v_rot = np.column_stack([ct * v_eci[:, 0] + st * v_eci[:, 1],
                              -st * v_eci[:, 0] + ct * v_eci[:, 1], v_eci[:, 2]])
    omega_cross_r = np.column_stack([-orbit.wE_radps * r_ecef[:, 1],
                                      orbit.wE_radps * r_ecef[:, 0],
                                      np.zeros_like(t)])
    return r_ecef, v_rot - omega_cross_r


def elevation_deg(orbit: Orbit, t_s: np.ndarray, r_rx: np.ndarray,
                  lat_deg: float, lon_deg: float) -> np.ndarray:
    rs, _ = orbit_state(orbit, t_s)
    los = rs - r_rx
    up = enu_axes(lat_deg, lon_deg)[2]
    return np.rad2deg(np.arcsin(np.clip((los @ up) / np.linalg.norm(los, axis=1), -1, 1)))


def pass_window(orbit: Orbit, r_rx: np.ndarray, lat_deg: float,
                lon_deg: float, min_elev_deg: float) -> tuple[float, float]:
    ts = np.arange(-900, 901, 1.0)
    els = elevation_deg(orbit, ts, r_rx, lat_deg, lon_deg) - min_elev_deg
    inds = np.flatnonzero(els >= 0)
    if len(inds) < 2:
        raise ValueError('No visible pass: check model or elevation mask')
    i0, i1 = int(inds[0]), int(inds[-1])
    f = lambda t: float(elevation_deg(orbit, np.array([t]), r_rx, lat_deg, lon_deg)[0] - min_elev_deg)
    return float(brentq(f, ts[i0 - 1], ts[i0])), float(brentq(f, ts[i1], ts[i1 + 1]))


def doppler_light_time(orbit: Orbit, t_rx_s: np.ndarray, r_rx: np.ndarray,
                      fc_hz: float) -> tuple[np.ndarray, np.ndarray]:
    t = np.atleast_1d(np.asarray(t_rx_s, dtype=float))
    tau = np.zeros_like(t)
    for _ in range(3):
        rs, _ = orbit_state(orbit, t - tau)
        tau = np.linalg.norm(rs - r_rx, axis=1) / C
    rs, vs = orbit_state(orbit, t - tau)
    d = rs - r_rx
    rho = np.linalg.norm(d, axis=1)
    doppler = -(fc_hz / C) * np.sum((d / rho[:, None]) * vs, axis=1)
    return doppler, rho


def interp_eph_hermite(eph: np.ndarray, times_s: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    t = np.atleast_1d(np.asarray(times_s, dtype=float))
    te = eph[:, 0]
    step = te[1] - te[0]
    if not np.allclose(np.diff(te), step, rtol=0, atol=1e-7):
        raise ValueError('Ephemeris time spacing must be uniform')
    i = np.clip(np.floor((t - te[0]) / step).astype(int), 0, len(te) - 2)
    s = (t - te[i]) / step
    s2, s3 = s*s, s*s*s
    h00, h10, h01, h11 = 2*s3 - 3*s2 + 1, s3 - 2*s2 + s, -2*s3 + 3*s2, s3 - s2
    d00, d10, d01, d11 = (6*s2 - 6*s)/step, (3*s2-4*s+1), (-6*s2+6*s)/step, (3*s2-2*s)
    r0, r1 = eph[i, 1:4], eph[i+1, 1:4]
    v0, v1 = eph[i, 4:7], eph[i+1, 4:7]
    r = h00[:, None]*r0 + h10[:, None]*step*v0 + h01[:, None]*r1 + h11[:, None]*step*v1
    v = d00[:, None]*r0 + d10[:, None]*v0 + d01[:, None]*r1 + d11[:, None]*v1
    return r, v


def doppler_from_ephemeris(eph: np.ndarray, t_rx_s: np.ndarray,
                           r_rx: np.ndarray, fc_hz: float) -> np.ndarray:
    t = np.atleast_1d(np.asarray(t_rx_s, dtype=float))
    tau = np.zeros_like(t)
    for _ in range(3):
        rs, _ = interp_eph_hermite(eph, t - tau)
        tau = np.linalg.norm(rs - r_rx, axis=1)/C
    rs, vs = interp_eph_hermite(eph, t - tau)
    los = rs-r_rx
    u = los / np.linalg.norm(los, axis=1)[:, None]
    return -(fc_hz/C) * np.einsum('ij,ij->i', u, vs)
