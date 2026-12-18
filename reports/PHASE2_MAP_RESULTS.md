# Phase-2 results: MAP/GLS solver vs baseline (actual Python runs, 2026-12-18)

Supersedes the numbers in `PHASE2_SMOKE_RUNS.md` (old generator: L2 had no
clock noise, L4 used a fixed 350 km shell). Raw rows:
`artifacts/phase2_map_mc_2026-12-18.csv`. Single run per case, 10 cases per
level = the first 10 of each level in `organizer_private/challenge_100_configs.json`
(20 receiver locations worldwide). Synthetic data only; not a field result.

## 1. Data model used (agreement L0 + declared Phase-2 errors)

All levels keep the agreed constants: `fc 137.5 MHz`, complex `fs 8 kHz`,
circular orbit 550 km / 53 deg, mask 10 deg, prior radius 50 km, known height,
`C/N0 = 49.0309 dB-Hz` at TCA (config field `cn0_dbhz_tca`). L0 also keeps
max elevation 60 deg, east pass; only the receiver location and seed change.
Levels are cumulative:

| Level | Adds | Declared parameters |
|---|---|---|
| L1 | free-space amplitude `A ~ 1/rho`; C/N0 at TCA swept | {49.03, 43, 37, 33} dB-Hz, in `meta.json` |
| L2 | clock offset + linear drift + TCXO noise | +-1.5 ppm, drift, `h0 = 9.4e-20`, `h_-2 = 3.8e-21` (Morales et al. 2019) |
| L3 | constant RIC ephemeris offset | sigma 200 / 1000 / 300 m (per-case draw) |
| L4 | thin-shell ionosphere, mismatched to the solver | VTEC 10-65 TECU, drift +-0.003 TECU/s, `k_top` 0.6-0.9, shell 300-450 km |

L1-L4 also vary max elevation (35-75 deg) and pass side (declared scenario).

## 2. Algorithms compared

- **baseline**: FFT + de-chirp, nonlinear LS on (E, N, clock offset, drift).
- **phase2 (MAP/GLS)**: same Doppler estimates (STFT ridge + de-chirp), then
  `src/algorithm/phase2/position_map.py` (method in `docs/algorithm.md`):
  GLS with TCXO random-walk covariance, effective-VTEC term (VTEC >= 0),
  BIC selection of 4 nested models, Schmidt consider covariance for ephemeris.

## 3. Horizontal position error (m)

| Level | baseline median | baseline P95 | MAP median | MAP P95 | failures |
|---|---:|---:|---:|---:|---:|
| L0 | 1.3 | 2.1 | 1.4 | 2.3 | 0 / 0 |
| L1 | 2.2 | 13.7 | 2.4 | 8.0 | 0 / 0 |
| L2 | 147.5 | 490.3 | 114.2 | 513.9 | 0 / 0 |
| L3 | 683.8 | 1307.0 | 722.1 | 1285.9 | 0 / 0 |
| L4 | 2884.0 | 3381.0 | **819.3** | **1038.8** | 0 / 0 |

Consistency of the reported covariance (mean NEES, 2 dof, ideal = 2):

| Level | formal covariance | consider covariance |
|---|---:|---:|
| L0 | 10.3 | ~0 |
| L1 | 3.9 | ~0 |
| L2 | 1.7 | 0.16 |
| L3 | 113.1 | 1.09 |
| L4 | 62.3 | 1.56 |

VTEC: the ionosphere model was selected in 8 / 10 L4 cases and never in
L0-L3. Estimated effective VTEC was within 0-11 TECU of `k_top*VTEC`
despite the deliberately different shell height, `k_top` and drift. Not
selected: two passes at 35 / 45 deg with 18 / 12 TECU effective.

## 4. Reading the results honestly

- **L4 is the clear gain:** median 2884 -> 819 m (3.5x), P95 3381 -> 1039 m.
  What remains is close to the L3 + L2 floor, because levels are cumulative.
- **L3 is a physical floor, not a solver defect.** Linearized CRB on our own
  geometry: a constant along-track ephemeris offset has correlation 1.00 with
  receiver position for one pass. MAP does not improve accuracy there; what it
  adds is a covariance that matches the error (consider NEES ~1 vs 113 formal).
- **L2 (TCXO):** random-walk FM is not absorbed by offset + drift. CRB with
  optimal GLS is ~150 m (1-sigma, Hanoi 60 deg pass). MAP improves the median
  by ~23 % but not the P95; 10 cases cannot separate this from chance.
- **L0/L1:** equal within ~0.2 m median; MAP has a smaller L1 tail (P95 8.0 vs
  13.7 m) from local noise weighting at 33-37 dB-Hz. L0 formal NEES ~10 means
  the L0 covariance is optimistic: both solvers show a ~1 m error floor at
  49 dB-Hz whose cause was not identified (not verified: interpolation of the
  0.01-0.02 s frequency grid or light-time approximation).
- The DSP front end is not the bottleneck at these C/N0: even at 33 dB-Hz no
  case failed and Doppler RMSE stayed <= 0.08 Hz.
- Consider covariance always assumes TLE-class ephemeris error, so it is very
  conservative at L0-L2 (NEES ~0); use the formal one there.

## 5. Literature support (venue ranks not checked on scimagojr / CORE)

- Psiaki, "Navigation using carrier Doppler shift from a LEO constellation:
  TRANSIT on steroids", NAVIGATION 68(3), 2021 - batch WNLS, consider states.
- Amar & Weiss, IEEE Trans. Signal Processing 56(11), 2008 - ML / CRB for
  Doppler-based localization.
- Lopez et al., IEEE Trans. Geoscience and Remote Sensing 52(8), 2014 - Argos
  joint frequency + position estimation.
- Morales, Khalife & Kassas, 2019 - TCXO `h0`, `h_-2` values.
- Khalife & Kassas, 2019 - thin-shell ionosphere model for Orbcomm Doppler.
- Kay, Fundamentals of Statistical Signal Processing (estimation, model order
  selection) - GLS, BIC.
- No peer-reviewed paper was found that estimates VTEC from single-frequency
  Doppler of one satellite in one pass; this part rests on our own CRB table.
  Full research notes: workspace report "Thuật toán định vị Doppler LEO".

## 6. Reproduce

```bash
python scripts/run_map_benchmark.py --work-dir <scratch dir> --per-level 10
python -m pytest -q tests
```

About 1.5 GB of IQ for 50 cases; roughly 5 s per solver run per case.
