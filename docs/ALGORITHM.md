# Doppler Estimation and Receiver Positioning from a Single Satellite Pass

## 1. Problem

A stationary receiver observes the signal of **one satellite** during **one pass**. The satellite's motion makes the received frequency vary over time. The shape of the Doppler curve depends on the receiver position, so that position can be recovered by solving the inverse problem.

| | Content |
|---|---|
| **Input** | Complex IQ (8 kHz), satellite ephemeris (position, velocity), carrier frequency $f_c$, prior position (prior), receiver altitude |
| **Intermediate output** | Doppler $\hat f(t_k)$, Doppler rate $\hat{\dot f}(t_k)$, spectral contrast, valid-measurement flag |
| **Final output** | Receiver latitude and longitude, frequency offset $b_0$, drift coefficient $b_1$; Phase-2 also reports the selected model, effective VTEC and a position covariance |

```mermaid
flowchart LR
    IQ[IQ 8 kHz] --> S[STFT]
    S --> D[Ridge tracking via DP]
    D --> G[Savitzky-Golay: Doppler rate]
    G --> C[De-chirp + fine FFT]
    IQ --> C
    C --> Q[Outlier rejection]
    Q --> P[MAP / GLS, 4 models]
    E[Satellite ephemeris, prior, altitude] --> P
    P --> B[BIC model selection]
    B --> R[Position, b0, b1, VTEC, covariance]
```

Both branches (L0 and Phase-2) use the **same `input/` interface** so that they can be compared fairly.

## 2. Principles

### 2.1. Signal model

Over a short segment, the signal is approximated as a linear chirp in noise:

$$x(\tau) = A\,e^{\,j\left(2\pi f\tau + \pi \dot f \tau^2 + \phi\right)} + w(\tau)$$

where $f$ is the frequency at the segment center ($\tau=0$), $\dot f$ is the rate of frequency change, and $w$ is noise.

### 2.2. Geometric Doppler

With the unit vector from the receiver to the satellite

$$\mathbf u_k = \frac{\mathbf r_{sat}(t_k)-\mathbf r_{rx}}{\lVert \mathbf r_{sat}(t_k)-\mathbf r_{rx}\rVert}$$

the Doppler shift of a stationary receiver is

$$f_{geo}(t_k;\mathbf r_{rx}) = -\frac{f_c}{c}\,\mathbf u_k \cdot \mathbf v_{sat}(t_k)$$

$\mathbf r_{sat}$, $\mathbf v_{sat}$ and $\mathbf r_{rx}$ must all be expressed in the ECEF frame.

## 3. Algorithm A — L0 (reference): FFT + de-chirp

The input is a little-endian float32 file with interleaved I and Q samples. One measurement is produced every 1 s.

1. Take an 8192-point FFT of a 0.1 s segment (Hann window), pick the largest peak, and apply parabolic interpolation on a log scale to obtain the coarse $f(t)$.
2. Fit a second-order polynomial over 11 neighboring points and take its derivative as $\dot f(t)$.
3. De-chirp a 0.5 s segment, take a 65536-point FFT, search for the peak within $\pm5$ Hz around the coarse value, and interpolate.
4. Keep points with contrast $\ge 10$ dB.
5. Fit a second-order polynomial over 11 points and reject points whose residual exceeds $5\times1.4826\times\mathrm{MAD}$ (the standard-deviation estimate has a floor of 0.001 Hz).
6. Report an error if fewer than 12 valid points remain.

## 4. Algorithm B — Phase-2: STFT + dynamic programming + de-chirp

Source code: `src/algorithm/phase2/estimate.py`.

The STFT is not opposed to the FFT: each STFT column is the FFT of one window. The STFT adds time localization, and ridge tracking enforces continuity between windows.

### 4.1. STFT

$$X(m,k)=\sum_{n=0}^{N-1} x[n+mH]\,w[n]\,e^{-j2\pi kn/N_{FFT}}$$

