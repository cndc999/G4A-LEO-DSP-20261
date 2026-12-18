# Data Generator — Group 4A

The data generator produces synthetic data for the Doppler positioning problem: a LEO satellite passes across the sky while a
stationary receiver on the ground records its signal. Because we generate the data ourselves, we know the receiver's exact
position (the ground truth), so the error of any algorithm can be scored. This report answers three questions:

1. How is the data generated? — Section 3.
2. What rules does the data follow? — Sections 1, 2 and 5.
3. How is noise added to make the data progressively harder? — Sections 4 and 5.

## 0. Terms and abbreviations

| Abbreviation | Full form | Meaning |
|---|---|---|
| LEO | Low Earth Orbit | Low orbit, altitude roughly 300–2000 km; the baseline uses 550 km |
| ECI | Earth-Centered Inertial | Frame centred at the Earth's centre that does not rotate with the Earth |
| ECEF | Earth-Centered, Earth-Fixed | Frame centred at the Earth's centre that rotates with the Earth (the receiver is stationary in this frame) |
| WGS-84 | World Geodetic System 1984 | The Earth ellipsoid model used by GPS; gives latitude, longitude, height |
| ENU | East / North / Up | Local frame at the receiver; the "Up" axis is the normal to the WGS-84 ellipsoid |
| TCA | Time of Closest Approach | Time at which the satellite is closest to the receiver; here taken as the time of maximum elevation |
| Elevation ($\mathrm{el}$) | Elevation | Angle between the line of sight to the satellite and the receiver's horizontal plane |
| Mask | Elevation mask | Minimum elevation; below this threshold (baseline 10°) the signal is treated as not received |
| Pass | — | One passage of the satellite across the sky, from rise ($\mathrm{el}=\mathrm{mask}$) to set |
| I/Q | In-phase / Quadrature | Real part ($I$) and imaginary part ($Q$) of a complex signal sample |
| SNR | Signal-to-Noise Ratio | Ratio of signal power to noise power, measured over the full band $f_s$ |
| C/N0 | Carrier-to-Noise density | Ratio of carrier power to noise power spectral density (per 1 Hz), in dB-Hz; independent of $f_s$ |
| AWGN | Additive White Gaussian Noise | Additive noise with a flat spectrum and Gaussian distribution — the model of receiver thermal noise |
| TCXO | Temperature-Compensated Crystal Oscillator | Temperature-compensated quartz oscillator, the type commonly used in receivers |
| ppm | parts per million | One millionth; 1 ppm of 137.5 MHz is 137.5 Hz |
| RIC | Radial / In-track / Cross-track | Three directions attached to the satellite: along the radius, along the flight direction, normal to the orbital plane |
| TEC | Total Electron Content | Total number of electrons along the signal path, causing delay and frequency shift in the ionosphere |
| VTEC / STEC | Vertical / Slant TEC | TEC along the vertical / along the slant path to the satellite |
| TECU | TEC Unit | $1\,\text{TECU}=10^{16}\,\text{electron/m}^2$ |
| TLE | Two-Line Element | Widely used format for publishing satellite orbits; errors typically range from a few hundred metres to a few kilometres |
| Ephemeris | — | Table of satellite position and velocity over time, which the algorithm uses to solve for position |
| Prior | — | Initial position guess given to the algorithm, offset from the true position |
| Light-time | — | Propagation time of the signal from satellite to receiver, $\tau=\rho/c$ (a few ms) |
| Alias | — | A frequency above $f_s/2$ "folds" to a wrong value when sampled |
| Seed | — | Seed of the random number generator; the same seed produces the same data |

**General notation:** $f_c$ carrier frequency, $f_s$ sampling frequency, $c$ speed of light,
$r$ position, $v$ velocity, $\rho$ satellite–receiver range, $T_{\text{pass}}$ pass duration,
$\mathcal N(0,1)$ standard Gaussian random variable, $\mathcal U(a,b)$ random variable uniformly distributed on $\lbrack a,b\rbrack$.

## 1. Principles

- **One case = one satellite pass.** Each case has three folders:
  - `input/` — what the algorithm may read: `iq.bin` (signal), `ephemeris.csv` (orbit), `meta.json` (parameters);
  - `truth/` — the ground truth, read only by the evaluator: `truth_doppler.csv`, `ground_truth.json`;
  - `output/` — written later by the algorithm, validator and evaluator (the generator does **not** create this folder).
- **Noise increases over five levels** $\text{L0}\rightarrow\text{L4}$. Each level keeps all the noise of the previous level and adds
  one new noise source. So when the positioning error grows, we know which noise source caused it.
- **Same seed, same data.** All random values are generated from `seed` (`numpy.random.default_rng`). Each random source
  uses its own stream, so enabling one more noise source does not change the others:

  | Random source | Stream |
  |---|---|
  | AWGN $w\lbrack n\rbrack$ | $\text{seed}$ |
  | Clock frequency offset (only when the config does not give `clock_ppm`) | $\text{seed}+202$ |
  | RIC ephemeris offset | $\text{seed}+303$ |
  | TCXO random clock noise (L2+) | $\text{seed}+404$ |
  | Prior | $\text{seed}+1000$ |

