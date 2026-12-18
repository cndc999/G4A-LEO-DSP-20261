# DSP Topic 4 | LEO Satellite Positioning | Team 4A

A complete, readable **Python** implementation in the **original university repository template**. The default algorithm has an L0 baseline and a Phase-2 research path. Python is permitted by the instructor.

**Website:** open `index.html` directly or publish this repository on any static web server. The website teaches the models and contains browser-side interactive experiments. It is NOT a Python execution environment, and Phase-2 browser experiments must not be confused with full Python benchmark results.

## Folder convention (same as instructor template)

The repository keeps the original root-level directories: `configs/`, `docs/`, `src/`, `data/`, `reports/`, `slides/`, `logs/`, `artifacts/` plus mandatory `GROUP_INFO.md`, `AI_USAGE.md` and `README.md`. The static `index.html`, test suite, and run scripts are supplementary and do not replace the template.

**`data/baseline/` = L0 reference cases; `data/advanced/` = Phase 2 challenge cases (L1–L4).**
The Phase 1 course deliverable is the *agreement*, not all baseline code. Both the original estimator and upgraded estimator can process the L0 case. The new modules are nested in `src/*/phase2/`. See [`docs/PHASES_AND_TEMPLATE.md`](docs/PHASES_AND_TEMPLATE.md).

## One-minute overview

```text
SATELLITE MODEL -> GENERATOR L0/L1/L2/L3/L4
                        |
          input/iq.bin + ephemeris.csv + meta.json
                        |
              STFT spectrogram (FFT per window)
                        |
           Viterbi-like Doppler ridge tracking
                        |
               Doppler-rate smoothing
                        |
               de-chirp + long FFT
                        |
        position solver (LS, or MAP/GLS + BIC model selection)
                        |
        output/result.json + doppler_estimates.csv
                        |
           evaluator reads protected truth/
```

### What is already implemented?

| Feature | File | Status |
| --- | --- | --- |
| L0: Kepler orbit, Doppler, complex AWGN IQ | `src/data_generator/generate.py` | Implemented, regression-tested |
| L1: SNR variation from slant range | `src/data_generator/phase2/errors.py` | Implemented |
| L2: clock ppm offset + linear drift | `src/data_generator/phase2/errors.py` | Implemented (no stochastic TCXO model) |
| L3: RIC-biased publicly supplied ephemeris | `src/data_generator/phase2/errors.py` | Implemented (simplified model) |
| L4: thin-shell ionospheric Doppler | `src/data_generator/phase2/errors.py` | Implemented (illustrative, not IRI data) |
| Baseline FFT + de-chirp | `src/algorithm/estimate.py` | Implemented |
| Phase-2 STFT + DP ridge + de-chirp | `src/algorithm/phase2/estimate.py` | Implemented |
| Ordinary LS solver (baseline) | `src/algorithm/position.py` | Implemented |
| MAP/GLS solver: TCXO clock covariance, VTEC term, BIC, consider covariance | `src/algorithm/phase2/position_map.py` | Implemented |
| Contract validation / independent evaluator | `src/evaluator/` | Implemented |
| Multi-seed experiment runner | `scripts/batch_evaluate.py` | Implemented |
| Public 13-tab teaching website | `index.html` | Included, static |

## Setup

Requires Python 3.11+ (NumPy, SciPy, Matplotlib for optional plots, pytest).

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
```

From the **repository root**, run:

```bash
# L0 end-to-end: original DSP / ordinary least squares
python scripts/run_phase2.py --config configs/baseline_L0.json --algorithm baseline

# L0 end-to-end: STFT ridge + MAP/GLS solver
python scripts/run_phase2.py --config configs/baseline_L0.json --algorithm phase2

# Phase-2 data: amplitude varies with satellite range
python scripts/run_phase2.py --config configs/phase2_L1.json

# Phase-2 data: additionally clock frequency offset and drift
python scripts/run_phase2.py --config configs/phase2_L2.json

# Phase-2 data: additionally biased public ephemeris
python scripts/run_phase2.py --config configs/phase2_L3.json

# Phase-2 data: additionally thin-shell ionosphere
python scripts/run_phase2.py --config configs/phase2_L4.json

# Use a different team's *input/* files, already complying with the interface:
python scripts/run_phase2.py \
    --mode algorithm \
    --algorithm phase2 \
    --case-dir data/tests/other_team_case

