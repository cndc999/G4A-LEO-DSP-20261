# Team information

- Team ID: 4A
- Topic: LEO SATELLITE POSITIONING
- Current interface version: 1.0 (agreed by 4A and 4B on 2026-12-08)
- Contact person: Dam The Anh

## Members

| Name | Student ID | Main responsibility | GitHub username |
|---|---|---|---|
| Dam The Anh | 202414607 | Leader | Dam595 |
| Nguyen Le Quang Anh | 202414611 | Member | cndc999 |
| Nguyen Dang Anh Dung | 202414619 | Member | anhdungwwhs-glitch |
| Tran Ngoc Huyen | 202414629 | Member | HuyennTran |

## Initial task allocation

This is only the initial plan. Record all changes in the work log.

| # | Work package | Main tasks | Person responsible | Collaborators |
|---|---|---|---|---|
| 1 | Orbit & L0 signal | `src/common/geometry.py`, `src/data_generator/generate.py`: circular orbit, ECI->ECEF, light-time Doppler, IQ + AWGN from C/N0 | Tran Ngoc Huyen | |
| 2 | Doppler estimation (DSP) + L1/L2 models | `src/algorithm/estimate.py`, `src/algorithm/phase2/estimate.py`: FFT, STFT, ridge tracking, de-chirp. Error models in `phase2/errors.py`: L1 range-dependent amplitude, L2 clock offset/drift + TCXO noise | Nguyen Le Quang Anh | |
| 3 | Position solver (baseline + MAP advanced) + L3/L4 models | `src/algorithm/position.py`: baseline nonlinear LS on (E, N, clock offset, drift), mirror ambiguity resolved with the prior. `src/algorithm/phase2/position_map.py` (advanced): MAP/GLS with TCXO random-walk clock covariance, effective-VTEC ionosphere term (VTEC >= 0), BIC choice among 4 nested models, Schmidt consider covariance for the L3 ephemeris offset; `tests/test_position_map.py`. Error models in `phase2/errors.py`: L3 ephemeris RIC bias, L4 thin-shell ionosphere. Results: `reports/PHASE2_METRICS_ANALYSIS.md` | Nguyen Dang Anh Dung | |
| 4 | Evaluator, challenge data & cross-test | `src/evaluator/`, `tests/`, `scripts/generate_challenge.py`, `scripts/batch_evaluate.py`, `scripts/run_map_benchmark.py`, `scripts/analyze_map_benchmark.py`: metrics and validity checks, paired baseline-vs-MAP benchmark (100 cases), truth isolation, challenge set for 4B (`input/` only, 48 h before the defence), run on 4B's data | Dam The Anh | |

Packages 2 and 3 both edit `src/data_generator/phase2/errors.py` (2: L1/L2 functions, 3: L3/L4 functions). Final evaluation of each algorithm uses team 4B's data, not only our own generator.

**Shared by the whole team:** technical report (`reports/`), A3 poster (`slides/`, instructor asked for an A3 sheet instead of slides), `index.html` demo, meeting minutes and work logs (`logs/`), `AI_USAGE.md`. Each member writes the report section and poster panel for their own work package.