- **All parameters live in one JSON file** (`configs/baseline_L0.json`, `configs/phase2_L1.json`, …,
  `configs/phase2_L4.json`). All quantities use SI units: m, s, Hz.

## 2. Baseline parameters

The baseline is the reference case with the least noise, used to test the whole system end to end.

| Parameter | Value |
|---|---|
| Carrier frequency, sampling frequency | $f_c=137.5\,\text{MHz}$, $f_s=8\,\text{kHz}$ (complex I/Q samples) |
| Orbit | circular, altitude $h_{\text{sat}}=550\,\text{km}$, inclination $i=53^\circ$ |
| Pass | maximum elevation $\mathrm{el_{max}}=60^\circ$, mask 10°, satellite passes east of the receiver |
| Receiver | Hanoi (21.0285°N, 105.8542°E), height $h=0$, stationary |
| Signal strength at TCA | $C/N_0=49.0309\,\text{dB-Hz}$ (config key `cn0_dbhz_tca`, as in the Agreement), equivalent to $\mathrm{SNR}=10\,\text{dB}$ over the 8 kHz band |
| Prior | published radius $R_{\text{prior}}=50\,\text{km}$; centre offset 20–37.5 km from the true position |
| Time steps | frequency: 10 ms (`f_inst_dt_s`; the challenge plan uses 20 ms); ephemeris: 1 s; ground truth: 0.1 s |

The L1–L4 configs (`configs/phase2_L1.json` … `phase2_L4.json`) keep every value of this table and only add the error
parameters of their own level (Section 4).

## 3. Data generation flow (`generate_case` in `generate.py`)

General idea: **choose the answer first, then build everything around it.** We place the receiver at a known position, find an
orbit that makes the satellite pass as intended, compute the Doppler the receiver would see, add noise, and then generate
the signal.

| Step | What it does | Output |
|---|---|---|
| 1 | Convert the receiver position to ECEF coordinates | $r_{\text{rx}}$ |
| 2 | Find an orbit that gives the desired maximum elevation | orbital plane $(\hat p,\hat q)$ |
| 3 | Find satellite rise, set and closest approach | $t_{\text{start}}$, $t_{\text{end}}$, $t_{\text{TCA}}$ |
| 4 | Compute satellite position and velocity over time | $r_{\text{sat}}(t)$, $v_{\text{sat}}(t)$ |
| 5 | Compute the Doppler seen by the receiver | $f_D(t)$ |
| 6 | Add the frequency errors (Section 4) | $f_{\text{inst}}(t)$ |
| 7 | Generate the I/Q signal and add noise | `iq.bin` |
| 8 | Write the orbit for the algorithm | `ephemeris.csv` |
| 9 | Write the ground truth, prior and parameters | `truth/`, `meta.json` |

Commands, run from the repository root (as in `configs/project.yaml`):

```bash
# L0: writes to data/baseline/<case_id>/
python scripts/generate_data.py --config configs/baseline_L0.json --validate
# L1-L4: writes to data/advanced/<case_id>/
python scripts/run_phase2.py --config configs/phase2_L4.json --mode generate
python scripts/run_phase2.py --config configs/phase2_L4.json --mode validate
```

### Step 1 — Receiver coordinates (`geodetic_to_ecef`)

The receiver position is given as latitude $\varphi$, longitude $\lambda$ and height $h$. To compute the range to the satellite,
we convert it to Cartesian ECEF coordinates using the WGS-84 Earth model:

$$
N=\frac{a}{\sqrt{1-e^2\sin^2\varphi}},\qquad
r_{\text{rx}}=\begin{bmatrix}(N+h)\cos\varphi\cos\lambda\\(N+h)\cos\varphi\sin\lambda\\(N(1-e^2)+h)\sin\varphi\end{bmatrix}
$$

where $a=6\,378\,137\,\text{m}$ is the equatorial radius and $e^2=f(2-f)$ with flattening $f=1/298.257223563$.

### Step 2 — Orbit design (`design_pass`)

We want the satellite to pass the receiver with a maximum elevation of exactly $\mathrm{el_{max}}$. Instead of trying many orbits,
we compute the orbit directly from three conditions: the maximum elevation equals $\mathrm{el_{max}}$; at time $t_{\mathrm{orb}}=0$
the satellite is closest to the receiver; the orbital inclination equals $i$.

1. From $\mathrm{el_{max}}$, find how far the satellite is from the receiver, expressed as the angle $\psi$ seen from the Earth's centre
   (law of sines in the triangle Earth centre – receiver – satellite):

$$
\sin\gamma=\frac{\rho_{\text{rx}}\cos\mathrm{el_{max}}}{a_{\text{sat}}},\qquad \psi=\frac{\pi}{2}-\mathrm{el_{max}}-\gamma
$$

2. Choose the direction $\hat e$ from the receiver towards the sub-satellite point so that the orbit has exactly inclination $i$;
   this gives the normal $\hat n$ of the orbital plane:

$$
\sin\phi=\frac{\sin\psi\sin(\mathrm{lat})-\cos i}{\cos\psi\,\cos(\mathrm{lat})},\qquad
\hat e=\cos\phi\,\hat e_E+\sin\phi\,\hat e_N,\qquad
\hat n=\sin\psi\,\hat r-\cos\psi\,\hat e
$$

