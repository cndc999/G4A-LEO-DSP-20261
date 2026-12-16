# Algorithm

- `input.py`: Read public contract `input/` (no truth access).
- `estimate.py`: L0 reference two-stage FFT + de-chirp estimator.
- `phase2/estimate.py`: Phase 2 STFT + dynamic-programming ridge tracking + de-chirp/fine FFT.
- `position.py`: Shared Doppler position model, using ordinary nonlinear LS (`baseline`) or weighted Huber (`phase2`); multi-start/mirror candidate check.

Compare algorithm variants on the *same* data package with `--algorithm baseline` or `--algorithm phase2`. The new method is not asserted to remove systematic ephemeris or ionosphere bias.
