# Data directories (professor template)

- `baseline/`: Public baseline **L0** data. This is the reference dataset for comparing algorithms in either phase.
- `advanced/`: **Phase 2 challenge** data L1-L4 (SNR change, clock, orbit bias, ionosphere).
- `tests/`: Temporary multi-seed and cross-team test cases.

Each case uses `input/`, `truth/` and `output/`. Only `input/` should be shared for a blind cross-team evaluation; evaluator-only `truth/` must be withheld.

Large `iq.bin` files are generated locally and ignored by Git.
