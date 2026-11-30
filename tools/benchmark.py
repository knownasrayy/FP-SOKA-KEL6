#!/usr/bin/env python3
"""Benchmark runner standar Kelompok C-6 untuk SOKA Hybrid Task Scheduling 2026.

Menjalankan solver pada 6 public instance (P-G-N, P-G-T, P-R-N, P-R-T, P-S-N, P-S-T)
masing-masing 3 random seed (default: 1, 2, 3 = 18 run), lalu menghitung metrik resmi
menggunakan `soka-kit/soka/scoring.py`:
  - Quality (Q - 60%)
  - Consistency (S - 10%)
  - Efficiency (E - 15% @ checkpoint 10%, 25%, 50% FE)
  - Compliance (K - 15%)
  - Nilai akhir (1-100), Grade (A..E), dan skor per CPMK (CPMK-1, CPMK-2, CPMK-3).

Kompatibel penuh di Windows, WSL, Linux, dan macOS (bekerja baik dengan numpy maupun
pure Python stdlib fallback).

Contoh pemakaian (dari root repo):
    python3 tools/benchmark.py soka-kit/examples/edd_mct.py
    python3 tools/benchmark.py soka-kit/examples/local_search.py --seeds 1 2 3 --json out.json
"""
from __future__ import annotations

import argparse
import json
import math
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from statistics import median
from typing import Sequence

REPO_ROOT = Path(__file__).resolve().parents[1]
SOKA_KIT_DIR = REPO_ROOT / "soka-kit"
INSTANCES_DIR = SOKA_KIT_DIR / "instances"
SDK_PATH = SOKA_KIT_DIR / "soka_sdk.py"

sys.path.insert(0, str(SOKA_KIT_DIR))
from soka.scoring import (  # noqa: E402
    compliance,
    cpmk_scores,
    efficiency,
    final_score,
    letter,
    quality,
    score_instance,
    stability,
    violation_measure,
)

PUBLIC_INSTANCES = ("P-G-N", "P-G-T", "P-R-N", "P-R-T", "P-S-N", "P-S-T")
DEFAULT_SEEDS = (1, 2, 3)
CHECKPOINTS = (0.10, 0.25, 0.50, 1.00)
LATE_TOLERANCE_S = 0.05
DEFAULT_WEIGHTS = {
    "makespan": 0.35,
    "cost": 0.25,
    "imbalance": 0.10,
    "sla": 0.30,
    "response": 0.0,
    "lambda": 3.0,
}


def round_sig(x: float, sig: int = 4) -> float:
    if x == 0 or not math.isfinite(x):
        return x
    return round(x, sig - 1 - int(math.floor(math.log10(abs(x)))))


@dataclass
class EvalOut:
    fitness: float
    feasible: bool
    metrics: dict = field(default_factory=dict)
    reason: str | None = None


