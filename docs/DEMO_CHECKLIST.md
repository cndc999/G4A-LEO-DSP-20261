# Demo and Phase-1 checklist (read aloud with the team)

## Before the meeting

1. All group members run `python -m pytest -q`.
2. On a machine with complete data: `python scripts/run_baseline.py --mode validate`, then `--mode algorithm`, then `--mode evaluate`.
3. Open `artifacts/leo_orbit_demo.html` in Chrome/Firefox (no internet). Drag the globe to put Hanoi on its front, press Play, use the seek slider and explain Doppler positive -> negative with relative range-rate.
4. Keep `artifacts/doppler_curve.png` available if the browser/JS demo fails.
5. Explain that the displayed satellite orbital altitude is visually scaled and that the animation uses generated ECEF ephemeris; it is not a real-world Starlink orbit.

## Slide / speaking order

1. Define LEO Doppler positioning, emphasize Phase-1 domain + agreement.
2. Present explicit L0 assumptions (one pass, known height, 50-km prior, noise model).
3. Derive `f_D=-(fc/c)*drho/dt`; demonstrate ECI->ECEF and Earth-rotation velocity term.
4. Walk through I/Q -> FFT -> peak refine -> dechirp -> curve -> least-squares -> location.
5. Show exact `input/`, `truth/`, `output/` interface and why solver must not read truth.
6. Show evaluator, one-case L0 results and important limitations.
7. Show HTML live, then open table of open Agreement decisions and request instructor confirmation of the open items (evaluator thresholds, cross-test).

## Do not claim

- The L0 baseline and interface 1.0 are agreed by 4A and 4B only; do not claim the instructor approved the full Agreement.
- Do not claim all L1-L4 code has been ported to Python.
- Do not claim 2-meter real-world satellite positioning accuracy or multi-seed robustness.
- Do not hide the 50-km prior or known ground height.
- Do not imply the live HTML rendering is physical to scale (altitude is enlarged).
