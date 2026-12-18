# Independent evaluator

- `validate.py`: input schema, physics checks, truth isolation, and the size of the intentional L3
  public-ephemeris bias (writes `output/validation.json`).
- `evaluate.py`: compares `output/` with `truth/` and writes `output/metrics.json` with the
  Agreement §6 metrics: `position_error_horizontal_m`, `position_error_3d_m`, `doppler_rmse_hz`,
  `residual_rms_hz`, `runtime_s`, `success`, `n_used/n_total` (plus E/N/U errors and `doppler_bias_hz`).

Only evaluator modules may read a case's `truth/`. Do not import the evaluator inside the algorithm
package. A low Doppler residual is not proof of an accurate receiver position.