class StdlibOracle:
    """Replika presisi `soka-kit/soka/oracle.py` berbasis Python stdlib (tanpa ketergantungan numpy)."""

    def __init__(self, pub: dict, orc: dict):
        self.pub = pub
        self.id = pub["id"]
        self.vms = pub["vms"]
        self.tasks = pub["tasks"]
        self.n = len(self.tasks)
        self.m = len(self.vms)
        self.L = [float(x) for x in orc["length_mi"]]
        self.mips = [
            float(x) for x in orc.get("vm_mips_actual", [v["mips"] for v in self.vms])
        ]
        self.pes = [int(v["pes"]) for v in self.vms]
        self.ram = [int(v["ram_mb"]) for v in self.vms]
        self.rate = [float(v["rate_per_s"]) for v in self.vms]
        self.ram_req = [int(t.get("ram_req_mb", 0)) for t in self.tasks]
        self.dl = (
            [float(t["deadline_s"]) for t in self.tasks]
            if self.tasks and "deadline_s" in self.tasks[0]
            else None
        )
        w = {**DEFAULT_WEIGHTS, **pub.get("weights", {})}
        self.wM = float(w["makespan"])
        self.wC = float(w["cost"])
        self.wI = float(w["imbalance"])
        self.wS = float(w.get("sla", 0.0)) if self.dl is not None else 0.0
        self.wR = float(w.get("response", 0.0))
        self.lam = float(w.get("lambda", 3.0))
        self.Mn = float(pub["bounds"]["makespan_norm"])
        self.Cn = float(pub["bounds"]["cost_norm"])
        cstr = pub.get("constraints") or {}
        self.D = cstr.get("deadline_s")
        self.Cmax = cstr.get("cost_max")

    def evaluate(self, assign, prio=None) -> EvalOut:
        if not isinstance(assign, (list, tuple)) or len(assign) != self.n:
            return EvalOut(math.inf, False, {}, f"panjang assign != {self.n}")
        try:
            a = [int(x) for x in assign]
        except Exception:  # noqa: BLE001
            return EvalOut(math.inf, False, {}, "assign harus bilangan bulat")
        for i, j in enumerate(a):
            if j < 0 or j >= self.m:
                return EvalOut(math.inf, False, {}, "indeks VM di luar rentang")
            if self.ram_req[i] > self.ram[j]:
                return EvalOut(
                    math.inf,
                    False,
                    {},
                    f"task {i} melanggar constraint RAM pada VM {j}",
                )
        p = None
        if prio is not None:
            if not isinstance(prio, (list, tuple)) or len(prio) != self.n:
                return EvalOut(math.inf, False, {}, "prio harus sepanjang n")
            try:
                p = [float(x) for x in prio]
            except Exception:  # noqa: BLE001
                return EvalOut(math.inf, False, {}, "prio harus bilangan real")
            if not all(math.isfinite(x) for x in p):
                return EvalOut(math.inf, False, {}, "prio harus bilangan real hingga")

        order = sorted(
            range(self.n),
            key=lambda i: (a[i], i if p is None else p[i], i),
        )
        free: dict[int, list[float]] = {}
        finish = [0.0] * self.n
        busy = [0.0] * self.m
        cost = 0.0
        for i in order:
            j = a[i]
            et = self.L[i] / self.mips[j]
            f = free.setdefault(j, [0.0] * self.pes[j])
            k = f.index(min(f))
            f[k] += et
            finish[i] = f[k]
            busy[j] += et
            cost += et * self.rate[j]

        M = max(finish) if finish else 0.0
        B = [busy[j] / self.pes[j] for j in range(self.m)]
        meanB = sum(B) / self.m
        DI = (max(B) - min(B)) / meanB if meanB > 0 else 0.0
        F = self.wM * M / self.Mn + self.wC * cost / self.Cn + self.wI * DI
        rt = sum(finish) / self.n if self.n else 0.0
        F += self.wR * rt / self.Mn
        metrics: dict = {
            "makespan": M,
            "cost": cost,
            "di": DI,
            "avg_rt": rt,
        }
        if self.dl is not None and self.wS > 0:
            tard_sum = 0.0
            late_cnt = 0
            for i in range(self.n):
                lateness = finish[i] - self.dl[i]
                if lateness > 0.0:
                    tard_sum += lateness
                if lateness > LATE_TOLERANCE_S:
                    late_cnt += 1
            tard_mean = tard_sum / self.n
            late_mean = late_cnt / self.n
            sla = tard_mean / self.Mn + late_mean
            metrics.update(
                {
                    "sla": sla,
                    "sla_violations": late_cnt,
                    "avg_tardiness": tard_mean,
                }
            )
            F += self.wS * sla
        pen = 0.0
        if self.D:
            pen += max(0.0, M - self.D) / self.D
        if self.Cmax:
            pen += max(0.0, cost - self.Cmax) / self.Cmax
        F += self.lam * pen
        metrics["penalty"] = pen
        return EvalOut(F, True, metrics, None)


def _reader(stream, q: queue.Queue) -> None:
    try:
        for line in iter(stream.readline, b""):
            q.put(line)
    finally:
        q.put(None)


def _stderr_reader(stream, buf: list) -> None:
    for chunk in iter(lambda: stream.read(4096), b""):
        buf.append(chunk)


