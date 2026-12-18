# Artifacts

Run results and evidence. Each file states how it was produced.

| File | Content | Produced by |
| --- | --- | --- |
| `phase2_map_mc6_2026-12-18.csv` | 100 cases × 2 methods (baseline, MAP), Agreement §6 metrics + NEES | `scripts/run_map_benchmark.py --per-level 20`; analysed in `reports/PHASE2_METRICS_ANALYSIS.md` |
| `phase2_map_mc_2026-12-18.csv` | Earlier run, 10 cases per level | `scripts/run_map_benchmark.py`; analysed in `reports/PHASE2_MAP_RESULTS.md` |
| `leo_orbit_demo.html` | Offline L0 orbit/Doppler animation from a real L0 case | `scripts/run_baseline.py` (`src/visualization/html_demo.py`) |

Do not use this folder as a replacement for source code or work logs.