3. The two basis vectors of the orbit: $\hat p$ points to the satellite at $t_{\text{orb}}=0$, $\hat q$ points along the flight direction:

$$
\hat p=\cos\psi\,\hat r+\sin\psi\,\hat e,\qquad \hat q=\hat n\times\hat p
$$

Here $\rho_{\text{rx}}=\lVert r_{\text{rx}}\rVert$; $\hat r=r_{\text{rx}}/\rho_{\text{rx}}$ is the direction from the Earth's centre to the receiver;
$\mathrm{lat}$ is the geocentric latitude of $\hat r$; $\hat e_E$, $\hat e_N$ are the east and north directions;
$a_{\text{sat}}=R_e+h_{\text{sat}}$ is the orbital radius with $R_e=6\,378\,137\,\text{m}$.
Taking $\phi$ makes the satellite pass east of the receiver, taking $\pi-\phi$ makes it pass west (`pass_side`). If no such orbit
exists ($\psi\le0$ or $\lvert\sin\phi\rvert>1$), the code stops with an error.

### Step 3 — Pass window and TCA

Elevation is the angle between the line of sight $\hat u$ (from receiver to satellite) and the receiver's horizontal plane:

$$
\mathrm{el}(t)=\arcsin\big(\hat u(t)\cdot\hat e_U\big),\qquad
\hat e_U=\begin{bmatrix}\cos\varphi\cos\lambda\\\cos\varphi\sin\lambda\\\sin\varphi\end{bmatrix}
$$

where $\hat e_U$ is the "straight up" direction at the receiver (the WGS-84 ellipsoid normal), the same way a GNSS receiver computes elevation.

- **Rise and set:** the times at which the elevation crosses the mask, $\mathrm{el}(t)=\mathrm{mask}$. The code scans $\mathrm{el}(t)$ every 1 s
  over [−900, 900] s, then solves exactly with `brentq`.
- **TCA:** the time of maximum elevation, found with `minimize_scalar`. Because the Earth rotates while the satellite moves and
  because Step 2 uses geocentric geometry, the TCA is shifted from $t_{\text{orb}}=0$ by up to about 8 s, and the actual maximum
  elevation differs from the design value by less than 0.06°. The actual values are stored in `t_tca_s` and `el_max_deg`.
- **Time origin:** all files use $t=t_{\text{orb}}-t_{\text{start}}$, i.e. $t=0$ is the satellite rise, which is also the first I/Q sample.
- **Number of samples:** $N_s=\lfloor T_{\text{pass}}\,f_s\rfloor+1$ with $T_{\text{pass}}=t_{\text{end}}-t_{\text{start}}$
  (baseline: $T_{\text{pass}}=489.7\,\text{s}$, $N_s=3\,917\,975$ samples).

### Step 4 — Satellite position and velocity (`orbit_state`)

On a circular orbit the satellite moves uniformly around the Earth with angular rate $n=\sqrt{\mu/a_{\text{sat}}^3}$,
where $\mu=3.986004418\cdot10^{14}\,\text{m}^3/\text{s}^2$ is the Earth's gravitational parameter. In the ECI frame:

$$
r_{\text{ECI}}(t)=a_{\text{sat}}\big(\cos(nt)\,\hat p+\sin(nt)\,\hat q\big),\qquad
v_{\text{ECI}}(t)=a_{\text{sat}}\,n\big(-\sin(nt)\,\hat p+\cos(nt)\,\hat q\big)
$$

The receiver is stationary on the rotating Earth, so we convert to the ECEF frame (which rotates with the Earth), with $\omega_E=7.2921159\cdot10^{-5}\,\text{rad/s}$:

$$
r_{\text{ECEF}}=R_z(-\omega_Et)\,r_{\text{ECI}},\qquad
v_{\text{ECEF}}=R_z(-\omega_Et)\,v_{\text{ECI}}-\omega_E\times r_{\text{ECEF}}
$$

The term $-\omega_E\times r_{\text{ECEF}}$ is the velocity component due to Earth rotation. Omitting it makes the Doppler of the
baseline pass wrong by up to about 146 Hz.

### Step 5 — Doppler (`doppler_light_time`)

Doppler is the frequency shift caused by the satellite's motion: when the satellite approaches, $f_D>0$; when it **recedes,
$f_D<0$ (`approaching_positive`). The curve $f_D(t)$ is S-shaped and crosses zero near the TCA.

The signal needs a time $\tau$ (a few ms) to reach the receiver, so the signal received at time $t$ was transmitted by the
satellite at $t-\tau$. The value of $\tau$ is found with three iterations, starting from $\tau=0$:

$$
\tau\leftarrow\frac{\lVert r_{\text{sat}}(t-\tau)-r_{\text{rx}}\rVert}{c},\qquad
\hat u=\frac{r_{\text{sat}}(t-\tau)-r_{\text{rx}}}{\rho},\qquad
f_D(t)=-\frac{f_c}{c}\,\hat u\cdot v_{\text{sat}}(t-\tau)
$$

The second-order factor $(1-\dot\rho/c)$ is neglected because it only changes the result by about 0.07 Hz. The algorithm uses
exactly this model, as specified in the Agreement.

### Step 6 — Instantaneous frequency

