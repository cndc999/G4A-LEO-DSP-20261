# Data directories (instructor template)

- `baseline/`: **L0** cases (`base_L0` reference case and the L0 challenge cases `g4a_00x_l0`).
- `advanced/`: **Phase-2** cases L1-L4 (amplitude/C/N0, clock, ephemeris offset, ionosphere).
- `tests/`: cross-team and temporary cases; `tests/challenge_15/manifest_public.csv` lists the
  current challenge set (3 cases per level, from `scripts/generate_challenge.py`).

Each case has `input/`, `truth/` and `output/`. Only `input/` is shared for a blind cross-team
evaluation; `truth/` must be withheld until the authorized evaluation.

`iq.bin` files (about 30 MB per case) are generated locally and ignored by Git.
