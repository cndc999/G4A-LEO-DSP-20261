# Data Generator

- `generate.py`: Shared deterministic L0-L4 generator and data packaging. L0 path uses circular Kepler orbit, geometric Doppler and complex AWGN.
- `phase2/errors.py`: Phase 2 physical models (L1 amplitude, L2 clock, L3 RIC ephemeris bias, L4 thin-shell ionosphere).

All formula terms are annotated with SI units. The generator writes ground truth outside `input/`; the positioning algorithm cannot access those parameters.