The frequency actually present in the signal is the Doppler plus the frequency errors of Section 4:

$$
f_{\text{inst}}(t)=f_D(t)+\Delta f_{\text{clock}}(t)+\Delta f_{\text{iono}}(t)
$$

This quantity is computed on a coarse grid $t_g$ (step `f_inst_dt_s` = 10 ms, from $t=0$ to
$\lceil T_{\text{pass}}\rceil+1\,\text{s}$), then linearly interpolated to each sample $t_n=n/f_s$.

Anti-alias check: $\max\lvert f_{\text{inst}}\rvert<0.45\,f_s=3600\,\text{Hz}$ is required; if violated, the generator stops with an error.

### Step 7 — I/Q signal

The signal is a carrier whose frequency $f_{\text{inst}}$ varies over time. Its phase is the running sum of the frequency over the
samples, and noise is then added:

$$
\varphi[n]=\varphi[n-1]+\frac{2\pi\,f_{\text{inst}}[n]}{f_s},\qquad
x[n]=A[n]\,e^{j\varphi[n]}+w[n]
$$

$A\lbrack n\rbrack$ is the amplitude and $w\lbrack n\rbrack$ the noise (Section 4). The signal is generated and written in 1 s blocks; the final
phase of each block carries over to the next block so the phase stays continuous. The file `iq.bin` is stored as little-endian
`float32`, ordered $I_0\,Q_0\,I_1\,Q_1\dots$, 8 bytes per sample (baseline: 31 343 800 bytes $\approx31.3\,\text{MB}$).

### Step 8 — Ephemeris

The algorithm needs to know where the satellite is, so the generator writes the satellite position and velocity every 1 s to
`ephemeris.csv` (ECEF WGS-84 frame). The table starts at $t=-1\,\text{s}$ and ends at $\lceil T_{\text{pass}}\rceil+1\,\text{s}$, slightly wider
than the pass so the algorithm can interpolate at both ends (baseline: 493 rows). From level L3 on, this table is deliberately
perturbed (Section 4, L3).

| Column | Meaning | Unit |
|---|---|---|
| `t_s` | time from the first sample of `iq.bin` | s |
| `x_m`, `y_m`, `z_m` | satellite position $r_{\text{sat}}$ | m |
| `vx_mps`, `vy_mps`, `vz_mps` | satellite velocity $v_{\text{sat}}$ | m/s |

### Step 9 — Ground truth, prior and metadata

**`truth_doppler.csv`** — the true Doppler, every 0.1 s from $t=0$, without AWGN, computed from the true orbit
(not the perturbed ephemeris). The evaluator uses this file to score the Doppler estimate.

| Column | Meaning | Unit |
|---|---|---|
| `t_s` | time from the first sample | s |
| `f_D_hz` | geometric Doppler $f_D$ | Hz |
| `f_inst_hz` | true signal frequency, averaged over each 0.1 s interval | Hz |

`f_inst_hz` is the **mean** frequency over $[t-0.05,\ t+0.05]$ s, computed as phase difference / time. The phase is
the trapezoidal integral of $f_{\text{inst}}$ on the grid $t_g$. A point sample is not used because, with the L2 white
frequency noise, the instantaneous frequency jumps from one grid step to the next and is not well defined. An earlier
version used a left Riemann sum, which made the L0 Doppler RMSE about 0.17 Hz instead of 0.006 Hz.

**Prior** (`select_prior`) — a "guessed" position given to the algorithm, deliberately offset from the true position
$(\varphi_0,\lambda_0)$ in a random direction, by a distance of 40–75 % of the published radius $R_{\text{prior}}=50\,\text{km}$:

$$
d=R_{\text{prior}}\cdot\mathcal U(0.4,\ 0.75),\qquad \theta\sim\mathcal U(0,\,2\pi)
$$

$$
\varphi_{\text{prior}}=\varphi_0+\frac{d\cos\theta}{M+h},\qquad
\lambda_{\text{prior}}=\lambda_0+\frac{d\sin\theta}{(N+h)\cos\varphi_0}
$$

Here $d$ is the offset distance and $\theta$ the offset direction; $M$ and $N$ are the WGS-84 radii of curvature at the receiver
(converting metres to radians). The lower bound 0.4 ensures the prior does not coincide with the answer; the upper bound 0.75
ensures the answer always lies inside the prior circle, as required by the Agreement.

**`meta.json`** — all the information the algorithm needs (frequencies, number of samples, start time, receiver height, prior,
mask, signal strength, file format, coordinate frame, sign convention) but no ground truth: the validator requires that this
file does not contain `rx_lat_deg`, `rx_lon_deg`, `rx_ecef_m` or `seed`.

**`ground_truth.json`** — the ground truth, read only by the evaluator: the true receiver position, `seed`, pass information
(`t_tca_s`, `el_max_deg`, `duration_s`, …), the errors actually applied (zero if the corresponding level is not reached) and the
true orbit.

## 4. Noise at each level

Real data always contains many kinds of error. We add them **one at a time**, one new source per level:

