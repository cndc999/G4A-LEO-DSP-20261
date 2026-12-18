# DSP Topic 4 | LEO Satellite Positioning | Team 4A

Locate a static receiver on Earth from the Doppler curve of **one LEO satellite during one pass**, as a
fallback when GNSS is unavailable. The repository is a readable **Python** implementation (permitted by
the instructor) kept in the **original university repository template**: a data generator (L0-L4), a
baseline algorithm, an advanced Phase-2 algorithm, and an independent evaluator.

**Website:** open `index.html` directly in a browser (works offline, no server needed). It explains the
models step by step with interactive plots built from real runs of this code. It is not a Python
execution environment; the authoritative numbers are the Python benchmark results in `reports/`.
How the page is rebuilt: [`WEB_README.md`](WEB_README.md).

## One-minute overview

```text
GENERATOR (L0 baseline + L1..L4 error models)
        |
  input/iq.bin + ephemeris.csv + meta.json          truth/ (evaluator only)
        |                                                 |
  Doppler estimation                                      |
    baseline: coarse FFT + de-chirp fine FFT              |
    phase2  : STFT + DP ridge tracking + de-chirp FFT     |
        |                                                 |
  position solver                                         |
    baseline: nonlinear least squares                     |
    phase2  : MAP/GLS + BIC model selection               |
        |                                                 |
  output/result.json + doppler_estimates.csv  ---->  EVALUATOR -> metrics.json
```

## What is implemented

| Feature | File | Status |
| --- | --- | --- |
| L0: circular Kepler orbit, light-time Doppler, complex AWGN IQ from C/N0 | `src/data_generator/generate.py` | Implemented, tested |
| L1: free-space amplitude `A ~ 1/rho`, C/N0 swept per case | `src/data_generator/phase2/errors.py` | Implemented |
| L2: clock ppm offset + linear drift + TCXO noise (`h0`, `h_-2` two-state model) | `src/data_generator/phase2/errors.py` | Implemented |
| L3: constant RIC offset on the public ephemeris | `src/data_generator/phase2/errors.py` | Implemented (simplified, not SGP4/TLE) |
| L4: thin-shell ionosphere, drifting VTEC, shell height and `k_top` from config | `src/data_generator/phase2/errors.py` | Implemented (illustrative, not IRI data) |
| Baseline Doppler: coarse FFT + de-chirp fine FFT | `src/algorithm/estimate.py` | Implemented |
| Phase-2 Doppler: STFT + DP ridge + de-chirp fine FFT | `src/algorithm/phase2/estimate.py` | Implemented |
| Baseline solver: nonlinear LS on (E, N, clock offset, drift), mirror check | `src/algorithm/position.py` | Implemented |
| Phase-2 solver: MAP/GLS with TCXO random-walk covariance, VTEC >= 0 term, BIC over 4 nested models, Schmidt consider covariance | `src/algorithm/phase2/position_map.py` | Implemented |
| Contract validation + independent evaluator (Agreement §6 metrics) | `src/evaluator/` | Implemented |
| Challenge data generator (3 cases per level, `input/` + private truth) | `scripts/generate_challenge.py` | Implemented |
| Paired benchmark baseline vs MAP + statistics | `scripts/run_map_benchmark.py`, `scripts/analyze_map_benchmark.py` | Implemented |
| Teaching website (10 sections, offline) | `index.html` from `assets/web_template.html` | Implemented |

## Setup

Requires Python 3.11+ (NumPy, SciPy, Matplotlib, pytest).

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q          # 19 tests
```

## Run (from the repository root)

```bash
# One end-to-end case: generate -> validate -> algorithm -> evaluate
python scripts/run_phase2.py --config configs/baseline_L0.json --algorithm baseline
python scripts/run_phase2.py --config configs/baseline_L0.json      # --algorithm phase2 is the default
python scripts/run_phase2.py --config configs/phase2_L1.json        # amplitude follows slant range
python scripts/run_phase2.py --config configs/phase2_L2.json        # + clock offset, drift, TCXO noise
python scripts/run_phase2.py --config configs/phase2_L3.json        # + biased public ephemeris
python scripts/run_phase2.py --config configs/phase2_L4.json        # + thin-shell ionosphere

# Another team's case: reads only input/, writes output/ (no config needed)
python scripts/run_phase2.py --mode algorithm --algorithm phase2 --case-dir data/tests/other_team_case

# Generate only (optionally validate)
python scripts/generate_data.py --config configs/phase2_L2.json --validate

# Multi-seed run of one config (each case is ~31 MB of IQ)
python scripts/batch_evaluate.py --config configs/phase2_L1.json --seeds 101 102 103

# Challenge set for the other team (L0 -> data/baseline/, L1-L4 -> data/advanced/)
python scripts/generate_challenge.py

# Paired benchmark baseline vs MAP, then statistics
python scripts/run_map_benchmark.py --work-dir <scratch dir> --per-level 20 --out artifacts/phase2_map_mc6_2026-12-18.csv
python scripts/analyze_map_benchmark.py artifacts/phase2_map_mc6_2026-12-18.csv

