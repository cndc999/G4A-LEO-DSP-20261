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

Advanced weighted Huber least squares:

```text
min_theta sum_k rho_Huber( sqrt(q_k)*(f_model(tk;theta)-f_hat(tk)) )
q_k = clip(peak_contrast_db/30, 0.5, 1.5)
Huber threshold = 0.05 Hz on the weighted residual
```

`q_k` is a **relative heuristic** from signal contrast, not a calibrated
frequency-error variance. SciPy `least_squares(loss='huber')` implements the
robust objective. There are two initial locations (prior and approximate mirror).
The prior-radius rule and residual decide the chosen solution.

## D. Limits and scientific honesty

- **L1:** weak signal at pass ends; ridge continuity and robust LS can help.
- **L2:** offset/drift clock can be absorbed by `b0,b1` in the model.
- **L3:** systematic ephemeris bias cannot be removed by robust LS alone.
  Requires an external orbit uncertainty model or another independent observable.
- **L4:** ionospheric phase-rate can create a coherent bias. Without TEC
  side information, it is not automatically separable from geometry/clock.
- One satellite + one pass can contain geometry ambiguities; known prior and
  known height remain constraints of this implementation.

A small residual means *Doppler fit* is good, NOT that positioning is accurate.
The evaluator must compare estimated receiver ECEF with hidden true receiver.
