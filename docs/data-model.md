# Data Generator: L0-L4 models (Python implementation)

The synthetic generator has an explicit chain: orbital state -> line of sight ->
Doppler -> instantaneous frequency -> phase -> complex baseband IQ -> AWGN.

## 1. Orbit and pass

- `h_sat_m=550000`: height of satellite above the model Earth, NOT slant range.
- `inc_deg=53`: orbital inclination relative to the equator, NOT elevation.
- `max_elev_deg=60`: desired maximum pass elevation, determined by pass geometry.
- `el_mask_deg=10`: observation window begins/ends when elevation reaches 10 deg.

For a circular Kepler orbit:

```text
a = Re + h_sat                      [m]
n = sqrt(mu/a^3)                   [rad/s]
v = sqrt(mu/a)                     [m/s]
r_ECI(t) = a * (p*cos(n*t) + q*sin(n*t))
v_ECI(t) = a*n*(-p*sin(n*t) + q*cos(n*t))
```

`p` and `q` are orthonormal orbit-plane directions. Rotation from ECI to ECEF
subtracts the Earth-rotation term from ECEF velocity. The generator uses a
WGS-84 receiver and a light-time correction before computing Doppler.

## 2. Doppler and complex phase

With `u=(r_sat-r_rx)/||r_sat-r_rx||` and stationary receiver in ECEF:

```text
f_D(t) = -(fc/c) * dot(u(t), v_sat(t))       [Hz]
f_inst(t) = f_D(t) + df_clock(t) + df_iono(t)
phi[n] = phi[n-1] + 2*pi*f_inst[n]/fs       [rad]
x[n] = A[n]*exp(1j*phi[n]) + w[n]
```

`fc=137.5 MHz`, `fs=8000 complex samples/second`; the alias guard is
`max|f_inst| < 0.45*fs = 3600 Hz`. The noise convention is:

```text
SNR_TCA = 10^(snr_tca_db/10)
E|w[n]|^2 = A_TCA^2/SNR_TCA
w[n] = sqrt(E|w|^2/2)*(N(0,1)+1j*N(0,1))
C/N0 [dB-Hz] = snr_tca_db + 10*log10(fs)
```

## 3. Cumulative challenge levels

### L0: baseline

`A(t) = A_TCA`, `df_clock = df_iono = 0`, exact public ephemeris.
Only Gaussian noise is random.

### L1: slant-range attenuation

```text
rho(t) = ||r_sat(t)-r_rx||
A(t) = A_TCA * rho_TCA/rho(t)
SNR(t) [dB] = SNR_TCA[dB] + 20*log10(rho_TCA/rho(t))
```

The **AWGN power remains fixed** while the voltage amplitude falls at the
beginning and end of the pass. This is a free-space/isotropic antenna model.

### L2: oscillator frequency offset and drift

```text
df_clock(t) = fc*clock_ppm*1e-6 + clock_drift_hzps*(t-t_mid)
```

`clock_ppm=1.2` in the example is **chosen for testing**, not measured.
At 137.5 MHz, `+2 ppm = +275 Hz`. The generator does not claim to simulate
a physical TCXO Allan-deviation noise model. There is no stochastic clock
noise unless a separate measured/stochastic model is added.

### L3: inaccurate public ephemeris

`truth` uses the exact generated orbit. The receiver is handed a deliberately
biased `input/ephemeris.csv`. Within each pass, the displacement is fixed in a
rotating local RIC basis, with a random seed-specific vector:

```text
delta_r(t) = d_R*e_radial(t) + d_I*e_along(t) + d_C*e_cross(t)
public_r(t) = true_r(t) + delta_r(t)
public_v(t) = true_v(t) + derivative(delta_r(t))
```

The displacement amplitudes are drawn from a normal law with illustrative
standard deviations 200 m radial, 1000 m along, 300 m cross. The velocity is
the derivative of the public position, not an independent random perturbation.
The magnitude and sign are saved only inside `truth/ground_truth.json`.

### L4: simple thin-shell ionospheric frequency shift

```text
M(el) = [1-(Re*cos(el)/(Re+h_iono))^2]^(-1/2)
STEC(t) = k_top*VTEC*1e16*M(el(t))            [electrons/m^2]
df_iono(t) = (40.3/(c*fc))*d(STEC)/dt         [Hz]
```

Example parameters: `VTEC=30 TECU`, `k_top=0.7`, `h_iono=350 km`.
They are **simulation assumptions**; 0.7 is not a validated physical
factor for this satellite. The phase/carrier sign convention is stated in
`src/data_generator/phase2/errors.py`. Do not present these values as observed ionosphere.

## 4. Output contract and challenge privacy

The receiver algorithm sees **input/** only. Truth stores hidden true receiver,
seed, true orbit, clock parameters, RIC offsets, VTEC parameters. The public
metadata contains sampling and the error-level label, but no hidden answers.
Generated return dictionaries intentionally omit hidden error parameter draws.

The validator compares ideal Doppler to the truth orbit for all levels. At L3/L4
it **reports** the difference between public ephemeris and true Doppler rather
than incorrectly rejecting such challenge data as physically invalid.
