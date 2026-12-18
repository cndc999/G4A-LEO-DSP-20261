"""Phase-2 position solver: MAP / generalized least squares with model selection.

Measured Doppler f_k (1 s epochs) is modelled as

    f_k = f_geo(t_k; E, N) + c0 + c1*s_k + v*g(t_k; E, N) + clk_k + w_k

  f_geo  geometric Doppler from the public ephemeris (light-time, as baseline)
  c0,c1  receiver clock frequency offset and linear drift
  v*g    single-layer (thin-shell, 350 km) ionosphere: v = effective VTEC [TECU],
         g = 40.3e16/(c*fc) * dM(el)/dt  (Khalife & Kassas thin-shell model)
  clk    TCXO random-walk FM, covariance fc^2 * 2*pi^2*h_-2 * min(t_i, t_j)
  w      white noise (estimator noise + TCXO white FM), sigma_w from the data:
         var(2nd difference of residual) = 6*sigma_w^2 + 2*q_clk  (q_clk = 0 if no clock RW)

Cost (MAP, Gaussian):  r^T C^-1 r + sum_j ((theta_j - mu_j)/sd_j)^2,  C = sigma_w^2 I + a*C_clk.
Four nested models {a in (0,1)} x {with/without v} are fitted; BIC picks one
(Kay, Fundamentals of SSP Vol. II, model order selection). The solver never
reads error_level or truth: the data decide which nuisance terms are present.

Ephemeris error (radial/in-track/cross-track offset) is NOT estimated: with one
pass it is ~100% correlated with receiver position. It is propagated as a
Schmidt "consider" covariance using an assumed TLE-class sigma.
"""
from __future__ import annotations

import numpy as np
from scipy.linalg import solve_triangular
from scipy.ndimage import median_filter
from scipy.optimize import least_squares

from src.common.geometry import (
    A_WGS84, C, curvature_radii, doppler_from_ephemeris, enu_axes,
    geodetic_to_ecef, interp_eph_hermite,
)

TCXO_HM2 = 3.8e-21                         # assumed TCXO random-walk FM (Morales et al. 2019)
SHELL_M = 350_000.0                        # assumed ionospheric shell height
EPH_SIGMA_RIC_M = np.array([200.0, 1000.0, 300.0])   # assumed ephemeris accuracy (consider only)
VTEC_PRIOR = (20.0, 40.0)                  # mean, sd [TECU] of effective VTEC prior


def second_difference_var(resid: np.ndarray, window: int = 41) -> np.ndarray:
    """Local robust variance of the 2nd difference of residuals, one value per epoch.

    Noise is not constant over a pass (slant-range loss: ~-9.5 dB at the mask),
    so a running median of |d2| (MAD, Gaussian factor 1.4826) is used.
    """
    d2 = np.diff(resid, 2)
    local = median_filter(np.abs(d2 - np.median(d2)), size=window, mode="nearest")
    return np.maximum((1.4826*np.pad(local, 1, mode="edge"))**2, 1e-8)


def iono_rate(eph: np.ndarray, t: np.ndarray, rx: np.ndarray, lat: float,
              lon: float, fc: float) -> np.ndarray:
    """g(t) such that f_iono = VTEC[TECU]*g(t), thin shell at SHELL_M."""
    up = enu_axes(lat, lon)[2]

    def mapping(times):
        rs, _ = interp_eph_hermite(eph, times)
        los = rs - rx
        el = np.arcsin(np.clip(los @ up / np.linalg.norm(los, axis=1), -1, 1))
        q = A_WGS84*np.cos(el)/(A_WGS84 + SHELL_M)
        return 1.0/np.sqrt(1.0 - q**2)

    dm_dt = (mapping(t + 0.5) - mapping(t - 0.5)) / 1.0
    return 40.3e16/(C*fc) * dm_dt


def ric_sensitivity(eph: np.ndarray, t: np.ndarray, rx: np.ndarray, fc: float,
                    step_m: float = 10.0) -> np.ndarray:
    """d f_geo / d(RIC offset) [Hz/m], offset applied to public ephemeris rows."""
    r, v = eph[:, 1:4], eph[:, 4:7]
    radial = r/np.linalg.norm(r, axis=1)[:, None]
    along = v - np.sum(v*radial, axis=1)[:, None]*radial
    along /= np.linalg.norm(along, axis=1)[:, None]
    cross = np.cross(radial, along)
    base = doppler_from_ephemeris(eph, t, rx, fc)
    cols = []
    for axis in (radial, along, cross):
        shift = step_m*axis
        moved = eph.copy()
        moved[:, 1:4] += shift
        moved[:, 4:7] += np.gradient(shift, eph[:, 0], axis=0)
        cols.append((doppler_from_ephemeris(moved, t, rx, fc) - base)/step_m)
    return np.column_stack(cols)


