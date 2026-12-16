# PHASE 1 AGREEMENT - TOPIC 4: LEO Satellite Positioning

**Document ID:** LEO-T4-AG-1.0  
**Status:** L0 BASELINE AND INTERFACE 1.0 AGREED BY TEAMS 4A AND 4B (2026-12-08); PYTHON APPROVED BY INSTRUCTOR (2026-12-09)  
**Prepared by:** Team 4A, agreed with team 4B  
**Date:** 2026-12-08  
**Source of course requirements:** *0 - Introduction.pdf*, especially slides 8-11 and 19.

> Implementation language: Python. The instructor approved Python on 2026-12-09 with no additional conditions (`logs/meetings/meeting-2026-12-09.md`). The data format deliberately remains language-neutral so other teams can cross-test using Python or MATLAB.

## 1. Objective and Phase 1 deliverables

Establish an agreed *minimum reproducible positioning problem*, a cross-team input/output interface and an evaluator. Each team can later implement its own generator and algorithm (Phase 2) and cross-test on other teams' datasets. The baseline is not a claim of operational GNSS-independent navigation accuracy.

The deliverables for sign-off are: (a) baseline data model, (b) interface including measured data, ground truth, metadata, algorithm output and invocation, and (c) evaluator including metrics, units, validity conditions and execution procedure.

## 2. Problem and constraints

A single artificial LEO satellite transmits an unmodulated complex-baseband tone at a known carrier frequency. A stationary ground receiver measures a time-varying frequency shift over one visible satellite pass. Given I/Q measurements, satellite ECEF ephemeris, a coarse receiver prior and known receiver height, the algorithm estimates the receiver's horizontal position. The frequency estimator MUST derive measured frequency from I/Q; it may not read truth frequency or truth position.

One-pass Doppler positioning can be ambiguous (roughly mirror solutions around the ground track). **Known height and a coarse prior are explicitly part of the baseline; this limits the scope of the positioning claim.** Prior center must not equal true position by construction.

## 3. Baseline Data Model: L0 (agreed 2026-12-08)

| Parameter | Symbol / field | L0 value | Notes |
|---|---|---|---|
| Carrier frequency | `fc_hz` | 137500000 Hz | Agreed by 4A and 4B |
| Complex sample frequency | `fs_hz` | 8000 samples/s | IQ, signed frequency in (-fs/2, fs/2) |
| Satellite orbit | `h_sat_m`, `inc_deg` | Circular Keplerian; 550000 m; 53 deg | Earth rotation modeled; synthetic, no TLE/SGP4 |
| Satellite count | -- | 1 | One continuous pass |
| Elevation mask | `el_mask_deg` | 10 deg | Samples outside the pass are not part of the case |
| Planned pass geometry | `max_elev_deg`, `pass_side` | 60 deg, east | Proposal; impacts geometry/observability |
| Ground receiver | -- | Stationary, known height 0 m WGS-84 | True lat/lon secret to the algorithm |
| Reference receiver for sample case | -- | 21.0285 deg N, 105.8542 deg E | **Only** in generator/truth; not algorithm input |
| Prior | `prior` | Coarse center and 50000 m radius | Center displaced from truth; ensure truth is inside disk |
| C/N0 | `cn0_dbhz_tca` | 49.0309 dB-Hz | Equivalent to 10 dB SNR across fs=8000 Hz |
| Signal | -- | Constant-amplitude complex tone + AWGN | L0 only; no real-world modulation |
| Oscillator bias/drift | -- | 0 / 0 in the generator | Algorithm may fit unknown offset and drift |
| Ephemeris errors | -- | None | Accurate ECEF position and velocity |
| Ionosphere/troposphere | -- | None | Advanced levels only |
| Ephemeris sampling | -- | 1 s | Header and units defined below |
| Estimated Doppler hop | -- | 1 s | Algorithm choice, not an input-file constraint |
| Initial observation time | `t0_utc` | ISO 8601 UTC string | `t_s=0` is receipt time of first IQ sample |
| Random seed | -- | Fixed per test case | Stored in truth/test manifest, never required by solver |

