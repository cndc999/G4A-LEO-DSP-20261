# Doppler estimator and positioning algorithm

Two paths use the **same `input/` interface**, allowing honest comparisons.

## A. Reference L0: FFT + de-chirp

1. Each 0.1 s IQ segment is windowed and transformed using an FFT.
2. The maximum peak (with log-parabolic interpolation) gives coarse `f(t)`.
3. A local quadratic fit estimates Doppler rate `f_dot(t)`.
4. A 0.5 s segment is de-chirped and transformed for a fine frequency.
5. Peak contrast and local residuals mark the usable measurements.

## B. Phase-2: STFT + dynamic-programming ridge + de-chirp

**STFT is not the opposite of FFT:** each STFT column is an FFT of a window.
STFT adds time localization; ridge tracking enforces inter-window continuity.

File: `src/algorithm/phase2/estimate.py`.

1. Hann-windowed STFT: `N=1024` at 8 kHz (128 ms per frame).
2. Frame centers spaced `0.25 s` (intermediate ridge); FFT size `4096`.
3. Collect 10 separated local maxima from each STFT column.
4. Dynamic programming scores each candidate and its transition:

```text
emission(t,j) = peak_contrast_db(t,j)/10
transition(t,i->j) = 2 * [ (f(t,j)-f(t-1,i)) / (rate_max*dt) ]^2
score(t,j) = emission(t,j) + max_i[score(t-1,i)-transition(t,i->j)]
```

The best smooth path is recovered by backtracking; this is a Viterbi-like
**deterministic** dynamic-programming ridge tracker, not a trained model.

5. Apply local Savitzky-Golay cubic derivative to the tracked frequency. This
   supplies the Doppler rate used to de-chirp.
6. At one-second spacing, take a 0.5 s IQ segment with its center `tau=0`:

```text
x_dc(tau) = x(tau)*exp(-1j*pi*f_dot_hat*tau^2)
f_hat = peak of FFT(x_dc * Hann, NFFT=65536)
```

7. Use fine-FFT contrast and a smoothed residual to reject gross outliers.
   `snr_db` in the output is **spectral peak-to-median contrast**, not physical SNR.

**Window distinction:** 8 kHz / 4096 = 1.953 Hz *bin spacing*, while the
128 ms window determines physical resolving power; zero padding does not
magically increase fundamental frequency resolution.

## C. Position Solver

Use the satellite ephemeris to evaluate expected geometric Doppler for an
assumed receiver position `r_rx`. The receiver height is known in this model.

```text
u_k = (r_sat(tk)-r_rx)/||r_sat(tk)-r_rx||
f_geo(tk;r_rx) = -(fc/c)*dot(u_k,v_sat(tk))
s_k = (t_k-t_mid) / (0.5*(t_last-t_first))
f_model(tk;theta) = f_geo(tk;lat,lon) + b0 + b1*s_k
```

`theta=(East_displacement_m, North_displacement_m, b0_Hz, b1_Hz)`.
Here `b1_Hz` is the drift coefficient on normalized time; **it is not Hz/s**.
Conversion: `drift_hzps = b1_Hz / (0.5*observed_duration_s)`.

Ordinary baseline least squares:

```text
min_theta sum_k [f_model(tk;theta)-f_hat(tk)]^2
```

Advanced: MAP / generalized least squares with model selection
(`src/algorithm/phase2/position_map.py`):

```text
f_model(tk) = f_geo(tk;E,N) + b0 + b1*s_k + v*g(tk;E,N)
g(t) = 40.3e16/(c*fc) * dM(el(t))/dt             thin shell, 350 km (assumed)
C    = sigma_w^2*I + a*fc^2*2*pi^2*h_-2*min(t_i,t_j)   TCXO random-walk FM
J(theta) = r^T C^-1 r + sum_j ((theta_j-mu_j)/sd_j)^2,   r = f_model - f_hat
```

- Four nested models, `a in {0,1}` x {with/without `v`}, are fitted from each
  start (prior, mirror); BIC = `r^T C^-1 r + log det C + p*ln(n)` selects one.
  The solver never reads `error_level`: the data decide which terms exist.
- Priors: position N(prior centre, radius), effective VTEC N(20, 40) TECU,
  with the physical bound VTEC >= 0 (otherwise a small negative VTEC, which is
  ~0.94 correlated with position, absorbs residual model error).
- `sigma_w` is local: running median (41 epochs) of |2nd difference| of the pilot
  residual, because slant-range loss makes the pass ends noisier.
- `C^-1` is applied by whitening with the Cholesky factor (`solve_triangular`).
- Ephemeris RIC offsets are **not estimated** (with one pass their effect is
  ~100% correlated with receiver position, measured by CRB). Their effect is
  reported as a Schmidt consider covariance with assumed sigma 200/1000/300 m:
  `P_c = P + K S K^T`, `K = P J_m^T H_c`, where `H_c = d f/d RIC` (whitened).
- `result.json` gains diagnostic fields: `vtec_hat_tecu`, `model_*`, `bic`,
  `cov_en_formal_m2`, `cov_en_consider_m2` (allowed by agreement 5.6).

## D. Limits and scientific honesty

- **L1:** weak signal at pass ends; ridge continuity and robust LS can help.
- **L2:** offset/drift is absorbed by `b0,b1`; the TCXO random walk is not.
  Linearized CRB (Hanoi, 60 deg pass): even optimal GLS keeps ~150 m (1-sigma).
- **L3:** constant along-track ephemeris offset has correlation 1.00 with the
  receiver position (CRB), so no single-pass estimator removes it; the goal is
  an honest (consider) covariance.
- **L4:** one effective VTEC is observable from a single pass (CRB sd of
  position rises from ~0.8 m to ~2.3 m without clock noise), while ignoring
  30 TECU biases the position by ~1.8 km.
- One satellite + one pass can contain geometry ambiguities; known prior and
  known height remain constraints of this implementation.

A small residual means *Doppler fit* is good, NOT that positioning is accurate.
The evaluator must compare estimated receiver ECEF with hidden true receiver.
