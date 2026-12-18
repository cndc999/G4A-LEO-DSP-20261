# Algorithm

Reads only the public `input/` of a case and writes `output/doppler_estimates.csv` and
`output/result.json`. It never opens `truth/`; do not import the evaluator here.

| File | Role |
| --- | --- |
| `input.py` | Reads the public contract: `iq.bin`, `ephemeris.csv`, `meta.json` |
| `estimate.py` | Baseline Doppler: coarse FFT (0.1 s Hann window) + de-chirp fine FFT |
| `phase2/estimate.py` | Phase-2 Doppler: STFT + dynamic-programming ridge tracking + de-chirp fine FFT |
| `position.py` | Doppler position model, mirror-candidate check with the prior, nonlinear LS (`baseline`), dispatch to MAP (`phase2`) |
| `phase2/position_map.py` | MAP/GLS: TCXO random-walk clock covariance, effective-VTEC term (VTEC >= 0), BIC choice among 4 nested models, Schmidt consider covariance for the ephemeris offset |

Compare the two variants on the *same* data with `--algorithm baseline` or `--algorithm phase2`
(`scripts/run_phase2.py`, default `phase2`).

- Method and equations: `reports/ALGORITHM.md`.
- Results: `reports/PHASE2_METRICS_ANALYSIS.md` (100 paired cases). MAP clearly reduces the L4
  ionosphere error and gives a smaller L2 error; it cannot remove a single-pass ephemeris offset (L3).
