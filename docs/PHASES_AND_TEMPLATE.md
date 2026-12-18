# Mapping the professor's template to Phase 1 / Phase 2

The top-level repository layout is **unchanged** from the provided university template.

| Template location | Project meaning |
| --- | --- |
| `docs/` | Phase 1 Agreement (baseline model, input/output interface, evaluator), Phase 2 methodology and user guide |
| `src/data_generator/generate.py` | Common L0-to-L4 data generator; baseline path retained |
| `src/data_generator/phase2/errors.py` | Phase 2 added physical error models |
| `src/algorithm/estimate.py` | L0 reference FFT + de-chirp |
| `src/algorithm/phase2/estimate.py` | Phase 2 STFT + Doppler ridge + fine de-chirp |
| `src/algorithm/position.py` | Shared location solver (baseline LS; Phase 2 MAP/GLS in `phase2/position_map.py`) |
| `src/evaluator/` | Common metrics/validation for L0-L4, not duplicated by phase |
| `data/baseline/` | L0 datasets (reference cases for both algorithms) |
| `data/advanced/` | Phase 2 challenge datasets L1-L4 |
| `data/tests/` | Cross-team test inputs and multi-seed runs |
| `reports/`, `slides/`, `artifacts/` | Evaluation evidence, defense slides and demonstration outputs |
| `index.html` | Public static educational website, Phase 2 instruction |

**Important:** In the course, Phase 1 is the multi-team agreement stage.
Baseline implementation occurs in Phase 2, so `baseline` is not exactly the same as `phase1`.
Do not duplicate the entire repository into `phase1/` and `phase2/` root directories.

## Running from repo root

```bash
pip install -r requirements.txt
python -m pytest -q
python scripts/run_baseline.py
python scripts/run_phase2.py --config configs/baseline_L0.json --algorithm phase2
python scripts/run_phase2.py --config configs/phase2_L2.json --algorithm phase2
```

The `index.html` static demo is educational. It cannot run Python from the browser.
