# Phase 2 data contract (unchanged from team L0 interface)

All timestamps refer to **receive time** relative to first IQ sample.

## Input: algorithm can read

- `input/iq.bin`: little-endian interleaved float32 I/Q without header, one
  complex64 sample per 8 bytes.
- `input/ephemeris.csv`: header
  `t_s,x_m,y_m,z_m,vx_mps,vy_mps,vz_mps` with times [s], position [m],
  velocity [m/s] in ECEF WGS-84, uniformly spaced.
- `input/meta.json`: `interface_version`, `case_id`, `error_level`, `fc_hz`,
  `fs_hz`, `num_samples`, `rx_height_m`, `prior{lat_deg,lon_deg,radius_m}`,
  `t0_utc`, `iq_format`, `ephemeris_frame`, `time_origin`, signal convention.

### Signal strength: C/N0

Generator configs (`configs/*.json`) set `cn0_dbhz_tca` (agreed L0 value
49.0309 dB-Hz), as the agreement specifies. `meta.json` reports `cn0_dbhz_tca`
and, for convenience, the derived band SNR

    snr_db_over_fs_tca = C/N0 [dB-Hz] - 10*log10(fs)    (49.0309 -> 10 dB at 8 kHz)

C/N0 is the bandwidth-independent quantity to compare cases. Challenge L1 cases
sweep `cn0_dbhz_tca` in {49.03, 43, 37, 33} dB-Hz; it is declared in `meta.json`.

## Truth: evaluator only

- `truth/ground_truth.json`: true receiver, seed, actual orbit and error parameters.
- `truth/truth_doppler.csv`: columns `t_s,f_D_hz,f_inst_hz`.
- `f_D_hz` = pure geometry; `f_inst_hz` includes all modeled frequency offsets.

## Output: algorithm writes

- `output/doppler_estimates.csv`:
  `t_s,f_hat_hz,fdot_hzps,snr_db,used`.
- `output/result.json`: success, `lat_deg`, `lon_deg`, `h_m`, `ecef_m`,
  clock offset/trend, residual RMS, measurement counts, runtime and mirror info.
- `output/metrics.json`: evaluator-only horizontal ENU error, 3D error,
  Doppler RMSE/bias and number of valid measurements.

## Compatibility

`interface_version='1.0'` was agreed by teams 4A and 4B on 2026-12-08
(`logs/meetings/meeting-2026-12-08.md`). External cases must use this schema
before Algorithm can read them; any schema change needs a new agreed version.

`error_level='L0'..'L4'` records cumulative challenge difficulty. The Algorithm
is NOT allowed to read truth to learn which error values were generated.

`success=true` means the optimizer converged. It does not indicate that the
position error is below any threshold.