| Parameter | Value |
|---|---|
| Window $w$ | Hann, $N=1024$ (128 ms) |
| Hop $H$ | 2000 samples (0.25 s) |
| $N_{FFT}$ | 4096 (bin spacing 1.953 Hz) |
| Candidates per frame | 10 peaks, at least 6 bins apart (about 12 Hz) |
| Center of first frame | 0.25 s |
| Peak interpolation | Parabolic on a log scale |

Zero padding gives a denser frequency grid but does not increase the physical resolution, which is set by the window length.

### 4.2. Ridge tracking via dynamic programming

For candidate $j$ at frame $t$, with contrast $C(t,j)$ in dB:

$$E(t,j)=\frac{C(t,j)}{10}$$

$$T(t,i\to j)=2\left[\frac{f(t,j)-f(t-1,i)}{\dot f_{max}\,\Delta t}\right]^2$$

$$S(t,j)=E(t,j)+\max_i\big[S(t-1,i)-T(t,i\to j)\big]$$

with $\dot f_{max}=100$ Hz/s and $\Delta t=0.25$ s. These are constants of a soft penalty, not a hard limit.

Backtracking from the candidate with the largest $S$ in the last frame gives the smooth frequency path with the highest score. This is a **deterministic** Viterbi-style dynamic program, not a trained model.

### 4.3. Doppler-rate estimation

A third-order Savitzky–Golay filter is applied to the ridge: a polynomial is fitted in a sliding window of 21 frames (about 5 s) and then differentiated to obtain $\hat{\dot f}(t)$.

### 4.4. De-chirp and fine frequency estimation

Every 1 s, take a 0.5 s IQ segment with $\tau=0$ at its center:

$$x_{dc}(\tau)=x(\tau)\,e^{-j\pi \hat{\dot f}\tau^2}$$

$$\hat f=\arg\max_f \left|\mathrm{FFT}_{65536}\{x_{dc}(\tau)\,w_{Hann}(\tau)\}\right|$$

The peak is searched within $\pm16$ Hz around the ridge and then refined by parabolic interpolation on a log scale.

De-chirping gathers energy that is spread over many frequencies into one narrow peak.

### 4.5. Quality assessment

Let $\tilde f_k$ be the sequence $\hat f_k$ smoothed by Savitzky–Golay (11 points, order 3) and $e_k=\hat f_k-\tilde f_k$. A measurement is used when:

$$C_k>8\ \text{dB}\quad\text{and}\quad |e_k|<\max\big(0.3\ \text{Hz},\ 6\times1.4826\times\mathrm{MAD}(e)\big)$$

The `snr_db` field is the **peak-to-median ratio of the amplitude spectrum**, not a physical SNR.

| Output field | Meaning |
|---|---|
| `t_s` | Measurement time, 1 s apart |
| `f_hat_hz` | Fine frequency; for L2 and L4 it also contains clock and ionospheric components |
| `f_coarse_hz`, `fdot_hzps` | Ridge frequency and Doppler rate |
| `snr_db`, `stft_peak_db` | Contrast of the fine FFT and of the STFT ridge |
| `quality` | $q_k=\mathrm{clip}(C_k/30,\ 0.5,\ 1.5)$; still written, but no longer used by the solver |
| `used` | Valid-measurement flag |

## 5. Position solver

### 5.1. Measurement model

$$s_k=\frac{t_k-t_{mid}}{0.5\,(t_{last}-t_{first})}$$

$$f_{model}(t_k;\boldsymbol\theta)=f_{geo}(t_k;lat,lon)+b_0+b_1 s_k$$

$$\boldsymbol\theta=(\Delta E,\ \Delta N,\ b_0,\ b_1)$$

$\Delta E,\Delta N$ are the displacements (m) toward East and North. $b_0$ is in Hz. $b_1$ is the drift coefficient over normalized time, also in Hz:

$$\text{drift}_{Hz/s}=\frac{b_1}{0.5\,(t_{last}-t_{first})}$$

### 5.2. Baseline: least squares

$$\min_{\boldsymbol\theta}\sum_k\big[f_{model}(t_k;\boldsymbol\theta)-\hat f(t_k)\big]^2$$

Implemented in `src/algorithm/position.py` (`_candidate`), with `scipy.optimize.least_squares` and no weights.