Numeric values above are taken from Team 4A's `agreement/baseline_model.md`, with L0-only scope. They were agreed by teams 4A and 4B on 2026-12-08 (`logs/meetings/meeting-2026-12-08.md`).

## 4. DSP, geometry and sign conventions

Let `r_s(t)` and `v_s(t)` be satellite position and velocity in **the same ECEF coordinate frame** and `r_rx` the stationary receiver ECEF position; all position and velocity units are SI. The ECEF satellite velocity must include the Earth-rotation correction.

```
rho(t)  = norm(r_s(t) - r_rx)
u(t)    = (r_s(t) - r_rx) / rho(t)
f_D(t)  = -(fc/c) * dot(u(t), v_s(t))             [Hz]
fdot(t) = d f_D(t) / dt                          [Hz/s]
x[n]    = A * exp(1j * phi[n]) + w[n]
phi[n]  = 2*pi/fs * sum_{k=0}^{n} f_inst[k]     [rad]
```

- Sign: satellite approaching (negative range rate) -> positive Doppler; receding -> negative Doppler.
- `c = 299792458 m/s`, Earth gravitational parameter `mu = 3.986004418e14 m^3/s^2`, Earth rotation `wE = 7.2921159e-5 rad/s`.
- Earth: WGS-84 ellipsoid for ground geodetic-to-ECEF; circular Keplerian orbit in inertial coordinates converted to ECEF with the rotating-frame velocity term `v_ecef = Rz(-wE*t)*v_eci - omega_E x r_ecef`.
- Transmit/receive time: sample labels are **receive times**. For this proposal use light-time iteration `tau=norm(r_s(t-tau)-r_rx)/c` (3 passes); evaluate satellite state at transmit time. The small second-order relativistic factor is neglected. This approximation is shared by generator and algorithm.
- Noise: `C/N0[dB-Hz] = 10*log10(A^2/N0)` and `E[|w[n]|^2] = N0*fs`, with real and imaginary components each of variance `N0*fs/2`. `SNR_band[dB] = C/N0 - 10*log10(fs)`.
- Full IQ is the mandatory measured input for L0, not a precomputed Doppler track. Derived Doppler estimates are an algorithm output. FFT window length, interpolation and de-chirp method are free algorithm choices.
- All metadata numeric fields use radians only if named `_rad`; degrees for `_deg`. Length in meters, time in seconds, frequency in Hz.

## 5. Versioned interface: case package

**Interface version:** `1.0`, agreed by teams 4A and 4B on 2026-12-08. Any change to fields or semantics requires a new version agreed by both teams.

```
<case_id>/
  input/
    meta.json                  # solver may read
    ephemeris.csv             # solver may read
    iq.bin                    # solver may read
  truth/
    ground_truth.json         # evaluator only; never solver
    truth_doppler.csv         # evaluator only
  output/
    result.json               # solver writes
    doppler_estimates.csv     # solver writes
```

### 5.1 `input/iq.bin`

- Raw **complex64**, little-endian, interleaved single-precision float32: `I0,Q0,I1,Q1,...`.
- Number of samples = `meta.num_samples`; exact file size = `num_samples * 8` bytes.
- Sample time `t_s(n) = n/fs_hz`, `n` starts from zero.
- The signal is complex baseband with signed Doppler. Do not apply an undocumented carrier-frequency offset.

### 5.2 `input/ephemeris.csv`

Header **exactly**:

```csv
t_s,x_m,y_m,z_m,vx_mps,vy_mps,vz_mps
```

- Each row is a satellite state in ECEF coordinates at **receive-reference time `t_s`**, in SI units.
- Time axis is uniform, nominally 1 s; enough coverage to interpolate satellite state at `t_s - tau` (including at the first IQ sample).
- Velocities are ECEF derivatives of ECEF positions, not inertial velocities. Prefer cubic Hermite position+velocity interpolation.
- One satellite per baseline case. Multi-satellite cases require a new agreed interface version.

