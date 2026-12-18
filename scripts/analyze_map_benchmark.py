#!/usr/bin/env python3
"""Paired baseline-vs-MAP statistics on the agreement §6 metrics.

Reads the CSV written by run_map_benchmark.py and prints, per level and metric:
mean/median/P95 for both methods, win rate of MAP, paired Wilcoxon signed-rank
p-value and a bootstrap 95% CI of the median of paired differences (MAP - baseline).

    python scripts/analyze_map_benchmark.py artifacts/phase2_map_mc6_2026-12-18.csv
"""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

METRICS = ["horiz_m", "err_3d_m", "dop_rmse", "resid_rms", "runtime_s"]


def boot_ci(d: np.ndarray, n: int = 5000, seed: int = 0) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    meds = np.median(rng.choice(d, (n, len(d))), axis=1)
    return float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))


def main(path: str) -> None:
    df = pd.read_csv(path)
    df["success"] = df["success"].astype(str).str.lower() == "true"
    df["coverage"] = df["n_used"] / df["n_total"]
    print("## success / coverage")
    print(df.groupby(["lvl", "method"]).agg(n=("case", "size"), success=("success", "mean"),
                                            coverage=("coverage", "mean")).round(3).to_string())
    for metric in METRICS:
        print(f"\n## {metric}")
        for lvl, g in df.groupby("lvl"):
            w = g.pivot(index="case", columns="method", values=metric).dropna()
            b, m = w["baseline"].to_numpy(), w["phase2"].to_numpy()
            d = m - b
            p = wilcoxon(m, b).pvalue if np.any(d != 0) else 1.0
            lo, hi = boot_ci(d)
            print(f"{lvl} n={len(d)} | base mean {b.mean():.4g} med {np.median(b):.4g} p95 {np.percentile(b,95):.4g}"
                  f" | MAP mean {m.mean():.4g} med {np.median(m):.4g} p95 {np.percentile(m,95):.4g}"
                  f" | MAP<base {np.mean(m < b):.2f} | Wilcoxon p {p:.3g}"
                  f" | med diff {np.median(d):.4g} CI95 [{lo:.4g}, {hi:.4g}]")


if __name__ == "__main__":
    main(sys.argv[1])