### 5.3. Advanced: MAP / generalized least squares with model selection

Source code: `src/algorithm/phase2/position_map.py` (`solve_map`).

An earlier version used a weighted Huber loss with the heuristic weight $q_k$. On the team's Monte Carlo runs it did not beat the baseline, so it was replaced by the solver below.

**Extended measurement model**

$$\hat f_k = f_{geo}(t_k;E,N) + b_0 + b_1 s_k + v\,g(t_k;E,N) + \varepsilon^{clk}_k + w_k$$

| Term | Meaning |
|---|---|
| $v\,g(t_k)$ | Ionosphere, single thin shell at 350 km. $v$ is the effective VTEC (TECU), and $g(t)=\dfrac{40.3\times10^{16}}{c\,f_c}\dfrac{dM(el)}{dt}$ with mapping function $M(el)=1/\sqrt{1-\left(\frac{R_E\cos el}{R_E+h_{shell}}\right)^2}$. $dM/dt$ is computed by a central difference over ±0.5 s. |
| $\varepsilon^{clk}$ | Random-walk frequency noise of a TCXO: $\mathrm{Cov}(\varepsilon_i,\varepsilon_j)=q\,\min(\tau_i,\tau_j)$, $q=f_c^2\,2\pi^2 h_{-2}$, $h_{-2}=3.8\times10^{-21}$ (assumed value) |
| $w_k$ | White noise. Its level is estimated from the data (below). |

**Noise level from the data.** A pilot fit (white noise, no ionosphere) is run first. On its residual $r$, the second difference $\Delta^2 r$ removes the slowly varying part. The local variance is a rolling median of $|\Delta^2 r|$ over 41 epochs, times 1.4826, squared. The window is local because the noise grows near the edges of the pass. Since $\mathrm{Var}(\Delta^2 r)=6\sigma_w^2+2q$, this gives $\sigma_w^2=\mathrm{Var}(\Delta^2 r)/6$ for the white-noise model and $\sigma_w^2=\max(\mathrm{Var}-2q,\ 0.04\,\mathrm{Var})/6$ when the clock random walk is included.

**MAP cost.** With covariance $\mathbf C=\mathrm{diag}(\sigma_w^2)+a\,\mathbf C_{clk}$, $a\in\{0,1\}$, and Cholesky factor $\mathbf C=\mathbf L\mathbf L^T$:

$$J(\boldsymbol\theta)=\big\lVert \mathbf L^{-1}\big(\mathbf f_{model}(\boldsymbol\theta)-\hat{\mathbf f}\big)\big\rVert^2+\sum_j\left(\frac{\theta_j-\mu_j}{\sigma_j}\right)^2$$

Gaussian priors:
- $E,N$: centred on the prior position, $\sigma=$ prior radius (50 km).
- $b_0,b_1$: $\sigma=10^4$ Hz, practically uninformative.
- $v$: $\mathcal N(20,\ 40^2)$ TECU, with the hard bound $v\ge 0$ because STEC cannot be negative.

The fit uses `least_squares(method='trf')` with a 3-point Jacobian.

**Model selection.** Four nested models are fitted: {clock random walk: no/yes} × {ionosphere: no/yes}. The one with the smallest

$$\mathrm{BIC}=\big\lVert\mathbf L^{-1}\mathbf r\big\rVert^2+\ln\det\mathbf C+p\ln n$$

is kept, where $p$ is the number of parameters (4 or 5) and $n$ the number of measurements. The solver never reads `error_level` or the truth. The data decide which nuisance terms are present.

**Ephemeris error is not estimated.** With one pass, a constant along-track offset is about 100% correlated with receiver position (Cramér–Rao analysis of the team), so it cannot be estimated. Its effect is propagated as a Schmidt "consider" covariance:

$$\mathbf P_{con}=\mathbf P+\mathbf K\,\mathrm{diag}(200^2,\ 1000^2,\ 300^2)\,\mathbf K^T,\qquad \mathbf K=\mathbf P\,\mathbf J^T\mathbf L^{-1}\mathbf H_{RIC}$$