### 5.3 `input/meta.json` (minimum contract)

```json
{
  "interface_version": "1.0",
  "case_id": "base_L0",
  "error_level": "L0",
  "fc_hz": 137500000.0,
  "fs_hz": 8000.0,
  "num_samples": 3920000,
  "t0_utc": "2026-12-08T00:00:00Z",
  "rx_height_m": 0.0,
  "el_mask_deg": 10.0,
  "cn0_dbhz_tca": 49.0309,
  "prior": {"lat_deg": 21.1, "lon_deg": 105.7, "radius_m": 50000.0},
  "iq_format": "complex64_le_interleaved_iq",
  "ephemeris_frame": "ECEF_WGS84",
  "time_origin": "first_iq_sample_receive_time_s",
  "doppler_sign_convention": "approaching_positive"
}
```

**Important:** values in this example are illustrative schema values, not a valid complete case. The generator must fill actual `num_samples` and a prior whose center is within the announced radius of the true receiver. Never put `rx_lat_deg`, `rx_lon_deg` or `rx_ecef_m` in solver-visible metadata.

### 5.4 `truth/ground_truth.json`

Required fields: `rx_lat_deg`, `rx_lon_deg`, `rx_h_m`, `rx_ecef_m` (3-element meter array), `seed`; optional orbit-model parameters and true clock values for diagnostics. Evaluator alone reads this file.

### 5.5 `truth/truth_doppler.csv`

```csv
t_s,f_D_hz,f_inst_hz
```

`f_D_hz` is geometric Doppler; `f_inst_hz` is the exact instantaneous signal frequency including any clock/ionosphere effects. Uniform 0.1 s sampling is proposed for ease of evaluation. This file MUST NOT be used during estimation.

### 5.6 Algorithm outputs

`output/result.json`: at minimum `interface_version`, `success`, `lat_deg`, `lon_deg`, `h_m`, `ecef_m` (3 floats), `clock_offset_hz`, `residual_rms_hz`, `n_used`, `n_total`, `method`. Values may be null only when `success=false`, with a reason field.

`output/doppler_estimates.csv` header:

```csv
t_s,f_hat_hz,fdot_hzps,snr_db,used
```

`used` is `1` for accepted estimates and `0` otherwise. The solver MAY produce additional diagnostic fields but cannot remove required ones.

### 5.7 Invocation

Language-neutral contract: given a **case directory**, load only `<case>/input`, write only `<case>/output` and return success/failure. Proposed Python invocation:

```bash
python scripts/run_baseline.py --case-dir data/baseline/base_L0 --mode algorithm
```

Equivalent MATLAB wrapper is permitted if instructor requires MATLAB. **Both variants must consume and produce identical files**. The generator and evaluator are independent executables/functions.

## 6. Evaluator: metrics, units, validity, procedure

**Metrics (per case):**

1. `position_error_horizontal_m`: Euclidean error in the East/North components of `(r_est - r_true)` at the true receiver, meters.
2. `position_error_3d_m`: Euclidean 3D ECEF distance `norm(r_est - r_true)`, meters.
3. `doppler_rmse_hz`: RMSE between estimated instantaneous frequency and the interpolated `truth_doppler.f_inst_hz` at the estimate epochs, Hz (accepted points only).
4. `residual_rms_hz`: RMSE between measured Doppler and forward model at solved position, Hz.
5. `runtime_s`, `n_used`, `n_total`, `success`: reproducibility and diagnostic outputs.

**Validity requirements before scoring:**

- All required files exist; metadata, interface version and column names match.
- IQ size equals `8*num_samples`, all floats finite, fs positive, strictly ordered ephemeris times, adequate interpolation coverage.
- Known height and prior radius are provided. Ground truth is not present in solver-visible files.
- Pass satisfies agreed elevation mask; no I/Q aliasing (`max|f_inst| < 0.45*fs`).
- Algorithm produces finite latitude and longitude and valid status; failures counted (not silently omitted).
- **Fairness:** no reader of ground truth in algorithm code and no generation-specific hidden parameters read by the solver. A 50 km prior is part of the approved problem definition, not a secret shortcut; report its effect and test sensitivity if possible.

