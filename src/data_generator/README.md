# Data Generator

| File | Role |
| --- | --- |
| `generate.py` | Deterministic L0-L4 generator and case packaging. L0: circular Kepler orbit (550 km, 53°), light-time Doppler, complex AWGN with noise set from C/N0 (`N0 = A²/10^(C/N0/10)`, `sigma² = N0·fs`) |
| `phase2/errors.py` | Phase-2 error models, cumulative by level |

| Level | Adds |
| --- | --- |
| L1 | Free-space amplitude `A ~ 1/rho`; C/N0 at TCA declared in `meta.json` |
| L2 | Clock offset (ppm) + linear drift + TCXO noise (two-state model, `h0`, `h_-2`) |
| L3 | Constant RIC offset applied to the public ephemeris only (not to the IQ) |
| L4 | Thin-shell ionosphere: drifting VTEC, shell height and `k_top` from the config |

Configs: `configs/baseline_L0.json`, `configs/phase2_L1..L4.json`. CLI: `scripts/generate_data.py`;
challenge set: `scripts/generate_challenge.py`. Full description and validation: `reports/DATA_GENERATOR.md`.

Formula terms are annotated with SI units. The generator writes ground truth to `truth/`, outside
`input/`, so the positioning algorithm cannot see it.