def solve_map(t: np.ndarray, fhat: np.ndarray, eph: np.ndarray, fc: float, h: float,
              lat0: float, lon0: float, prior: dict) -> dict:
    """Fit the four nested models from one start (lat0, lon0) and return the BIC best."""
    n = len(t)
    nlat, nlon = curvature_radii(lat0, h)
    s = (t - 0.5*(t[0] + t[-1])) / (0.5*(t[-1] - t[0]))
    # Prior centre in the local E/N frame of this start point.
    pe = np.deg2rad(prior["lon_deg"] - lon0)*nlon
    pn = np.deg2rad(prior["lat_deg"] - lat0)*nlat
    tau = t - t[0]
    q_clk = fc**2 * 2*np.pi**2*TCXO_HM2          # Hz^2/s, random-walk FM of the TCXO
    c_clk = q_clk * np.minimum.outer(tau, tau)

    def position(theta):
        lat = lat0 + np.rad2deg(theta[1]/nlat)
        lon = lon0 + np.rad2deg(theta[0]/nlon)
        return lat, lon, geodetic_to_ecef(lat, lon, h)

    def model(theta, with_iono):
        lat, lon, rx = position(theta)
        f = doppler_from_ephemeris(eph, t, rx, fc) + theta[2] + theta[3]*s
        if with_iono:
            f = f + theta[4]*iono_rate(eph, t, rx, lat, lon, fc)
        return f

    def fit_model(chol, with_iono):
        mu = [pe, pn, 0.0, 0.0] + ([VTEC_PRIOR[0]] if with_iono else [])
        sd = [prior["radius_m"]]*2 + [1e4, 1e4] + ([VTEC_PRIOR[1]] if with_iono else [])
        mu, sd = np.array(mu), np.array(sd)

        def residual(theta):
            r = solve_triangular(chol, model(theta, with_iono) - fhat, lower=True)
            return np.concatenate([r, (theta - mu)/sd])

        theta0 = np.zeros(len(mu))
        theta0[2], theta0[3] = np.polynomial.polynomial.polyfit(
            s, fhat - model(theta0, False), 1)
        if with_iono:
            theta0[4] = VTEC_PRIOR[0]
        # STEC cannot be negative: one-sided constraint VTEC >= 0.
        lower = np.r_[[-np.inf]*4, [0.0]*with_iono]
        return least_squares(residual, theta0, method="trf", jac="3-point",
                             bounds=(lower, np.inf),
                             x_scale=np.r_[2e4, 2e4, 20.0, 5.0, [20.0]*with_iono],
                             ftol=1e-12, xtol=1e-12, gtol=1e-12, max_nfev=200)

    # Pilot white-noise fit: its residual (geometry removed) gives the noise level.
    pilot = fit_model(np.eye(n)*0.05, False)
    d2var = second_difference_var(model(pilot.x, False) - fhat)
    sigma_w = np.sqrt(d2var/6.0)

    best = None
    for clock_rw in (False, True):
        if clock_rw:
            cov = np.diag(np.maximum(d2var - 2.0*q_clk, 0.04*d2var)/6.0) + c_clk
        else:
            cov = np.diag(sigma_w**2)
        chol = np.linalg.cholesky(cov)
        logdet = 2.0*np.sum(np.log(np.diag(chol)))
        for with_iono in (False, True):
            fit = fit_model(chol, with_iono)
            cost = float(np.sum(fit.fun[:n]**2)) + logdet       # -2 log L (+const)
            bic = cost + len(fit.x)*np.log(n)
            if best is None or bic < best["bic"]:
                best = {"bic": bic, "fit": fit, "clock_rw": clock_rw,
                        "with_iono": with_iono, "chol": chol}

    fit, chol = best["fit"], best["chol"]
    lat, lon, rx = position(fit.x)
    # Formal posterior covariance from the whitened Jacobian (prior rows included).
    jac = fit.jac
    p_formal = np.linalg.inv(jac.T @ jac)
    # Schmidt consider term: bias of theta caused by unmodelled RIC ephemeris offsets.
    h_c = solve_triangular(chol, ric_sensitivity(eph, t, rx, fc), lower=True)
    gain = p_formal @ jac[:n].T @ h_c
    p_consider = p_formal + gain @ np.diag(EPH_SIGMA_RIC_M**2) @ gain.T
    resid = model(fit.x, best["with_iono"]) - fhat
    return {
        "success": bool(fit.success), "lat_deg": float(lat), "lon_deg": float(lon),
        "h_m": float(h), "ecef_m": rx.tolist(),
        "clock_offset_hz": float(fit.x[2]), "clock_rate_coef_hz": float(fit.x[3]),
        "vtec_hat_tecu": float(fit.x[4]) if best["with_iono"] else None,
        "model_clock_random_walk": best["clock_rw"], "model_ionosphere": best["with_iono"],
        "bic": best["bic"], "sigma_white_hz_median": float(np.median(sigma_w)),
        "cov_en_formal_m2": p_formal[:2, :2].tolist(),
        "cov_en_consider_m2": p_consider[:2, :2].tolist(),
        "residual_rms_hz": float(np.sqrt(np.mean(resid**2))), "nfev": int(fit.nfev),
    }
