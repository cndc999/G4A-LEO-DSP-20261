# Independent evaluator

- `validate.py`: input schema, physics, truth isolation, and L3 public-orbit bias.
- `evaluate.py`: ENU errors, frequency RMSE/bias, residual and timing.

Only evaluator modules may read case truth/ files. Do not import evaluator
inside the algorithm package. A low Doppler residual is not proof of an
accurate receiver position.