In this formula:
- $\mathbf P=(\mathbf J^T\mathbf J)^{-1}$ is the formal covariance.
- $\mathbf H_{RIC}$ is the Doppler sensitivity to radial, in-track and cross-track offsets, obtained by finite differences.
- The RIC standard deviations (m) are assumed values.

**Output fields** (in `result.json`, as allowed by agreement §5.6):
- `model_clock_random_walk`
- `model_ionosphere`
- `vtec_hat_tecu`
- `bic`
- `sigma_white_hz_median`
- `cov_en_formal_m2`
- `cov_en_consider_m2`

### 5.4. Choosing between the prior and the mirror solution

Both solvers start from two points: the prior, and its reflection across the approximate orbital plane. A start whose solution lies within the prior radius wins. If both or neither do, the solution with the smaller score wins. The score is the residual RMS for the baseline and the BIC for Phase-2.

## 6. Limitations

| Level | Issue | Can it be handled? |
|---|---|---|
| L1 | Weak signal at the edges of the pass | Local noise level in the solver; ridge tracking keeps the track |
| L2 | Clock offset, drift and TCXO random walk | Offset and drift go into $b_0,b_1$. The random walk is modelled by its covariance but cannot be removed, which leaves a floor of about 100–150 m (Cramér–Rao bound) |
| L3 | Constant ephemeris error | Not estimable with one pass; reported through the consider covariance only |
| L4 | Ionospheric Doppler | Estimated as one effective VTEC when BIC selects it. It is missed when VTEC is low. |

Other limitations:

- A single satellite and a single pass can give an ambiguous solution. The algorithm still needs a prior and a known altitude.
- $b_0,b_1$ are correlated with position, so adding them may reduce observability.
- With the current parameters, the STFT uses about 51% of the samples (128 ms window, 250 ms hop). The fine FFT uses about 50% (0.5 s segment, 1 s step).
- When the signal is very weak or absent, the outlier threshold grows with the MAD, so many wrong measurements can still be flagged as valid.
- A strong fixed-frequency interference tone can be tracked instead of the satellite signal.
- A small Doppler residual **does not prove** that the position is correct. GLS deliberately accepts a larger unweighted residual than plain LS when a clock random walk is present.
- The solver assumes a fixed shell height (350 km), $h_{-2}$ and RIC sigmas. The generator draws different values, but a real receiver may differ more.
- One pass (about 7–8 minutes) is not enough to fully separate a clock random walk from position; the L2 floor comes from this.
- Both algorithms show an unexplained error floor of about 1 m at L0.

## 7. Evaluation

Compare the estimated position with the true position (hidden from the algorithm) in ECEF:

$$e_{pos}=\lVert\hat{\mathbf r}_{rx}-\mathbf r_{true}\rVert$$

When comparing frequency estimators, L0 and Phase-2 must run on the same data, with the same prior and the same solver. Report the median, the 95th percentile, and the rate of choosing the mirror solution.

### 7.1. Results (2026-12-18)

The full pipelines (baseline vs Phase-2) were compared on the 100 scenarios of `organizer_private/challenge_100_configs.json`, 20 per level, with the same IQ file per case. Statistics are paired: Wilcoxon signed-rank test, and a bootstrap 95% CI of the median of (Phase-2 − baseline). Full analysis: `reports/PHASE2_METRICS_ANALYSIS.md`. Raw data: `artifacts/phase2_map_mc6_2026-12-18.csv`.

Horizontal error, which equals the 3D error because the altitude is known:

| Level | Baseline mean / median / P95 (m) | Phase-2 mean / median / P95 (m) | Phase-2 better | Wilcoxon p | Median difference [CI95] (m) |
|---|---|---|---|---|---|
| L0 | 1.25 / 1.29 / 2.14 | 1.31 / 1.29 / 2.00 | 10/20 | 0.39 | +0.04 [−0.08, +0.30] |
| L1 | 4.28 / 2.92 / 12.7 | 3.93 / 2.73 / 8.80 | 10/20 | 0.70 | −0.00 [−1.57, +0.52] |
| L2 | 243 / 177 / 510 | 204 / 133 / 444 | 15/20 | 0.015 | −23 [−91, −5.6] |
| L3 | 711 / 633 / 1239 | 705 / 690 / 1249 | 8/20 | 0.96 | +0.8 [−24, +16] |
| L4 | 2080 / 1936 / 3274 | 830 / 867 / 1433 | 19/20 | 3.8e-6 | −1154 [−1840, −401] |

