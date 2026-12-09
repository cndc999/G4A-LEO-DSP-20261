# Python baseline L0 – run evidence (08/12/2026)

Method: synthetic circular LEO orbit -> 8 kHz complex I/Q AWGN -> FFT/dechirp Doppler tracking -> constrained nonlinear least squares -> evaluator. One seed (101), one pass, known height, 50 km prior.

Commands executed within package working directory:

```bash
python scripts/run_baseline.py --mode validate
python -m pytest -q
```

Output from case (`data/baseline/base_L0/output/metrics.json`):

| Metric | Observed |
|---|---:|
| Case duration | 489.74675 s |
| Complex IQ samples | 3,917,975 |
| Prior distance from truth | 21,237.64 m |
| Max ephemeris ↔ truth Doppler discrepancy | 2.7×10⁻⁸ Hz |
| Horizontal error | 1.971175 m |
| ECEF 3D error | 1.971175 m |
| Doppler RMSE | 0.0058163 Hz |
| Residual RMS | 0.0057617 Hz |
| Used estimates | 490 / 490 |
| Unit/smoke tests | 6 passed |

**Verification boundary:** physical consistency and shape checks passed on this simulated case. Browser HTML passed JavaScript syntax check, but local browser sandbox prevented full visual QA screenshot. Student team should open the HTML on its computer and inspect it before presentation. Not verified across multiple geometry/seeds or against real satellite data. These are proposed Team 04 metrics, not teacher-approved scoring thresholds.
