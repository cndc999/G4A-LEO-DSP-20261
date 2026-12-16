# Usage guide

From repository root:

```bash
pip install -r requirements.txt
python -m pytest -q
python scripts/run_phase2.py --config configs/baseline_L0.json --algorithm baseline
python scripts/run_phase2.py --config configs/baseline_L0.json --algorithm phase2
python scripts/run_phase2.py --config configs/phase2_L1.json
python scripts/run_phase2.py --config configs/phase2_L2.json
python scripts/run_phase2.py --config configs/phase2_L3.json
python scripts/run_phase2.py --config configs/phase2_L4.json
python scripts/batch_evaluate.py --config configs/phase2_L1.json --seeds 101 102 103
```

To challenge another team, generate cases then provide ONLY their `input/`.
Use an identical interface and include a short metadata README describing
case_id, sampling frequency and level. Keep `truth/` private for evaluation.

To test another team's public case without truth:

```bash
python scripts/run_phase2.py --config configs/phase2_L1.json \
  --case-dir data/tests/other_team_case --mode algorithm --algorithm phase2
```

`--mode algorithm` never loads `truth/`. `--mode evaluate` requires evaluator
access to `truth/` as a separate workflow.

For website hosting, publish `index.html` at repository root. It uses local
JS and embedded public synthetic examples, without a backend or Python server.
