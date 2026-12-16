# Team meeting guide - 2026-12-08

## 5-minute presentation flow

1. Problem: one moving LEO satellite produces a Doppler curve; infer a stationary receiver position.
2. L0 model: synthetic 550 km circular orbit, 53 deg inclination, 137.5 MHz, 8 kHz complex IQ, AWGN, known ground height and coarse prior.
3. Physics: ECI circular orbit -> ECEF states -> light-time -> Doppler -> phase integral -> noisy IQ.
4. DSP: IQ -> windowed FFT -> refined peak and optional de-chirp -> Doppler track -> nonlinear least squares -> receiver location.
5. Interface: input/meta.json + ephemeris.csv + iq.bin. Strictly separate truth and evaluator.
6. Evaluator: horizontal error (m), 3D error (m), Doppler RMSE (Hz), validity and cross-team workflow.
7. Decisions: Record instructor's Python conditions, prior policy, IQ or fhat, frame/time conventions, agreed tests.
8. Demo: open standalone HTML, animate satellite position and link to ground station; sync Doppler chart.

## Instructor questions to anticipate

- What exactly is the baseline? What changes in L1-L4?
- Does one Doppler sample determine a unique position? No: a full pass + known height/prior are required in our L0; mirror ambiguity remains otherwise.
- Where does DSP happen? Raw I/Q -> frequency estimation via FFT; ephemeris cannot be used to create the measured track.
- Are the timestamp labels transmit or receive time? Receive time, first sample t=0, light-time iteration for transmit state.
- Why ECEF velocity not inertial velocity? Earth rotation; derivative of ECEF position subtracts omega cross r.
- How is the noise defined? C/N0; sample complex noise variance N0*fs, not arbitrary dB SNR without bandwidth.
- Can algorithm read truth? No; executable only reads input.
- How can three teams cross-test? Same versioned data contract, execution and evaluator.
- Why Python? The team has raised this with the instructor; cite the instructor's actual reply and explain how the neutral data protocol enables cross-testing.

## Meeting action log (fill during review)

| Item | Decision | Owner | Evidence / deadline |
|---|---|---|---|
| Python conditions (from teacher discussion) | Record exact reply | | |
| Parameters / geometry | Pending | | |
| Shared interface fields | Pending | | |
| Ground truth isolation | Pending | | |
| Prior policy | Pending | | |
| Evaluator and test cases | Pending | | |
| Sign-off by teams & teacher | Pending | | |