$$
x[n]=\underbrace{A[n]}_{L_1}\exp\!\Big(j\,2\pi\!\sum_{k\le n}\frac{f_D[k]+\overbrace{\Delta f_{\text{clock}}[k]}^{L_2}+\overbrace{\Delta f_{\text{iono}}[k]}^{L_4}}{f_s}\Big)+\underbrace{w[n]}_{L_0},
\qquad r_{\text{eph}}=r_{\text{sat}}+\underbrace{\Delta r(t)}_{L_3}
$$

A component whose level has not been reached is zero (except the amplitude, which stays at $A=A_{\text{TCA}}$).

| Level | Noise source | Affects | In practice |
|---|---|---|---|
| L0 | Thermal noise | I/Q samples | every receiver has a noise floor |
| L1 | Range-dependent amplitude | I/Q samples | a distant satellite gives a weak signal |
| L2 | Receiver clock | frequency $f_{\text{inst}}$ | a low-cost oscillator runs off frequency |
| L3 | Orbit error | `ephemeris.csv` | published orbits (TLE) are inaccurate |
| L4 | Ionosphere | frequency $f_{\text{inst}}$ | the signal passes through an ionised layer of the atmosphere |

### L0 — Thermal noise (AWGN)

Each I/Q sample gets complex Gaussian noise added. The signal amplitude is kept constant, $A=A_{\text{TCA}}=1$ (`a_tca`). The
signal strength is given as $C/N_0$ (key `cn0_dbhz_tca`), which does not depend on $f_s$. The noise density $N_0$ follows
from it, and the noise power per complex sample is $N_0 f_s$:

$$
N_0=\frac{A_{\text{TCA}}^2}{10^{(C/N_0)/10}},\qquad
\sigma^2=N_0\,f_s,\qquad
w[n]=\sqrt{\frac{\sigma^2}{2}}\,\big(\mathcal N(0,1)+j\,\mathcal N(0,1)\big)
$$

The noise power is split equally between the real and imaginary parts. With $C/N_0=49.0309\,\text{dB-Hz}$ and $A=1$:
$\sigma^2=8000/10^{4.90309}\approx0.1$, i.e. an SNR of 10 dB over the full band. Conversion:

$$
\mathrm{SNR}\,[\text{dB}]=C/N_0\,[\text{dB-Hz}]-10\log_{10}f_s=49.03-39.03=10
$$

`meta.json` stores both `cn0_dbhz_tca` and the derived `snr_db_over_fs_tca`.

### L1 — Range-dependent amplitude (`amplitude_from_range`)

The farther the satellite, the weaker the signal: power falls as $1/\rho^2$, so amplitude falls as $1/\rho$. The noise $\sigma^2$
is unchanged, so the SNR drops when the satellite is far away (the antenna is assumed isotropic):

$$
A(t)=A_{\text{TCA}}\,\frac{\rho_{\text{TCA}}}{\rho(t)}
\qquad\Longleftrightarrow\qquad
\mathrm{SNR}(t)=\mathrm{SNR_{TCA}}+20\log_{10}\frac{\rho_{\text{TCA}}}{\rho(t)}
$$

Baseline example: at TCA $\rho\approx630\,\text{km}$, at 10° elevation $\rho\approx1815\,\text{km}$, so the SNR at both ends of the pass is
about 9 dB lower than at TCA.

### L2 — Receiver clock error (`clock_frequency`)

The receiver oscillator does not run exactly at its nominal frequency, so every measured frequency is shifted by an extra amount.
The error consists of a fixed offset, a slow linear drift and the random noise of a TCXO, added to $f_{\text{inst}}$:

$$
\Delta f_{\text{clock}}(t)=\underbrace{f_c\cdot\mathrm{ppm}\cdot10^{-6}}_{\delta f_0}+\dot f_{\text{clock}}\,\big(t-t_{\text{mid}}\big)+\underbrace{f_c\,\frac{d\,\delta t(t)}{dt}}_{\text{TCXO noise}}
$$

1. **Fixed offset** $\delta f_0$: $\mathrm{ppm}$ is taken from `clock_ppm` in the config; if the config does not give it, the generator draws
   $\mathrm{ppm}\sim\mathcal U(-2,\,2)$ (stream $\text{seed}+202$), so $\lvert\delta f_0\rvert\le275\,\text{Hz}$.
2. **Drift** $\dot f_{\text{clock}}$ (in Hz/s, key `clock_drift_hzps`, default 0), referenced to the middle of the pass
   $t_{\text{mid}}=\tfrac12\big(\lceil T_{\text{pass}}\rceil+1\big)$. Hence `clock_offset_hz` in the ground truth is the frequency offset at mid-pass.

Example `configs/phase2_L2.json`: $\mathrm{ppm}=1.2\Rightarrow\delta f_0=165\,\text{Hz}$, $\dot f_{\text{clock}}=2\cdot10^{-4}\,\text{Hz/s}$.

3. **TCXO random noise** (`tcxo_clock_noise`, stream $\text{seed}+404$). This uses the standard two-state clock model, with
   clock time error $\delta t$ and fractional frequency $y=\dot{\delta t}$, driven by the power-law coefficients $h_0$ (white
   frequency noise) and $h_{-2}$ (random-walk frequency noise). The spectral densities are $S_{\delta t}=h_0/2$ and
   $S_y=2\pi^2h_{-2}$. Over one grid step $\Delta t$, the process noise covariance is

