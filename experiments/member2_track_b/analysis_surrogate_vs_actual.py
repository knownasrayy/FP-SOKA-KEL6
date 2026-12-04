#!/usr/bin/env python3
"""Analisis Track B: surrogate (estimasi) vs evaluator (aktual) pada 6 public instance.

Menjawab tiga pertanyaan untuk desain solver & ujian lisan:
  1. Seberapa besar galat est_length vs length aktual per family, dan apakah bias bergantung ukuran task?
  2. Seberapa baik model kalibrasi berbasis calibration.json (dipakai track_b_v1.py) mengoreksi galat itu?
     Model memakai HANYA est_length + tabel publik kit, jadi aman terhadap overfitting ke public instance.
  3. Seberapa jauh fitness surrogate meleset dari fitness resmi untuk jadwal yang sama?

Data aktual (.oracle.json) hanya dipakai di skrip analisis ini untuk MENGUKUR, tidak pernah oleh solver.

Pemakaian (dari root repo):
    python3 experiments/member2_track_b/analysis_surrogate_vs_actual.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
KIT = ROOT / "soka-kit"
sys.path.insert(0, str(KIT))

from soka.instance import Instance  # noqa: E402
from soka.oracle import Oracle  # noqa: E402
from soka_sdk import Problem  # noqa: E402

spec = importlib.util.spec_from_file_location("track_b", Path(__file__).with_name("track_b_v1.py"))
TB = importlib.util.module_from_spec(spec)
spec.loader.exec_module(TB)

INSTANCES = ("P-G-N", "P-G-T", "P-R-N", "P-R-T", "P-S-N", "P-S-T")


def main() -> None:
    print("1) Galat estimasi panjang task & koreksi model kalibrasi (0 FE)")
    print(f"{'INST':6} {'FAMILY':9} | {'|log err| raw':>13} {'post':>6} | {'ΣL/Σest':>8} {'model':>6} |"
          f" {'aktual/est per kuartil est (Q1..Q4)':>36}")
    rows = []
    for k in INSTANCES:
        path = KIT / "instances" / f"{k}.json"
        d = json.loads(path.read_text())
        inst = Instance.load(path)
        est = np.array([t["est_length_mi"] for t in d["tasks"]], dtype=float)
        L = inst.length.astype(float)
        mean, _ = TB.build_length_model(est.tolist())
        mean = np.array(mean)
        q = np.quantile(est, [0.25, 0.5, 0.75])
        b = np.digitize(est, q)
        per_q = [float(np.mean(L[b == x] / est[b == x])) for x in range(4)]
        err_raw = float(np.mean(np.abs(np.log(L / est))))
        err_post = float(np.mean(np.abs(np.log(L / mean))))
        print(f"{k:6} {d['family']:9} | {err_raw:13.3f} {err_post:6.3f} | {L.sum() / est.sum():8.3f}"
              f" {mean.sum() / est.sum():6.3f} | " + "  ".join(f"{x:6.2f}" for x in per_q))
        rows.append((k, d, inst, est, mean))

    print("\n2) Fitness surrogate vs resmi pada jadwal EDD-MCT (estimasi) yang sama")
    print(f"{'INST':6} | {'surrogate(est)':>14} {'surrogate(post)':>15} {'resmi':>8} | {'galat est':>9} {'galat post':>10}")
    for k, d, inst, est, mean in rows:
        P = Problem({"instance": d, "budget": 1, "time_limit_s": 1, "seed": 1})
        elig = [P.eligible_vms(i) for i in range(P.n)]
        seqs = TB.greedy_seqs(P, est.tolist(), elig)
        a = [0] * P.n
        p = [0.0] * P.n
        for j, s in enumerate(seqs):
            for pos, i in enumerate(s):
                a[i], p[i] = j, float(pos)
        f_est = P.surrogate(a, p)
        f_post = TB.State(TB.MomentModel(P, mean.tolist(), [0.0] * P.n, 0.0), seqs).F
        f_true = Oracle(inst, use_true=True).evaluate(a, p).fitness
        print(f"{k:6} | {f_est:14.4f} {f_post:15.4f} {f_true:8.4f} | {100 * (f_est / f_true - 1):8.1f}%"
              f" {100 * (f_post / f_true - 1):9.1f}%")


if __name__ == "__main__":
    main()