# Multiple seeds (creates full 31 MB input case per seed)
python scripts/batch_evaluate.py --config configs/phase2_L1.json --seeds 101 102 103
```

`--mode algorithm` reads only `input/` and creates `output/`. It does not use `truth/`. `--mode evaluate` is for locally owned cases with protected truth available.

## Repo structure (original template preserved)

```text
index.html                   # Static educational Phase-2 website, root requirement
configs/
  baseline_L0.json           # Original regression case
  phase2_L1.json           # Slant-range SNR
  phase2_L2.json           # Clock ppm + drift
  phase2_L3.json           # Biased ephemeris in RIC
  phase2_L4.json           # Thin-shell ionosphere
src/
  common/geometry.py         # ECI/ECEF, WGS-84, orbital pass, Doppler/light-time
  data_generator/
    phase2/errors.py          # Pure, readable L1-L4 physical models
    generate.py               # Time grid, IQ synthesis, output package
  algorithm/
    input.py                  # Reads public data contract only
    estimate.py               # Original FFT baseline
    phase2/estimate.py        # STFT, DP ridge, de-chirp/fine FFT
    position.py               # baseline LS, mirror case, dispatch to MAP
    phase2/position_map.py    # MAP/GLS + BIC model selection + consider covariance
  evaluator/
    validate.py               # Truth-isolated contract and physical checks
    evaluate.py               # ENU and Doppler metrics
scripts/
  generate_data.py           # Generator CLI
  run_baseline.py            # Legacy compatible L0 command
  run_phase2.py              # Main L0-L4 pipeline
  batch_evaluate.py          # Multi-seed experiments
  inspect_case.py            # Original inspection utility
  make_plots.py              # Original plotting utility
data/
  baseline/ advanced/ tests/ # Case directories generated on demand
reports/PHASE2_SMOKE_RUNS.md # Real single-seed smoke-test results
logs/ reports/ slides/ artifacts/ docs/ tests/  # Original template structure
```

## Data and sharing contract

Each generated case has:

```text
case_id/
  input/
    iq.bin                # interleaved little-endian complex float32, 8 bytes/sample
    ephemeris.csv         # t_s, ECEF position [m], ECEF velocity [m/s]
    meta.json             # sampling, frequency, prior, declared difficulty level
  truth/
    ground_truth.json     # receiver position and true simulation parameters
    truth_doppler.csv     # ideal Doppler and instantaneous baseband frequency
  output/
    doppler_estimates.csv # t_s, f_hat_hz, fdot_hzps, snr_db, used
    result.json           # estimated receiver and solver diagnostics
    metrics.json          # evaluator-only scores
    validation.json       # contract and physics check
```

Only `input/` is released as the blind **challenge** to other teams. Keep `truth/` private until authorized evaluation. Never put secrets or private datasets in the public `index.html`.

## Scientific limits (important)

- Benchmark (10 cases/level): `reports/PHASE2_MAP_RESULTS.md`. MAP/GLS removes most of the L4 ionospheric bias (median 2884 -> 819 m). The L3 ephemeris offset is unobservable from one pass (CRB correlation 1.00 with position); MAP only reports an honest consider covariance there. TCXO noise at L2 leaves a ~150 m CRB floor.
- The ~1.3 m L0 median is **synthetic data**, not a real-world guarantee. Use multi-seed benchmarks and cross-team data.
- The simulated L3 orbit displacement is **not** a full SGP4/TLE covariance model. L4 thin-shell TEC is not measured TEC.
- `success=true` reports numerical solver convergence, not a certification that the estimated position is accurate.
- `snr_db` output is FFT **peak-to-median contrast**; it is not calibrated radio receiver SNR. It is not used as a measurement weight.
- A known height and a receiver prior are currently assumed; a one-pass, one-satellite solution can have mirrored ambiguities.

Read [`docs/data-model.md`](docs/data-model.md), [`docs/algorithm.md`](docs/algorithm.md) and [`docs/interface.md`](docs/interface.md) for equations and contracts.

The originally supplied course template, `GROUP_INFO.md`, `AI_USAGE.md`, `configs/project.yaml`, work log and folder layout are preserved. Review and complete those administrative documents before public release.