$$
\mathbf Q=\begin{bmatrix}S_{\delta t}\Delta t+S_y\Delta t^3/3 & S_y\Delta t^2/2\\ S_y\Delta t^2/2 & S_y\Delta t\end{bmatrix}
$$

   Correlated Gaussian increments are drawn through the Cholesky factor of $\mathbf Q$ and accumulated. The frequency error
   is $f_c\,\Delta(\delta t)/\Delta t$. The keys are `clock_h0` = $9.4\cdot10^{-20}$ and `clock_h_m2` = $3.8\cdot10^{-21}$,
   typical TCXO values (Morales, Khalife, Kassas, 2019).

The algorithm is allowed to estimate the offset and the drift together with the position (Agreement, Section 8), so these two
are mostly absorbed. The TCXO noise **cannot** be absorbed by two parameters. On the three L2 challenge cases, the clock
error ($f_{\text{inst}}-f_D$ from the ground truth) still has an RMS of 0.17–0.26 Hz after removing a straight line. This is the
part that makes L2 hard: the resulting position error floor is about 100–150 m (Cramér–Rao estimate of the team).

### L3 — Orbit (ephemeris) error (`perturbed_ephemeris`)

In practice, published orbits (TLE) are off by a few hundred metres to a few kilometres from the satellite's true position. We
simulate this by perturbing only `ephemeris.csv`; the signal and the ground truth are still generated from the true orbit. The
algorithm therefore solves for position with a slightly wrong orbit.

The offset is expressed in three directions attached to the satellite (RIC): $\hat r$ radial, $\hat i$ in-track (along the flight
direction), $\hat c$ cross-track (normal to the orbital plane):

$$
\hat r(t)=\frac{r}{\lVert r\rVert},\qquad
\hat i(t)=\frac{v-(v\cdot\hat r)\,\hat r}{\lVert v-(v\cdot\hat r)\,\hat r\rVert},\qquad
\hat c(t)=\hat r\times\hat i
$$

Each case draws the three offsets once (stream $\text{seed}+303$) and keeps them fixed for the whole pass:

$$
d_R=\sigma_R\,n_1,\quad d_I=\sigma_I\,n_2,\quad d_C=\sigma_C\,n_3,\qquad n_k\sim\mathcal N(0,1)
$$

$$
\Delta r(t)=d_R\,\hat r(t)+d_I\,\hat i(t)+d_C\,\hat c(t),\qquad
r_{\text{eph}}(t)=r_{\text{sat}}(t)+\Delta r(t)
$$

The velocity in the file is recomputed from the perturbed position (central difference, $\delta=0.01\,\text{s}$), so that position and
velocity are consistent:

$$
v_{\text{eph}}(t)=v_{\text{sat}}(t)+\frac{\Delta r(t+\delta)-\Delta r(t-\delta)}{2\delta}
$$

The default standard deviations `ephemeris_ric_sigma_m` are $(\sigma_R,\sigma_I,\sigma_C)=(200,\,1000,\,300)\,\text{m}$. The in-track direction has
the largest error, as with real TLEs. At an orbital speed of $\approx7.59\,\text{km/s}$, a 1000 m in-track offset is equivalent to a timing
error of about 0.13 s. The triple $(d_R,d_I,d_C)$ is stored in `ephemeris_ric_offset_m`.

### L4 — Ionosphere (`ionospheric_frequency`)

The signal passes through the ionosphere (an ionised layer of the atmosphere a few hundred kilometres up). As the satellite moves,
the signal path crosses different amounts of electrons, which shifts the received frequency further. This component is added to
$f_{\text{inst}}$.

The ionosphere is modelled as a thin shell at height $h_I$ (`iono_shell_m`). The more slanted the path (the lower the
elevation), the more electrons it crosses, expressed by the mapping (obliquity) factor $M$:

$$
M(\mathrm{el})=\left[1-\left(\frac{R_e\cos\mathrm{el}}{R_e+h_I}\right)^2\right]^{-1/2},\qquad
\mathrm{STEC}(t)=k_{\text{top}}\cdot\mathrm{VTEC}(t)\cdot10^{16}\cdot M\big(\mathrm{el}(t)\big)
$$

where $k_{\text{top}}$ is the fraction of electrons below the satellite. VTEC is no longer constant during a pass. It drifts
linearly around the configured value (key `vtec_rate_tecu_per_s`), centred at mid-pass:

$$
\mathrm{VTEC}(t)=\mathrm{VTEC}_0+\dot V\,\big(t-\tfrac12 t_{g,\text{last}}\big)
$$