Reading the table:
- **L4:** Phase-2 is better with statistical significance.
- **L2:** a trend in favour of Phase-2. It does not pass a Bonferroni correction over the 5 levels (threshold 0.01).
- **L0, L1, L3:** no significant difference.

Other agreement §6 metrics:
- **Success:** 100/100 cases for both algorithms.
- **Doppler RMSE:** identical for both, because the frequency estimates hardly differ.
- **Runtime:** Phase-2 takes about 5 s per case, the baseline about 2 s.
- **Residual RMS:** higher for Phase-2 at L0–L3, as expected for GLS (see §6).

The theoretical reference limit for **frequency** estimation of a single tone in white noise (Rife and Boorstyn, 1974), for a segment of length $T$ and carrier-to-noise density $C/N_0$:

$$\sigma_f^2 \ge \frac{3}{2\pi^2\,(C/N_0)\,T^3}$$

This formula assumes that the Doppler rate has been compensated correctly. It does not apply directly to position error.

## 8. Scientific basis

| Block | References | What is inherited | What our team designed |
|---|---|---|---|
| Hann window, STFT | [1], [2] | Short-time spectral analysis | $N$, $H$, $N_{FFT}$ |
| Frequency estimation, peak interpolation | [3], [4], [5] | DFT-based estimation, Cramér–Rao bound, interpolation | How segments are chosen |
| Chirp estimation | [6], [7] | Model and joint estimation of frequency and frequency rate | Two-step approach: ridge, then de-chirp |
| Ridge tracking | [8], [9], [10] | Frequency-line tracking by Viterbi, HMM, path optimization | Score functions $E$, $T$; 10 candidates |
| Local derivative | [11] | Sliding polynomial fit | Length 21 frames, order 3 |
| Robust fitting (earlier version, replaced) | [12] | Huber loss function | $\delta$, $q_k$ |
| Doppler positioning | [13], [14], [15], [16], [17] | Solving position from the Doppler of LEO satellites | $b_0,b_1$ parameterization, mirror initialization |
| MAP / GLS, consider covariance | [15], [21] | Batch nonlinear least squares with Gaussian priors; Schmidt "consider" states | Clock random-walk covariance, local noise estimate |
| Model selection | [22] | Bayesian information criterion | 4 nested models |
| Clock model (L2) | [23] | TCXO power-law coefficients $h_0$, $h_{-2}$ | Mapping to frequency covariance |
| Ephemeris and atmospheric errors (L3, L4) | [18], [19], [20] | Analysis of error sources | Effective VTEC (thin shell); ephemeris error as consider covariance |

### References

