# MATLAB -> Python reference map

This release is a **Python L0 reimplementation aligned with Team 4A's MATLAB L0 model**, not a verified line-by-line full port of all MATLAB L1-L4 features.

| Earlier MATLAB component | Python baseline component | Scope |
|---|---|---|
| `default_config.m` | `configs/baseline_L0.json` | L0 parameters |
| `llh2ecef_wgs84.m` / `circular_orbit_state.m` | `src/common/geometry.py` | WGS-84, ECI -> ECEF |
| `design_pass.m` / `doppler_light_time.m` | `src/common/geometry.py` | pass geometry / light-time Doppler |
| `generate_case.m` | `src/data_generator/generate.py` | L0 I/Q + ephemeris + truth |
| `validate_case.m` | `src/evaluator/validate.py` | L0 contract, physical consistency |
| `estimate_doppler.m` | `src/algorithm/estimate.py` | FFT -> dechirp FFT |
| `solve_position.m` / `locate_receiver.m` | `src/algorithm/position.py` | least squares, mirror start, prior |
| `evaluate_case.m` | `src/evaluator/evaluate.py` | position and Doppler scoring |
| HTML demos / plots | `src/visualization/html_demo.py` + `scripts/make_plots.py` | offline demo from generated orbit |

**Not migrated:** TCXO random walk, RIC orbit errors, ionosphere, amplitude loss L1-L4, real TLE/SGP4, additional seeds/multi-pass. These must not be claimed as completed.
