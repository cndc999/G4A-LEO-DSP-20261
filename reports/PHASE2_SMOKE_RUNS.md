# Phase-2 end-to-end smoke tests (actual Python runs)

> Superseded on 2026-12-18 by `PHASE2_MAP_RESULTS.md`: the generator (TCXO clock
> noise at L2, mismatched ionosphere at L4) and the Phase-2 solver changed.

Measured on 2026-12-16 in the exercise container with `seed=101` and the
included configuration files. All rows use **STFT ridge + de-chirp FFT +
weighted Huber nonlinear least squares**. These are single synthetic cases,
NOT a multi-seed benchmark or measured-satellite accuracy.

| Level | Generator + Validator + Algorithm + Evaluator | 2D horizontal error | Doppler RMSE | Used |
| --- | --- | ---: | ---: | ---: |
| L0 | PASS | 1.971 m | 0.005816 Hz | 490 / 490 |
| L1 | PASS | 2.586 m | 0.010938 Hz | 490 / 490 |
| L2 | PASS | 0.439 m | 0.011522 Hz | 490 / 490 |
| L3 | PASS | 567.797 m | 0.011522 Hz | 490 / 490 |
| L4 | PASS | 1295.537 m | 0.011411 Hz | 490 / 490 |

Example L2 `clock_ppm=1.2`, drift `0.0002 Hz/s`. L3 adds a seed-specific
random RIC displacement; L4 adds a 30 TECU thin-shell ionosphere. The model
levels are cumulative. The L2 result happens to be better than L1 for this
one seed and does NOT establish a statistical improvement.

**Interpretation:** the Phase-2 DSP tracker estimates instantaneous Doppler
well even under the test impairments; the L3/L4 location errors expose a
**model mismatch** in the location solver. An unknown biased ephemeris and
unknown ionospheric frequency drift are NOT removed by a Huber loss.
Solving L3/L4 reliably requires additional reference models/observables.

Baseline code was also re-run for L0 after the refactor: original ordinary
least-squares result remained around 1.971 m horizontal error and 0.005816 Hz
Doppler RMSE. The 17 included unit tests passed.

Reproduction:

```bash
python scripts/run_phase2.py --config configs/baseline_L0.json --algorithm phase2
python scripts/run_phase2.py --config configs/phase2_L1.json
python scripts/run_phase2.py --config configs/phase2_L2.json
python scripts/run_phase2.py --config configs/phase2_L3.json
python scripts/run_phase2.py --config configs/phase2_L4.json
```

The result `success` flag means **numerical convergence** and is not an
accuracy pass/fail criterion.