1. J. B. Allen, L. R. Rabiner, “A unified approach to short-time Fourier analysis and synthesis,” *Proc. IEEE*, 65(11):1558–1564, 1977. https://doi.org/10.1109/PROC.1977.10770
2. F. J. Harris, “On the use of windows for harmonic analysis with the discrete Fourier transform,” *Proc. IEEE*, 66(1):51–83, 1978. https://doi.org/10.1109/PROC.1978.10837
3. D. C. Rife, R. R. Boorstyn, “Single tone parameter estimation from discrete-time observations,” *IEEE Trans. Inf. Theory*, 20(5):591–598, 1974. https://doi.org/10.1109/TIT.1974.1055282
4. M. Gasior, J. L. Gonzalez, “Improving FFT frequency measurement resolution by parabolic and Gaussian spectrum interpolation,” *AIP Conf. Proc.*, 2004. https://doi.org/10.1063/1.1831158
5. E. Jacobsen, P. Kootsookos, “Fast, accurate frequency estimators,” *IEEE Signal Process. Mag.*, 24(3):123–125, 2007. https://ieeexplore.ieee.org/document/4205098
6. T. J. Abatzoglou, “Fast maximum likelihood joint estimation of frequency and frequency rate,” *IEEE Trans. Aerosp. Electron. Syst.*, 22(6):708–715, 1986. https://doi.org/10.1109/TAES.1986.310805
7. P. M. Djurić, S. M. Kay, “Parameter estimation of chirp signals,” *IEEE Trans. Acoust., Speech, Signal Process.*, 38(12):2118–2126, 1990. https://doi.org/10.1109/29.61538
8. R. L. Streit, R. F. Barrett, “Frequency line tracking using hidden Markov models,” *IEEE Trans. Acoust., Speech, Signal Process.*, 38(4):586–598, 1990. https://doi.org/10.1109/29.52700
9. R. A. Carmona, W. L. Hwang, B. Torrésani, “Characterization of signals by the ridges of their wavelet transforms,” *IEEE Trans. Signal Process.*, 45(10), 1997. https://doi.org/10.1109/78.640725
10. D. Iatsenko, P. V. E. McClintock, A. Stefanovska, “Extraction of instantaneous frequencies from ridges in time–frequency representations of signals,” *Signal Processing*, 125:290–303, 2016. https://doi.org/10.1016/j.sigpro.2016.01.024
11. A. Savitzky, M. J. E. Golay, “Smoothing and differentiation of data by simplified least squares procedures,” *Anal. Chem.*, 36(8):1627–1639, 1964. https://doi.org/10.1021/ac60214a047
12. P. J. Huber, “Robust estimation of a location parameter,” *Ann. Math. Statist.*, 35(1):73–101, 1964. https://doi.org/10.1214/aoms/1177703732
13. W. H. Guier, G. C. Weiffenbach, “A satellite Doppler navigation system,” *Proc. IRE*, 48(4):507–516, 1960. https://doi.org/10.1109/JRPROC.1960.287399
14. N. Levanon, “Quick position determination using 1 or 2 LEO satellites,” *IEEE Trans. Aerosp. Electron. Syst.*, 34(3):736–754, 1998. https://doi.org/10.1109/7.705883
15. M. L. Psiaki, “Navigation using carrier Doppler shift from a LEO constellation: TRANSIT on steroids,” *NAVIGATION*, 68(3):621–641, 2021. https://doi.org/10.1002/navi.438
16. Z. Tan, H. Qin, L. Cong, C. Zhao, “New method for positioning using IRIDIUM satellite signals of opportunity,” *IEEE Access*, 7:83412–83423, 2019.
17. M. Neinavaie, J. Khalife, Z. M. Kassas, “Exploiting Starlink signals for navigation: first results,” *Proc. ION GNSS+*, 2021. https://ece.osu.edu/sites/default/files/2022-09/Exploiting_Starlink_signals_for_navigation_first_results.pdf
18. D. A. Vallado, P. Crawford, R. Hujsak, T. S. Kelso, “Revisiting Spacetrack Report #3,” AIAA 2006-6753, 2006. https://celestrak.org/publications/AIAA/2006-6753/
19. N. Khairallah, Z. M. Kassas, “Ephemeris tracking and error propagation analysis of LEO satellites with application to opportunistic navigation,” *IEEE Trans. Aerosp. Electron. Syst.*, 60(2):1242–1259, 2024. https://doi.org/10.1109/TAES.2023.3325797
20. “Analysis of instantaneous Doppler positioning performance based on LEO satellite ephemeris errors,” *Remote Sensing*, 17(4):620, 2025. https://mdpi.com/2072-4292/17/4/620
21. S. M. Kay, *Fundamentals of Statistical Signal Processing, Vol. I: Estimation Theory*, Prentice Hall, 1993.
22. G. Schwarz, “Estimating the dimension of a model,” *Ann. Statist.*, 6(2):461–464, 1978. https://doi.org/10.1214/aos/1176344136
23. J. J. Morales, J. Khalife, Z. M. Kassas, 2019, TCXO clock parameters $h_0=9.4\times10^{-20}$, $h_{-2}=3.8\times10^{-21}$. https://par.nsf.gov/servlets/purl/10180902 (exact title and venue still to be checked)
