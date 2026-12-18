# Algorithm

- `input.py`: Read public contract `input/` (no truth access).
- `estimate.py`: L0 reference two-stage FFT + de-chirp estimator.
- `phase2/estimate.py`: Phase 2 STFT + dynamic-programming ridge tracking + de-chirp/fine FFT.
- `position.py`: Shared Doppler position model and mirror-candidate check; ordinary nonlinear LS (`baseline`), or dispatch to `phase2/position_map.py` (`phase2`).
- `phase2/position_map.py`: MAP/GLS with TCXO random-walk covariance, VTEC >= 0 term, BIC model selection, Schmidt consider covariance for ephemeris.

Compare algorithm variants on the *same* data package with `--algorithm baseline` or `--algorithm phase2`. The MAP solver removes most ionosphere bias but cannot remove a single-pass ephemeris bias (see `reports/PHASE2_MAP_RESULTS.md`).