def run_single(solver_path: Path, inst_id: str, seed: int) -> dict:
    pub_path = INSTANCES_DIR / f"{inst_id}.json"
    orc_path = INSTANCES_DIR / f"{inst_id}.oracle.json"
    pub = json.loads(pub_path.read_text(encoding="utf-8"))
    orc = json.loads(orc_path.read_text(encoding="utf-8"))
    oracle = StdlibOracle(pub, orc)

    lim = pub.get("limits", {})
    budget = int(lim.get("budget_fe", 20 * oracle.n))
    wall_limit = float(lim.get("wall_time_limit_s", 60.0))
    cpu_limit = float(lim.get("cpu_time_limit_s", wall_limit / 2.0))
    max_batch = int(lim.get("max_batch", 256))

    with tempfile.TemporaryDirectory() as td:
        wd = Path(td)
        for f in solver_path.parent.glob("*.py"):
            shutil.copy(f, wd / f.name)
        shutil.copy(SDK_PATH, wd / "soka_sdk.py")

        env = os.environ.copy()
        env["PYTHONHASHSEED"] = "0"
        env["PYTHONPATH"] = str(wd)

        t0 = time.monotonic()
        proc = subprocess.Popen(
            [sys.executable, "-u", solver_path.name],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=wd,
            env=env,
            bufsize=0,
        )
        lines: queue.Queue = queue.Queue()
        err_buf: list[bytes] = []
        threading.Thread(target=_reader, args=(proc.stdout, lines), daemon=True).start()
        threading.Thread(target=_stderr_reader, args=(proc.stderr, err_buf), daemon=True).start()

        def send(obj: dict) -> bool:
            try:
                proc.stdin.write((json.dumps(obj, separators=(",", ":")) + "\n").encode("utf-8"))
                proc.stdin.flush()
                return True
            except (BrokenPipeError, OSError):
                return False

        pub_init = dict(pub)
        pub_init.pop("meta", None)
        send(
            {
                "type": "init",
                "instance": pub_init,
                "budget": budget,
                "time_limit_s": wall_limit,
                "cpu_limit_s": cpu_limit,
                "seed": int(seed),
            }
        )

        fe_used = 0
        best_f = math.inf
        best_sol: dict | None = None
        checkpoints: dict[str, float] = {}
        final_sol: dict | None = None
        final_source = "none"
        status = "OK"
        message = ""
        exhausted_at = None

        try:
            while True:
                now = time.monotonic()
                deadline = t0 + wall_limit
                if exhausted_at is not None:
                    deadline = min(deadline, exhausted_at + 2.0)
                if now >= deadline:
                    status = "TLE" if exhausted_at is None else "OK"
                    message = "batas waktu habis" if exhausted_at is None else "budget habis"
                    break
                try:
                    raw = lines.get(timeout=min(0.5, max(0.01, deadline - now)))
                except queue.Empty:
                    if proc.poll() is not None and lines.empty():
                        if proc.returncode:
                            status, message = "RE", f"exit code {proc.returncode}"
                        break
                    continue
                if raw is None:
                    rc = proc.wait(timeout=5)
                    if rc:
                        status, message = "RE", f"exit code {rc}"
                    break
                try:
                    msg = json.loads(raw)
                except json.JSONDecodeError:
                    status, message = "PROTOCOL", "stdout bukan JSON"
                    break
                kind = msg.get("type") if isinstance(msg, dict) else None
                if kind == "eval":
                    sols = msg.get("solutions") or []
                    if not isinstance(sols, list) or not sols:
                        send({"type": "error", "id": msg.get("id"), "code": "BAD_REQUEST"})
                        continue
                    if len(sols) > max_batch:
                        send({"type": "error", "id": msg.get("id"), "code": "BATCH_TOO_LARGE"})
                        continue
                    if fe_used >= budget:
                        send({"type": "error", "id": msg.get("id"), "code": "BUDGET_EXHAUSTED"})
                        exhausted_at = exhausted_at or time.monotonic()
                        continue
                    take = sols[: budget - fe_used]
                    results = []
                    for s in take:
                        fe_used += 1
                        a_cand = s.get("assign") if isinstance(s, dict) else None
                        p_cand = s.get("prio") if isinstance(s, dict) else None
                        r = oracle.evaluate(a_cand, p_cand)
                        if r.feasible and r.fitness < best_f:
                            best_f = r.fitness
                            best_sol = {"assign": a_cand, "prio": p_cand}
                        for c in CHECKPOINTS:
                            ck = f"{int(c * 100)}%"
                            if ck not in checkpoints and fe_used >= math.ceil(c * budget):
                                checkpoints[ck] = best_f
                        item = {
                            "fitness": round_sig(r.fitness) if r.feasible else None,
                            "feasible": r.feasible,
                        }
                        if not r.feasible:
                            item["reason"] = r.reason
                        results.append(item)
                    send(
                        {
                            "type": "result",
                            "id": msg.get("id"),
                            "results": results,
                            "remaining": budget - fe_used,
                        }
                    )
                    if fe_used >= budget and exhausted_at is None:
                        exhausted_at = time.monotonic()
                elif kind == "final":
                    final_sol = msg.get("solution")
                    final_source = "final"
                    break
                else:
                    send({"type": "error", "code": "UNKNOWN_MESSAGE"})
        finally:
            try:
                proc.stdin.close()
            except OSError:
                pass
            if proc.poll() is None:
                proc.kill()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                pass

        wall_s = round(time.monotonic() - t0, 3)

    res = None
    if final_sol is not None and isinstance(final_sol, dict):
        res = oracle.evaluate(final_sol.get("assign"), final_sol.get("prio"))
        if not res.feasible:
            final_sol, final_source, res = None, "none", None
    if res is None and best_sol is not None:
        final_sol, final_source = best_sol, "best_evaluated"
        res = oracle.evaluate(final_sol.get("assign"), final_sol.get("prio"))

    for c in CHECKPOINTS:
        ck = f"{int(c * 100)}%"
        checkpoints.setdefault(ck, min(best_f, res.fitness) if res else best_f)

    if res is None or not res.feasible:
        status = "INVALID" if status == "OK" else status
        fitness, feasible, metrics = math.inf, False, {}
    else:
        fitness, feasible, metrics = res.fitness, True, res.metrics

    lam = float(pub.get("weights", {}).get("lambda", 3.0))
    v_meas = violation_measure(metrics, lam) if feasible else None

    return {
        "instance": inst_id,
        "seed": seed,
        "status": status,
        "fe_used": fe_used,
        "budget": budget,
        "wall_s": wall_s,
        "cpu_limit_s": cpu_limit,
        "fitness": fitness,
        "feasible": feasible,
        "final_source": final_source,
        "metrics": metrics,
        "checkpoints": checkpoints,
        "violation": v_meas,
        "stderr": b"".join(err_buf).decode("utf-8", "replace").strip(),
        "message": message,
    }