**Evaluation procedure:** generator creates case with a recorded seed -> validator checks input and physics -> algorithm runs using only input -> evaluator unlocks truth -> computes metrics -> publishes metrics and logs. Each team (4A, 4B) runs its algorithm on the other team's eligible cases. Keep generator-independent and solver-independent seeds.

**Provisional acceptance:** for Phase 1, ability to parse, process and report valid metrics on L0 is the essential functional baseline. No numeric accuracy pass/fail threshold has been imposed by the instructor's slides; teams 4A and 4B should agree on a target if needed (proposed target for synthetic L0: horizontal error below 100 m on a specified set of seeds and geometry cases, to be validated empirically).

## 7. Phase 1 / Phase 2 boundary and planned extensions

- **Phase 1:** share domain understanding, baseline model, interface, evaluator and approval. A functioning reference program is useful for demonstration but not required as an implemented Phase-1 deliverable by slide 10.
- **Phase 2:** independently implement and improve generators/algorithms, cross-test, show performance, write reports and defend.
- **Beyond L0:** L1 amplitude varies with slant range, L2 oscillator bias/drift, L3 ephemeris perturbations, L4 ionosphere; then multi-pass/multi-satellite, TLE+SGP4, filters and Monte Carlo. Each advanced behavior MUST be declared, not silently mixed into L0.
- HTML animation is a **presentation tool**, not a measurement source and not a replacement for DSP/positioning evaluation.

## 8. Decisions (teams 4A, 4B and instructor)

| Decision | Team 4A proposal | Final agreement/status |
|---|---|---|
| Language | Python 3.11+; neutral protocol; record any conditions from the instructor discussion | **AGREED 2026-12-09** (instructor), `logs/meetings/meeting-2026-12-09.md` |
| L0 model | 1 synthetic circular satellite, 550 km, 53 deg, stationary receiver at known height | **AGREED 2026-12-08** |
| Carrier / I/Q fs | 137.5 MHz, complex 8 kHz | **AGREED 2026-12-08** |
| L0 geometry | mask 10 deg; max elevation 60 deg, east pass | **AGREED 2026-12-08** |
| Signal delivered | Raw complex IQ + ECEF ephemeris | **AGREED 2026-12-08** |
| Initial prior | Coarse location within 50 km; center is not the truth | **AGREED 2026-12-08** |
| Clock | Truth zero at L0, solver may jointly estimate c0/c1 | **AGREED 2026-12-08** |
| Signal noise | CN0 49.0309 dB-Hz (10 dB band SNR) | **AGREED 2026-12-08** |
| Light-time | Use 3 fixed-point iterations and same model in solver | **AGREED 2026-12-08** |
| Time/coordinates | receive-relative seconds; ECEF SI; WGS84 geographic outputs | **AGREED 2026-12-08** |
| Interface | IQ binary + CSV + JSON, version 1.0 | **AGREED 2026-12-08** |
| Evaluator | Horizontal/3D position error, Doppler RMSE, validity checks | **OPEN** |
| Required thresholds | Functional scoring first; optional <=100 m L0 target | **OPEN** |
| Cross-test | Teams 4A and 4B exchange cases in agreed format | **OPEN** |

## 9. Review and sign-off

- Team 4A representative: Dam The Anh  Date: 2026-12-08
- Team 4B representative: _______________  Date: 2026-12-08
- Instructor approval (name/signature, or link to a recorded decision): __________________  Date: __________
- Approved interface version: 1.0 (teams 4A and 4B)
- Approval evidence (minutes, issue, commit, document): `logs/meetings/meeting-2026-12-08.md`, `logs/meetings/meeting-2026-12-09.md`

**The L0 baseline and interface 1.0 are agreed between 4A and 4B. Instructor approval of the full agreement, the evaluator thresholds and the cross-test procedure are still open.**