The shell height, $k_{\text{top}}$ and $\dot V$ are deliberately **different from what a solver would assume** (for example the
team's solver uses a fixed 350 km shell and constant VTEC). This avoids an "inverse crime", where the data are generated
with exactly the model that the algorithm fits. The frequency error is proportional to the rate of change of STEC
(derivative computed with `numpy.gradient` on the grid $t_g$):

$$
\Delta f_{\text{iono}}(t)=+\frac{40.3}{c\,f_c}\cdot\frac{\mathrm{d}\,\mathrm{STEC}(t)}{\mathrm{d}t}
$$

A direct consequence: while the satellite rises (STEC decreasing), $\Delta f_{\text{iono}}<0$; at TCA, $\Delta f_{\text{iono}}=0$; while it sets
(STEC increasing), $\Delta f_{\text{iono}}>0$. With `configs/phase2_L4.json` ($\mathrm{VTEC}_0=30\,\text{TECU}$, $\dot V=0.002\,\text{TECU/s}$,
$k_{\text{top}}=0.8$, $h_I=420\,\text{km}$) and the baseline geometry, $\max\lvert\Delta f_{\text{iono}}\rvert\approx1.9\,\text{Hz}$. This value was measured by
generating the case twice, with and without VTEC, and differencing $f_{\text{inst}}$.

## 5. Challenge data generation

The challenge data is the set of cases used to score the teams' algorithms. The G4A challenge set has 100 cases
(5 levels, 20 cases per level), stored in `organizer_private/challenge_100_configs.json`.

A challenge case is built in four steps:

**Step 1 — Choose the noise level** L0–L4 (`error_level`). The level decides which noise sources are enabled (Section 4). With
$\mathbb{I}[\cdot]$ the indicator function ($\mathbb{I}=1$ when the condition holds, $\mathbb{I}=0$ otherwise), a case at level $\mathrm{L}\ell$ is generated by:

$$
A(t)=A_{\text{TCA}}\left(\frac{\rho_{\text{TCA}}}{\rho(t)}\right)^{\mathbb{I}[\ell\ge1]},\qquad
f_{\text{inst}}(t)=f_D(t)+\mathbb{I}[\ell\ge2]\,\Delta f_{\text{clock}}(t)+\mathbb{I}[\ell\ge4]\,\Delta f_{\text{iono}}(t)
$$

$$
x[n]=A[n]\,e^{j\varphi[n]}+w[n],\qquad
r_{\text{eph}}(t)=r_{\text{sat}}(t)+\mathbb{I}[\ell\ge3]\,\Delta r(t)
$$

**Step 2 — Choose the geometry.** The constants agreed in the Agreement are **the same for all 100 cases**: $f_c=137.5\,\text{MHz}$,
$f_s=8\,\text{kHz}$, $h_{\text{sat}}=550\,\text{km}$, $i=53^\circ$, mask 10°, receiver height 0, prior radius 50 km. What varies is:

| Parameter | L0 | L1–L4 |
|---|---|---|
| Receiver location | 20 secret locations on several continents, latitude −34° … +41°; each level uses all 20 | same |
| Maximum elevation $\mathrm{el_{max}}$ | 60° (Agreement) | 35°, 45°, 55°, 65°, 75° |
| Pass side | east (Agreement) | east or west |
| Seed, start time `t0_utc` | different per case; consecutive cases are 3 hours apart | same |

So an L0 challenge case differs from the agreed baseline only by the receiver location and the seed. The pass durations of
the 15 generated challenge cases range from 454 s to 496 s.

**Step 3 — Choose the signal strength.** $C/N_0$ at TCA is the agreed 49.0309 dB-Hz at every level except L1. L1 is the
"weak signal" level, so its cases cycle through four values:

| Level | $C/N_0$ at TCA | Equivalent SNR over 8 kHz |
|---|---|---|
| L0, L2, L3, L4 | 49.0309 dB-Hz | 10 dB |
| L1 | 49.0309, 43, 37, 33 dB-Hz | 10, 4, −2, −6 dB |

Keeping L2–L4 at the agreed $C/N_0$ means that the difference from L0 comes only from the added error sources.

**Step 4 — Draw the error magnitudes.** Each case independently draws a random set of error magnitudes within the ranges below
(minimum and maximum read from the 100-case plan). Every case's config contains all of these parameters, but a parameter only
takes effect once the level has enabled the corresponding noise source.

| Error | Config key | Range | Real-world basis |
|---|---|---|---|
| Clock frequency offset | `clock_ppm` | −1.48 … +1.53 ppm, i.e. $\lvert\delta f_0\rvert\le211\,\text{Hz}$ | commercial TCXOs are off by a few ppm |
| Clock frequency drift | `clock_drift_hzps` | $-4\cdot10^{-3}\ldots+4\cdot10^{-3}\,\text{Hz/s}$ | slow thermal drift over the few minutes of a pass |
| TCXO noise | `clock_h0`, `clock_h_m2` | $9.4\cdot10^{-20}$, $3.8\cdot10^{-21}$, fixed | typical TCXO (Morales, Khalife, Kassas, 2019) |
| Orbit error | `ephemeris_ric_sigma_m` | $\sigma_R=51\text{--}249\,\text{m}$; $\sigma_I=308\text{--}1198\,\text{m}$; $\sigma_C=63\text{--}349\,\text{m}$ | TLEs are off by hundreds of metres to kilometres, most in-track |
| Ionosphere | `vtec_tecu` | 10.3–64.3 TECU | daytime VTEC at low latitudes is typically a few tens of TECU |
| Ionosphere | `vtec_rate_tecu_per_s` | $-0.003\ldots+0.003$ TECU/s | VTEC changes slowly over a few minutes |
| Ionosphere | `k_top` | 0.60–0.90 | fraction of electrons below a 550 km satellite |
| Ionosphere | `iono_shell_m` | 307–449 km | the peak of the ionosphere lies roughly at 250–450 km |

The frequency $f_c=137.5\,\text{MHz}$ lies in the 137–138 MHz VHF band, the actual downlink band of LEO satellites such as
ORBCOMM or NOAA (APT).

**Generating and distributing the data.** The script `scripts/generate_challenge.py` takes the first 3 cases of each level
(15 cases in total), writes L0 to `data/baseline/` and L1–L4 to `data/advanced/`, checks them with `validate_case`, and then
creates `data/tests/challenge_15/manifest_public.csv` (public fields only):

```bash
python scripts/generate_challenge.py --plan organizer_private/challenge_100_configs.json --validate
```


## 6. Validation

Every case is checked automatically before use:

- `validate_case` ([`src/evaluator/validate.py`](../src/evaluator/validate.py)) writes its results to `output/validation.json`:
  - `meta.json` has all fields, the correct `interface_version` `1.0`, the correct format and conventions, and does not reveal the ground truth;
  - `iq.bin` is exactly $8N_s$ bytes; no invalid values (NaN, infinity); the ephemeris is evenly spaced and covers the whole pass;
  - the prior lies within the published radius; frequencies do not exceed the alias threshold $0.45\,f_s$;
  - the Doppler recomputed from the true orbit matches the ground truth to within 0.01 Hz at every level;
  - the Doppler computed from `ephemeris.csv` matches the ground truth to within 0.01 Hz at L0–L2; at L3–L4 the offset is only recorded, because it is intentional.
- `tests/` (pytest) checks each formula: WGS-84 coordinate conversion both ways; velocity matching the position derivative; Doppler with
  light-time; the `iq.bin` format; L1 amplitude $\propto1/\rho$; the L2 clock formula; L3 velocity matching the position derivative; L4 being zero
  when the elevation is constant and changing sign when the elevation reverses. The full suite currently has 19 tests, all
  passing (run 2026-12-18; the `base_L0` `iq.bin` must be generated first).

`validate_case` results on the 15 challenge cases regenerated on 2026-12-18 with the current generator (summarised by level):

| Level | Cases | $T_{\text{pass}}$ [s] | $\max\lvert f_{\text{inst}}\rvert$ [Hz] | Deviation: recomputed $f_D$ $\leftrightarrow$ ground truth [Hz] | Deviation: ephemeris Doppler $\leftrightarrow$ ground truth [Hz] |
|---|---|---|---|---|---|
| L0 | 3 | 488.8–489.7 | 2987.8 | $\le5.2\cdot10^{-11}$ | $<3\cdot10^{-8}$ |
| L1 | 3 | 475.2–491.8 | 3003.1 | $\le5.2\cdot10^{-11}$ | $<3\cdot10^{-8}$ |
| L2 | 3 | 486.2–495.3 | 3182.9 | $\le5.2\cdot10^{-11}$ | $<3.1\cdot10^{-8}$ |
| L3 | 3 | 454.3–494.8 | 3085.2 | $\le5.2\cdot10^{-11}$ | 2.65–3.92 |
| L4 | 3 | 454.2–495.9 | 3168.3 | $\le5.2\cdot10^{-11}$ | 2.20–2.76 |

All 15 cases pass the validator, and all frequencies stay below the 3600 Hz alias threshold. At L3–L4, the Doppler computed
from the ephemeris differs from the ground truth by a few Hz. This is exactly the error that was added.

Horizontal position error of the Phase-2 algorithm (MAP/GLS) on these 15 cases:

| Level | Errors of the 3 cases |
|---|---|
| L0 | 1.0–1.5 m |
| L1 | 0.1–5.7 m (C/N0 49 → 37 dB-Hz) |
| L2 | 79–235 m |
| L3 | 663–765 m |
| L4 | 402–978 m |

The error grows with the level, so the levels do get harder. The L2 jump (from metres to about 100 m) comes from the TCXO
noise. A statistical comparison of baseline vs Phase-2 on all 100 planned cases is in
[`reports/PHASE2_METRICS_ANALYSIS.md`](PHASE2_METRICS_ANALYSIS.md).

## 7. Limitations

- Ideal circular orbit: no Earth oblateness $J_2$, no real TLE/SGP4; one satellite, one pass; the receiver is stationary with a
  known height.
- The signal is an unmodulated carrier; isotropic antenna; no multipath, impulsive noise or troposphere.
- The clock noise uses fixed TCXO coefficients $h_0$, $h_{-2}$ from the literature, not values measured on the team's hardware;
  flicker frequency noise ($h_{-1}$) and temperature effects are not modelled.
- The orbit error is a fixed RIC offset for the whole pass, not a full TLE covariance model.
- The ionosphere is a single thin shell with a linearly drifting VTEC. $k_{\text{top}}$ and the shell height are drawn at random;
  they are simulation assumptions, not real TEC measurements (IRI, GNSS). No travelling disturbances or scintillation.
- Because each noise source has its own seed stream, the `baseline_L0` and `phase2_L1` … `phase2_L4` configs (same seed 101) share
  the same AWGN sequence and the same geometry, so the difference between two adjacent levels comes only from the added error
  source. In the challenge set each case has its own seed and geometry, so levels must be compared statistically over many cases.
- The 100-case plan is stored as JSON; the repository does not yet have a script that regenerates this plan from scratch.