# Rebuild index.html from the template and fresh demo runs
python scripts/export_web_data.py
```

`--mode` is one of `all` (default), `generate`, `validate`, `algorithm`, `evaluate`.
`--mode algorithm` reads only `input/` and writes `output/`; it never opens `truth/`.
`--mode evaluate` needs `truth/`, so it only works on cases we generated ourselves.

## Results (synthetic data, 100 paired cases, 2026-12-18)

20 cases per level, the same IQ file for both algorithms. Horizontal error in metres, median / P95.
Full analysis with all Agreement §6 metrics, Wilcoxon tests and bootstrap CIs:
[`reports/PHASE2_METRICS_ANALYSIS.md`](reports/PHASE2_METRICS_ANALYSIS.md). Raw rows:
`artifacts/phase2_map_mc6_2026-12-18.csv`.

| Level | Baseline | MAP/GLS | Paired test |
| --- | ---: | ---: | --- |
| L0 | 1.29 / 2.14 | 1.29 / 2.00 | no significant difference (p = 0.39) |
| L1 | 2.92 / 12.7 | 2.73 / 8.80 | no significant difference (p = 0.70) |
| L2 | 177 / 510 | 133 / 444 | MAP better in 15/20 cases (p = 0.015) |
| L3 | 633 / 1239 | 690 / 1249 | no significant difference (p = 0.96) |
| L4 | 1936 / 3274 | 867 / 1433 | MAP better in 19/20 cases (p = 3.8e-6) |

Both algorithms converged on 100/100 cases. MAP takes about 5 s per case, the baseline about 2 s.

## Repository structure (instructor template preserved)

```text
README.md  GROUP_INFO.md  AI_USAGE.md  WEB_README.md  requirements.txt
index.html                    # Teaching website (generated, offline)
assets/web_template.html      # Website source; scripts/export_web_data.py fills in the data
agreement/                    # L0 baseline model agreed in Phase 1
configs/
  baseline_L0.json            # L0 reference case
  phase2_L1..L4.json          # One reference case per error level
  project.yaml                # Template project metadata
src/
  common/geometry.py          # ECI/ECEF, WGS-84, orbital pass, Doppler/light-time
  data_generator/             # generate.py (L0 + packaging), phase2/errors.py (L1-L4)
  algorithm/                  # input.py, estimate.py, position.py, phase2/estimate.py, phase2/position_map.py
  evaluator/                  # validate.py, evaluate.py (only code allowed to read truth/)
  visualization/html_demo.py  # Offline L0 animation used by scripts/run_baseline.py
scripts/
  run_phase2.py               # Main L0-L4 pipeline
  run_baseline.py             # Legacy one-command L0 run + HTML animation
  generate_data.py            # Generator CLI
  generate_challenge.py       # Challenge set (CASES_PER_LEVEL = 3)
  batch_evaluate.py           # Multi-seed run of one config
  run_map_benchmark.py        # Paired baseline vs MAP benchmark
  analyze_map_benchmark.py    # Paired statistics on the benchmark CSV
  export_web_data.py          # Rebuild index.html
  inspect_case.py, make_plots.py
tests/                        # pytest: generator contract, baseline, phase2, MAP solver
data/
  baseline/                   # L0 cases
  advanced/                   # L1-L4 cases
  tests/challenge_15/         # Public manifest of the current challenge set
docs/                         # Interface, usage, agreement draft, inter-team data guide
reports/                      # ALGORITHM.md, DATA_GENERATOR.md, benchmark results and analysis
artifacts/                    # Benchmark CSVs and demo outputs
logs/meetings/ logs/work/     # Meeting minutes and work logs
slides/                       # A3 poster (instructor asked for a poster instead of slides)
organizer_private/            # Private challenge plan with true positions; must not be shared
```

## Data and sharing contract

```text
case_id/
  input/
    iq.bin                # interleaved little-endian complex float32, 8 bytes/sample
    ephemeris.csv         # t_s, ECEF position [m], ECEF velocity [m/s]
    meta.json             # sampling, carrier, C/N0, prior, known height, declared level
  truth/
    ground_truth.json     # receiver position and true simulation parameters
    truth_doppler.csv     # ideal Doppler and mean instantaneous frequency per 0.1 s
  output/
    doppler_estimates.csv # t_s, f_hat_hz, fdot_hzps, snr_db, used
    result.json           # estimated receiver and solver diagnostics
    metrics.json          # evaluator scores
    validation.json       # contract and physics checks
```

Only `input/` is released to the other team. `iq.bin` is ignored by Git (too large); keep `truth/` and
`organizer_private/` private until the authorized evaluation.

## Scientific limits

- All numbers come from **synthetic data**, not from a real receiver.
- L3: a constant ephemeris offset is not observable from one pass. MAP cannot remove it; it only reports
  an honest consider covariance for it.
- L2: TCXO random-walk FM is not absorbed by offset + drift; the CRB with optimal GLS is about 150 m
  (1-sigma, Hanoi 60° pass, `reports/PHASE2_MAP_RESULTS.md`).
- L3 is not a full SGP4/TLE error model, and L4 thin-shell TEC is not measured TEC.
- `success=true` means the solver converged numerically, not that the position is accurate.
- `snr_db` in the output is an FFT peak-to-median contrast, not a calibrated receiver SNR, and is not used as a weight.
- Height is assumed known and a 50 km prior is used to choose between the true solution and its mirror.

## Further reading

- Method and equations: [`reports/ALGORITHM.md`](reports/ALGORITHM.md), [`reports/DATA_GENERATOR.md`](reports/DATA_GENERATOR.md)
- Interface and usage: [`docs/interface.md`](docs/interface.md), [`docs/usage.md`](docs/usage.md),
  [`docs/INTERTEAM_DATA_GUIDE_VI.md`](docs/INTERTEAM_DATA_GUIDE_VI.md)
- Phase 1 / Phase 2 and the template: [`docs/PHASES_AND_TEMPLATE.md`](docs/PHASES_AND_TEMPLATE.md),
  [`docs/PHASE1_AGREEMENT_DRAFT.md`](docs/PHASE1_AGREEMENT_DRAFT.md)