def _run_single_task(task: tuple[str, str, int]) -> dict:
    solver_str, inst_id, seed = task
    return run_single(Path(solver_str), inst_id, seed)


def benchmark_solver(
    solver_path: Path,
    instances: Sequence[str] = PUBLIC_INSTANCES,
    seeds: Sequence[int] = DEFAULT_SEEDS,
    jobs: int = 1,
) -> dict:
    per_inst_results = []
    all_runs = []

    print(f"=== Benchmark Solver: {solver_path} (jobs={jobs}) ===", flush=True)
    print(
        f"{'INST':<6} {'TIER':<6} {'N':>4} {'M':>2} {'BUDGET':>6} | "
        f"{'MED FIT':>8} {'CV%':>5} {'FE_AVG':>6} {'WALL':>5} | "
        f"{'Q':>5} {'S':>5} {'E':>5} {'K':>5} {'TOTAL':>5}",
        flush=True,
    )
    print("-" * 88, flush=True)

    tasks = [(str(solver_path), inst_id, s) for inst_id in instances for s in seeds]
    if jobs > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=jobs) as ex:
            flat_runs = list(ex.map(_run_single_task, tasks))
    else:
        flat_runs = [_run_single_task(t) for t in tasks]

    runs_by_inst: dict[str, list[dict]] = {}
    for r in flat_runs:
        runs_by_inst.setdefault(r["instance"], []).append(r)

    for inst_id in instances:
        pub_path = INSTANCES_DIR / f"{inst_id}.json"
        pub = json.loads(pub_path.read_text(encoding="utf-8"))
        anchors = pub["anchors"]
        refs = pub.get("compliance_refs")
        lim = pub.get("limits", {})
        n = len(pub["tasks"])
        m = len(pub["vms"])
        tier = lim.get("budget_tier", "?")
        budget = lim.get("budget_fe", 0)

        runs = runs_by_inst[inst_id]
        all_runs.extend(runs)

        fits = [r["fitness"] for r in runs]
        cps = [r["checkpoints"] for r in runs]
        measures = [r["violation"] for r in runs]

        sc = score_instance(fits, cps, anchors, measures, refs)
        med_f = median(fits)
        mu = sum(fits) / len(fits)
        sd = math.sqrt(sum((f - mu) ** 2 for f in fits) / len(fits)) if mu > 0 else 0.0
        cv_pct = (100.0 * sd / mu) if mu > 0 else 0.0
        fe_avg = sum(r["fe_used"] for r in runs) / len(runs)
        wall_avg = sum(r["wall_s"] for r in runs) / len(runs)

        per_inst_results.append(
            {
                "instance": inst_id,
                "family": pub.get("family", "?"),
                "tier": tier,
                "n": n,
                "m": m,
                "budget": budget,
                "median_fitness": round(med_f, 6),
                "cv_pct": round(cv_pct, 4),
                "fe_avg": round(fe_avg, 1),
                "wall_avg_s": round(wall_avg, 3),
                "Q": round(sc["Q"], 2),
                "S": round(sc["S"], 2),
                "E": round(sc["E"], 2),
                "K": round(sc.get("K", 0.0), 2),
                "total": round(sc["total"], 2),
                "runs": runs,
            }
        )
        print(
            f"{inst_id:<6} {tier:<6} {n:>4} {m:>2} {budget:>6} | "
            f"{med_f:>8.4f} {cv_pct:>5.2f} {fe_avg:>6.0f} {wall_avg:>4.2f}s | "
            f"{sc['Q']:>5.1f} {sc['S']:>5.1f} {sc['E']:>5.1f} {sc.get('K', 0.0):>5.1f} {sc['total']:>5.1f}",
            flush=True,
        )

    agg = final_score(per_inst_results)
    grade = letter(agg["nilai"])
    print("-" * 88, flush=True)
    print(
        f"AGGREGATE -> Q={agg['Q']:.1f}  S={agg['S']:.1f}  E={agg['E']:.1f}  K={agg.get('K', 0.0):.1f}  "
        f"=> NILAI = {agg['nilai']} (Grade {grade})",
        flush=True,
    )
    if "cpmk" in agg:
        c = agg["cpmk"]
        print(
            f"CPMK      -> CPMK-1={c['CPMK-1']:.1f}  CPMK-2={c['CPMK-2']:.1f}  CPMK-3={c['CPMK-3']:.1f}",
            flush=True,
        )
    print(
        f"SSOT Log  -> `{agg['Q']:.1f} / {agg['S']:.1f} / {agg['E']:.1f} / {agg.get('K', 0.0):.1f} -> {agg['nilai']} ({grade})`\n",
        flush=True,
    )
    return {
        "solver": str(solver_path.relative_to(REPO_ROOT) if solver_path.is_relative_to(REPO_ROOT) else solver_path),
        "seeds": list(seeds),
        "aggregate": {
            "Q": round(agg["Q"], 2),
            "S": round(agg["S"], 2),
            "E": round(agg["E"], 2),
            "K": round(agg.get("K", 0.0), 2),
            "nilai": agg["nilai"],
            "grade": grade,
            "cpmk": {k: round(v, 2) for k, v in agg.get("cpmk", {}).items()},
        },
        "per_instance": per_inst_results,
    }


def main(argv=None) -> None:
    default_jobs = min(6, max(1, (os.cpu_count() or 4) - 1))
    ap = argparse.ArgumentParser(description="Benchmark 6 public instances x 3 seeds SOKA C-6")
    ap.add_argument("solvers", nargs="+", help="Path ke satu atau beberapa file solver .py")
    ap.add_argument("--instances", nargs="+", default=list(PUBLIC_INSTANCES))
    ap.add_argument("--seeds", nargs="+", type=int, default=list(DEFAULT_SEEDS))
    ap.add_argument("--jobs", "-j", type=int, default=default_jobs, help="Jumlah worker paralel")
    ap.add_argument("--json", default=None, help="Simpan hasil lengkap ke berkas JSON")
    args = ap.parse_args(argv)

    results = []
    for s in args.solvers:
        p = Path(s).resolve()
        if not p.exists():
            sys.exit(f"Solver tidak ditemukan: {p}")
        results.append(benchmark_solver(p, args.instances, args.seeds, jobs=max(1, args.jobs)))

    if args.json:
        out_path = Path(args.json)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(results, indent=2, default=str), encoding="utf-8")
        print(f"Hasil JSON disimpan ke: {out_path}", flush=True)


if __name__ == "__main__":
    main()
