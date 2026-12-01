"""Track A (tA-v1) — Constructive Multi-Heuristic Warm-Start + Fast Incremental Refinement.

Anggota 1 (Rayhan Agnan Kusuma · 5027241102 · Kelompok C-6)
Kategori: Heuristic / Hybrid Warm-Start (pure Python stdlib, single self-contained file).

Komponen utama:
1. `FastSurrogate`: evaluator surrogate inkremental O(n/m) per perpindahan/swap task (jauh
   lebih cepat dari `problem.surrogate()` penuh O(n log n)) yang mendukung panjang efektif
   custom (`eff_length`) dan optional `sla_mult` untuk memprioritaskan kepatuhan SLA.
2. `build_initial_pool(problem, rng=None)`: fungsi warm-start reusable untuk Track A/B/C/D
   yang membangkitkan portofolio deterministik beragam (~28 kandidat):
   - Baseline klasik: EDD-MCT, Max-Min+EDD, Min-Min+EDD, LST-MCT, RAM-First+EDD.
   - Objective-Aware Composite Constructive Greedy dengan beberapa urutan task, profil bobot
     (balanced, cost-saver, sla-strict, sla-cost, makespan-balance), cost-cap barrier, dan
     beberapa prior koreksi estimasi durasi (`raw`, `mild_shrink`, `strong_shrink`, `u07`).
3. `solve(problem, evaluate, rng)`:
   - Fase 1 (~25-32 FE): evaluasi batch portofolio konstruktif (0 duplikat via cache `seen`)
     untuk langsung mendongkrak Efficiency E @ 10% FE dan mendeteksi prior estimasi terbaik.
   - Fase 2 (Fast Deterministic Incremental Polish): coordinate descent inkremental pada
     prior pemenang, raw, dan varian SLA-boosted (menjaga Compliance K tinggi) sebelum 10% FE.
   - Fase 3 (EDD-Preserving Bottleneck-Guided & Direct-Oracle Batch Coordinate Descent):
     menggabungkan saringan cepat `FastSurrogate`, probing langsung ke evaluator aktual
     (menembus blind-spot estimasi vs aktual), dan **Combo Acceptance** (menggabungkan
     beberapa move yang sama-sama membaik dalam 1 batch) dengan guard CPU & wall-time ketat.
"""
from __future__ import annotations

import bisect
import math
import sys
import time
from typing import Sequence

from soka_sdk import BudgetExhausted, run

LATE_TOLERANCE_S = 0.05


# ---------------------------------------------------------------------------
# Fast Incremental Surrogate (exact formula match with soka_sdk.Problem)
# ---------------------------------------------------------------------------
class FastSurrogate:
    """Evaluator surrogate inkremental O(n/m) per relocate/swap dengan `prio` tetap."""

    def __init__(
        self,
        problem,
        eff_length: Sequence[float],
        prio: Sequence[float],
        assign: Sequence[int],
        sla_mult: float = 1.0,
    ):
        self.problem = problem
        self.n = problem.n
        self.m = problem.m
        self.L = [float(x) for x in eff_length]
        self.prio = [float(x) for x in prio]
        self.mips = [float(x) for x in problem.mips]
        self.pes = [int(x) for x in problem.pes]
        self.rate = [float(x) for x in problem.rate]
        self.dl = [float(x) for x in problem.deadline] if problem.deadline is not None else None

        w = problem.weights
        self.wM = float(w["makespan"])
        self.wC = float(w["cost"])
        self.wI = float(w["imbalance"])
        self.wS = (float(w.get("sla", 0.0)) * sla_mult) if self.dl is not None else 0.0
        self.wR = float(w.get("response", 0.0))
        self.lam = float(w.get("lambda", 3.0))
        self.Mn = float(problem.bounds["makespan_norm"])
        self.Cn = float(problem.bounds["cost_norm"])
        self.D = problem.constraints.get("deadline_s")
        self.Cmax = problem.constraints.get("cost_max")

        self.assign = [int(j) for j in assign]
        self.vm_items: list[list[tuple[float, int]]] = [[] for _ in range(self.m)]
        for i, j in enumerate(self.assign):
            self.vm_items[j].append((self.prio[i], i))
        for j in range(self.m):
            self.vm_items[j].sort()

        self.vm_busy = [0.0] * self.m
        self.vm_load = [0.0] * self.m
        self.vm_mk = [0.0] * self.m
        self.vm_cost = [0.0] * self.m
        self.vm_fin_sum = [0.0] * self.m
        self.vm_tard = [0.0] * self.m
        self.vm_late = [0] * self.m

        for j in range(self.m):
            (
                self.vm_busy[j],
                self.vm_load[j],
                self.vm_mk[j],
                self.vm_cost[j],
                self.vm_fin_sum[j],
                self.vm_tard[j],
                self.vm_late[j],
            ) = self._calc_vm(j, self.vm_items[j])

        self.tot_load = sum(self.vm_load)
        self.tot_cost = sum(self.vm_cost)
        self.tot_fin = sum(self.vm_fin_sum)
        self.tot_tard = sum(self.vm_tard)
        self.tot_late = sum(self.vm_late)
        self.fitness = self._compose(
            max(self.vm_mk),
            max(self.vm_load),
            min(self.vm_load),
            self.tot_load,
            self.tot_cost,
            self.tot_fin,
            self.tot_tard,
            self.tot_late,
        )

    def _calc_vm(
        self,
        j: int,
        items: list[tuple[float, int]],
        skip_id: int = -1,
        add_item: tuple[float, int] | None = None,
    ) -> tuple[float, float, float, float, float, float, int]:
        mips = self.mips[j]
        pe = self.pes[j]
        rate = self.rate[j]
        L = self.L
        dl = self.dl
        has_dl = dl is not None and self.wS > 0.0

        busy = 0.0
        fin_sum = 0.0
        tard = 0.0
        late = 0

        add_done = add_item is None
        add_key = add_item[0] if add_item is not None else 0.0
        add_id = add_item[1] if add_item is not None else -1

        if pe == 1:
            t = 0.0
            for p_k, idx in items:
                if idx == skip_id:
                    continue
                if not add_done and (add_key < p_k or (add_key == p_k and add_id < idx)):
                    et = L[add_id] / mips
                    t += et
                    busy += et
                    fin_sum += t
                    if has_dl:
                        lat = t - dl[add_id]
                        if lat > 0.0:
                            tard += lat
                        if lat > LATE_TOLERANCE_S:
                            late += 1
                    add_done = True
                et = L[idx] / mips
                t += et
                busy += et
                fin_sum += t
                if has_dl:
                    lat = t - dl[idx]
                    if lat > 0.0:
                        tard += lat
                    if lat > LATE_TOLERANCE_S:
                        late += 1
            if not add_done:
                et = L[add_id] / mips
                t += et
                busy += et
                fin_sum += t
                if has_dl:
                    lat = t - dl[add_id]
                    if lat > 0.0:
                        tard += lat
                    if lat > LATE_TOLERANCE_S:
                        late += 1
            return busy, busy, t, busy * rate, fin_sum, tard, late

        if pe == 2:
            f0 = 0.0
            f1 = 0.0
            for p_k, idx in items:
                if idx == skip_id:
                    continue
                if not add_done and (add_key < p_k or (add_key == p_k and add_id < idx)):
                    et = L[add_id] / mips
                    busy += et
                    if f0 <= f1:
                        f0 += et
                        fin = f0
                    else:
                        f1 += et
                        fin = f1
                    fin_sum += fin
                    if has_dl:
                        lat = fin - dl[add_id]
                        if lat > 0.0:
                            tard += lat
                        if lat > LATE_TOLERANCE_S:
                            late += 1
                    add_done = True
                et = L[idx] / mips
                busy += et
                if f0 <= f1:
                    f0 += et
                    fin = f0
                else:
                    f1 += et
                    fin = f1
                fin_sum += fin
                if has_dl:
                    lat = fin - dl[idx]
                    if lat > 0.0:
                        tard += lat
                    if lat > LATE_TOLERANCE_S:
                        late += 1
            if not add_done:
                et = L[add_id] / mips
                busy += et
                if f0 <= f1:
                    f0 += et
                    fin = f0
                else:
                    f1 += et
                    fin = f1
                fin_sum += fin
                if has_dl:
                    lat = fin - dl[add_id]
                    if lat > 0.0:
                        tard += lat
                    if lat > LATE_TOLERANCE_S:
                        late += 1
            mk = f0 if f0 >= f1 else f1
            return busy, busy * 0.5, mk, busy * rate, fin_sum, tard, late

        free = [0.0] * pe
        for p_k, idx in items:
            if idx == skip_id:
                continue
            if not add_done and (add_key < p_k or (add_key == p_k and add_id < idx)):
                et = L[add_id] / mips
                busy += et
                k = free.index(min(free))
                free[k] += et
                fin = free[k]
                fin_sum += fin
                if has_dl:
                    lat = fin - dl[add_id]
                    if lat > 0.0:
                        tard += lat
                    if lat > LATE_TOLERANCE_S:
                        late += 1
                add_done = True
            et = L[idx] / mips
            busy += et
            k = free.index(min(free))
            free[k] += et
            fin = free[k]
            fin_sum += fin
            if has_dl:
                lat = fin - dl[idx]
                if lat > 0.0:
                    tard += lat
                if lat > LATE_TOLERANCE_S:
                    late += 1
        if not add_done:
            et = L[add_id] / mips
            busy += et
            k = free.index(min(free))
            free[k] += et
            fin = free[k]
            fin_sum += fin
            if has_dl:
                lat = fin - dl[add_id]
                if lat > 0.0:
                    tard += lat
                if lat > LATE_TOLERANCE_S:
                    late += 1
        return busy, busy / pe, max(free), busy * rate, fin_sum, tard, late

    def _compose(
        self,
        M: float,
        max_load: float,
        min_load: float,
        tot_load: float,
        tot_cost: float,
        tot_fin: float,
        tot_tard: float,
        tot_late: int,
    ) -> float:
        meanB = tot_load / self.m
        di = (max_load - min_load) / meanB if meanB > 0.0 else 0.0
        F = self.wM * M / self.Mn + self.wC * tot_cost / self.Cn + self.wI * di
        if self.wR > 0.0:
            F += self.wR * (tot_fin / self.n) / self.Mn
        if self.wS > 0.0:
            F += self.wS * ((tot_tard / self.n) / self.Mn + tot_late / self.n)
        pen = 0.0
        if self.D and M > self.D:
            pen += (M - self.D) / self.D
        if self.Cmax and tot_cost > self.Cmax:
            pen += (tot_cost - self.Cmax) / self.Cmax
        return F + self.lam * pen

    def _extrema_after_two(
        self, u: int, v: int, mk_u: float, mk_v: float, ld_u: float, ld_v: float
    ) -> tuple[float, float, float]:
        max_mk = mk_u if mk_u >= mk_v else mk_v
        max_ld = ld_u if ld_u >= ld_v else ld_v
        min_ld = ld_u if ld_u <= ld_v else ld_v
        vm_mk = self.vm_mk
        vm_load = self.vm_load
        for j in range(self.m):
            if j == u or j == v:
                continue
            mj = vm_mk[j]
            if mj > max_mk:
                max_mk = mj
            lj = vm_load[j]
            if lj > max_ld:
                max_ld = lj
            if lj < min_ld:
                min_ld = lj
        return max_mk, max_ld, min_ld

    def eval_relocate(self, i: int, v: int) -> float:
        u = self.assign[i]
        if u == v:
            return self.fitness
        _, ld_u, mk_u, c_u, fn_u, td_u, lt_u = self._calc_vm(u, self.vm_items[u], skip_id=i)
        _, ld_v, mk_v, c_v, fn_v, td_v, lt_v = self._calc_vm(
            v, self.vm_items[v], add_item=(self.prio[i], i)
        )
        max_mk, max_ld, min_ld = self._extrema_after_two(u, v, mk_u, mk_v, ld_u, ld_v)
        tot_load = self.tot_load - self.vm_load[u] - self.vm_load[v] + ld_u + ld_v
        tot_cost = self.tot_cost - self.vm_cost[u] - self.vm_cost[v] + c_u + c_v
        tot_fin = self.tot_fin - self.vm_fin_sum[u] - self.vm_fin_sum[v] + fn_u + fn_v
        tot_tard = self.tot_tard - self.vm_tard[u] - self.vm_tard[v] + td_u + td_v
        tot_late = self.tot_late - self.vm_late[u] - self.vm_late[v] + lt_u + lt_v
        return self._compose(max_mk, max_ld, min_ld, tot_load, tot_cost, tot_fin, tot_tard, tot_late)

    def apply_relocate(self, i: int, v: int) -> float:
        u = self.assign[i]
        if u == v:
            return self.fitness
        item = (self.prio[i], i)
        pos_u = bisect.bisect_left(self.vm_items[u], item)
        self.vm_items[u].pop(pos_u)
        bisect.insort(self.vm_items[v], item)
        self.assign[i] = v

        b_u, ld_u, mk_u, c_u, fn_u, td_u, lt_u = self._calc_vm(u, self.vm_items[u])
        b_v, ld_v, mk_v, c_v, fn_v, td_v, lt_v = self._calc_vm(v, self.vm_items[v])

        self.tot_load += (ld_u - self.vm_load[u]) + (ld_v - self.vm_load[v])
        self.tot_cost += (c_u - self.vm_cost[u]) + (c_v - self.vm_cost[v])
        self.tot_fin += (fn_u - self.vm_fin_sum[u]) + (fn_v - self.vm_fin_sum[v])
        self.tot_tard += (td_u - self.vm_tard[u]) + (td_v - self.vm_tard[v])
        self.tot_late += (lt_u - self.vm_late[u]) + (lt_v - self.vm_late[v])

        self.vm_busy[u], self.vm_load[u], self.vm_mk[u], self.vm_cost[u] = b_u, ld_u, mk_u, c_u
        self.vm_fin_sum[u], self.vm_tard[u], self.vm_late[u] = fn_u, td_u, lt_u
        self.vm_busy[v], self.vm_load[v], self.vm_mk[v], self.vm_cost[v] = b_v, ld_v, mk_v, c_v
        self.vm_fin_sum[v], self.vm_tard[v], self.vm_late[v] = fn_v, td_v, lt_v

        self.fitness = self._compose(
            max(self.vm_mk),
            max(self.vm_load),
            min(self.vm_load),
            self.tot_load,
            self.tot_cost,
            self.tot_fin,
            self.tot_tard,
            self.tot_late,
        )
        return self.fitness

    def eval_swap(self, i1: int, i2: int) -> float:
        u = self.assign[i1]
        v = self.assign[i2]
        if u == v:
            return self.fitness
        _, ld_u, mk_u, c_u, fn_u, td_u, lt_u = self._calc_vm(
            u, self.vm_items[u], skip_id=i1, add_item=(self.prio[i2], i2)
        )
        _, ld_v, mk_v, c_v, fn_v, td_v, lt_v = self._calc_vm(
            v, self.vm_items[v], skip_id=i2, add_item=(self.prio[i1], i1)
        )
        max_mk, max_ld, min_ld = self._extrema_after_two(u, v, mk_u, mk_v, ld_u, ld_v)
        tot_load = self.tot_load - self.vm_load[u] - self.vm_load[v] + ld_u + ld_v
        tot_cost = self.tot_cost - self.vm_cost[u] - self.vm_cost[v] + c_u + c_v
        tot_fin = self.tot_fin - self.vm_fin_sum[u] - self.vm_fin_sum[v] + fn_u + fn_v
        tot_tard = self.tot_tard - self.vm_tard[u] - self.vm_tard[v] + td_u + td_v
        tot_late = self.tot_late - self.vm_late[u] - self.vm_late[v] + lt_u + lt_v
        return self._compose(max_mk, max_ld, min_ld, tot_load, tot_cost, tot_fin, tot_tard, tot_late)

    def late_tasks(self) -> list[int]:
        if self.dl is None:
            return []
        late_ids: list[int] = []
        dl = self.dl
        L = self.L
        for j in range(self.m):
            if self.vm_late[j] == 0:
                continue
            mips = self.mips[j]
            pe = self.pes[j]
            if pe == 1:
                t = 0.0
                for _, idx in self.vm_items[j]:
                    t += L[idx] / mips
                    if t - dl[idx] > LATE_TOLERANCE_S:
                        late_ids.append(idx)
            else:
                free = [0.0] * pe
                for _, idx in self.vm_items[j]:
                    k = free.index(min(free))
                    free[k] += L[idx] / mips
                    if free[k] - dl[idx] > LATE_TOLERANCE_S:
                        late_ids.append(idx)
        return late_ids


# ---------------------------------------------------------------------------
# Estimation-Correction Length Priors (general, no instance-id hardcoding)
# ---------------------------------------------------------------------------
def build_length_priors(problem) -> dict[str, list[float]]:
    """Bangun beberapa prior panjang efektif untuk meredam bias overestimasi walltime."""
    est = [float(x) for x in problem.est_length]
    n = problem.n
    order = sorted(range(n), key=lambda i: est[i])
    rank_pct = [0.0] * n
    denom = max(1, n - 1)
    for r, idx in enumerate(order):
        rank_pct[idx] = r / denom

    return {
        "raw": est,
        "mild_shrink": [est[i] * (0.55 + 0.45 * rank_pct[i]) for i in range(n)],
        "strong_shrink": [est[i] * (0.35 + 0.65 * rank_pct[i]) for i in range(n)],
        "u07": [est[i] * 0.70 for i in range(n)],
    }


# ---------------------------------------------------------------------------
# Constructive Heuristics & Reusable Warm-Start Pool (Track A Core Export)
# ---------------------------------------------------------------------------
def _list_mct(problem, order: Sequence[int], L: Sequence[float], elig: list[list[int]]) -> list[int]:
    free = [[0.0] * problem.pes[j] for j in range(problem.m)]
    mips = problem.mips
    assign = [0] * problem.n
    for i in order:
        li = L[i]
        best_j = elig[i][0]
        best_t = math.inf
        best_k = 0
        for j in elig[i]:
            fj = free[j]
            if len(fj) == 1:
                k, base = 0, fj[0]
            elif len(fj) == 2:
                k, base = (0, fj[0]) if fj[0] <= fj[1] else (1, fj[1])
            else:
                k = fj.index(min(fj))
                base = fj[k]
            t = base + li / mips[j]
            if t < best_t:
                best_t = t
                best_j = j
                best_k = k
        free[best_j][best_k] = best_t
        assign[i] = best_j
    return assign


def _composite_greedy(
    problem,
    order: Sequence[int],
    L: Sequence[float],
    elig: list[list[int]],
    alpha_mk: float,
    alpha_fin: float,
    alpha_cost: float,
    alpha_bal: float,
    alpha_sla: float,
) -> list[int]:
    """Konstruktif multi-objektif inkremental yang sadar makespan, cost, DI, SLA, & cost_max."""
    n, m = problem.n, problem.m
    mips = problem.mips
    pes = problem.pes
    rate = problem.rate
    dl = problem.deadline
    Mn = float(problem.bounds["makespan_norm"])
    Cn = float(problem.bounds["cost_norm"])
    D = problem.constraints.get("deadline_s")
    Cmax = problem.constraints.get("cost_max")
    lam = float(problem.weights.get("lambda", 3.0))

    free = [[0.0] * pes[j] for j in range(m)]
    busy = [0.0] * m
    cur_mk = 0.0
    cur_cost = 0.0
    assign = [0] * n
    inv_n = 1.0 / max(1, n)

    for i in order:
        li = L[i]
        di_val = dl[i] if dl is not None else None
        best_j = elig[i][0]
        best_k = 0
        best_t = 0.0
        best_et = 0.0
        best_sc = math.inf

        for j in elig[i]:
            fj = free[j]
            if len(fj) == 1:
                k, base = 0, fj[0]
            elif len(fj) == 2:
                k, base = (0, fj[0]) if fj[0] <= fj[1] else (1, fj[1])
            else:
                k = fj.index(min(fj))
                base = fj[k]

            et = li / mips[j]
            fin = base + et
            dcost = et * rate[j]

            mk_inc = (fin - cur_mk) / Mn if fin > cur_mk else 0.0
            sc = (
                alpha_mk * mk_inc
                + alpha_fin * (fin / Mn)
                + alpha_cost * (dcost / Cn)
                + alpha_bal * ((busy[j] + et) / (pes[j] * Mn))
            )
            if di_val is not None and alpha_sla > 0.0:
                lat = fin - di_val
                if lat > 0.0:
                    sc += alpha_sla * ((lat / Mn) * inv_n * 8.0)
                if lat > LATE_TOLERANCE_S:
                    sc += alpha_sla * (inv_n * 4.5)
            if D and fin > D:
                sc += lam * (fin - D) / D
            if Cmax and (cur_cost + dcost) > Cmax:
                sc += lam * ((cur_cost + dcost - Cmax) / Cmax) * 2.0

            if sc < best_sc:
                best_sc = sc
                best_j = j
                best_k = k
                best_t = fin
                best_et = et

        free[best_j][best_k] = best_t
        busy[best_j] += best_et
        cur_cost += best_et * rate[best_j]
        if best_t > cur_mk:
            cur_mk = best_t
        assign[i] = best_j
    return assign


def build_initial_pool(problem, rng=None) -> list[tuple[str, list[int], list[float], str]]:
    """Bangun portofolio kandidat konstruktif deterministik (0 FE) untuk warm-start Track A/B/C/D.

    Returns list of `(name, assign, prio, prior_key)`.
    """
    n = problem.n
    elig = [problem.eligible_vms(i) for i in range(n)]
    dl = list(problem.deadline) if problem.deadline is not None else [float(i) for i in range(n)]
    est = [float(x) for x in problem.est_length]
    max_elig_mips = [max(problem.mips[j] for j in elig[i]) for i in range(n)]
    mean_mips = sum(problem.mips) / max(1, problem.m)

    ord_edd = sorted(range(n), key=lambda i: (dl[i], -est[i]))
    ord_lpt = sorted(range(n), key=lambda i: (-est[i], dl[i]))
    ord_spt = sorted(range(n), key=lambda i: (est[i], dl[i]))
    ord_lst = sorted(range(n), key=lambda i: (dl[i] - est[i] / max_elig_mips[i], dl[i]))
    ord_ram_edd = sorted(range(n), key=lambda i: (len(elig[i]), dl[i], -est[i]))
    ord_ram_lpt = sorted(range(n), key=lambda i: (len(elig[i]), -est[i], dl[i]))
    ord_urg = sorted(range(n), key=lambda i: (dl[i] / (est[i] / mean_mips + 1.0), dl[i]))

    priors = build_length_priors(problem)
    w = problem.weights
    wM = float(w["makespan"])
    wC = float(w["cost"])
    wI = float(w["imbalance"])
    wS = float(w.get("sla", 0.30))

    profiles = [
        ("bal", wM * 1.4, wM * 0.25, wC * 2.2, wI * 1.5, wS * 1.5),
        ("cost", wM * 1.0, wM * 0.15, wC * 4.0, wI * 1.2, wS * 1.4),
        ("sla_cost", wM * 1.2, wM * 0.22, wC * 3.0, wI * 1.4, wS * 3.2),
        ("sla", wM * 1.2, wM * 0.30, wC * 1.5, wI * 1.2, wS * 4.5),
        ("mk_bal", wM * 2.0, wM * 0.40, wC * 1.2, wI * 2.5, wS * 1.5),
    ]

    pool: list[tuple[str, list[int], list[float], str]] = []
    L_raw = priors["raw"]

    # 1. Baseline klasik
    pool.append(("edd_mct", _list_mct(problem, ord_edd, L_raw, elig), dl, "raw"))
    pool.append(("maxmin_edd", _list_mct(problem, ord_lpt, L_raw, elig), dl, "raw"))
    pool.append(("minmin_edd", _list_mct(problem, ord_spt, L_raw, elig), dl, "raw"))
    pool.append(("lst_mct", _list_mct(problem, ord_lst, L_raw, elig), dl, "raw"))
    pool.append(("ram_edd_mct", _list_mct(problem, ord_ram_edd, L_raw, elig), dl, "raw"))

    # 2. Composite greedy pada raw length
    for prof_name, am, af, ac, ab, asla in profiles:
        for ord_name, order in (
            ("edd", ord_edd),
            ("lpt", ord_lpt),
            ("lst", ord_lst),
            ("ram_edd", ord_ram_edd),
        ):
            a = _composite_greedy(problem, order, L_raw, elig, am, af, ac, ab, asla)
            pool.append((f"cg_{prof_name}_{ord_name}_raw", a, dl, "raw"))

    for ord_name, order in (("ram_lpt", ord_ram_lpt), ("urg", ord_urg)):
        a = _composite_greedy(
            problem, order, L_raw, elig, wM * 1.4, wM * 0.25, wC * 2.5, wI * 1.5, wS * 2.0
        )
        pool.append((f"cg_bal_{ord_name}_raw", a, dl, "raw"))

    # 3. Prior koreksi estimasi durasi (mild_shrink, strong_shrink, u07)
    for pkey in ("mild_shrink", "strong_shrink", "u07"):
        Lp = priors[pkey]
        for prof_name, am, af, ac, ab, asla in (profiles[0], profiles[1], profiles[2], profiles[3]):
            a_edd = _composite_greedy(problem, ord_edd, Lp, elig, am, af, ac, ab, asla)
            pool.append((f"cg_{prof_name}_edd_{pkey}", a_edd, dl, pkey))
            a_lpt = _composite_greedy(problem, ord_lpt, Lp, elig, am, af, ac, ab, asla)
            pool.append((f"cg_{prof_name}_lpt_{pkey}", a_lpt, dl, pkey))

    # 4. Saring gratis menggunakan surrogate raw, lalu pilih kandidat teratas + beragam
    scored = []
    for name, a, p, pkey in pool:
        fs = FastSurrogate(problem, L_raw, p, a).fitness
        scored.append((fs, name, a, p, pkey))
    scored.sort(key=lambda x: x[0])

    selected: list[tuple[str, list[int], list[float], str]] = []
    used_assign: set[tuple[int, ...]] = set()

    def _add(item):
        _, name, a, p, pkey = item
        key = tuple(a)
        if key not in used_assign:
            used_assign.add(key)
            selected.append((name, a, p, pkey))

    # Pastikan tiap prior terwakili minimal 5 kandidat terbaik
    for pkey in ("raw", "mild_shrink", "strong_shrink", "u07"):
        cnt = 0
        for item in scored:
            if item[4] == pkey:
                _add(item)
                cnt += 1
                if cnt >= 5:
                    break
    for item in scored:
        if len(selected) >= 28:
            break
        _add(item)

    if selected and problem.deadline is not None:
        _, best_a, _, best_pk = selected[0]
        slack_prio = [dl[i] - L_raw[i] / problem.mips[best_a[i]] for i in range(n)]
        selected.append(("best_slack_prio", list(best_a), slack_prio, best_pk))

    return selected


# ---------------------------------------------------------------------------
# Fast Deterministic Incremental Coordinate Descent Polish
# ---------------------------------------------------------------------------
def _deterministic_polish(
    fs: FastSurrogate,
    elig: list[list[int]],
    max_passes: int,
    deadline_cpu: float,
) -> list[list[int]]:
    """Best-improvement coordinate descent deterministik pada FastSurrogate."""
    snapshots: list[list[int]] = []
    n = fs.n
    L = fs.L
    rate = fs.rate
    mips = fs.mips

    for p_idx in range(max_passes):
        if time.process_time() >= deadline_cpu:
            break
        improved = False

        late_set = set(fs.late_tasks())
        vm_rank = sorted(range(fs.m), key=lambda j: fs.vm_mk[j], reverse=True)
        hot_vms = set(vm_rank[: max(2, fs.m // 5)])

        if fs.Cmax and fs.tot_cost > fs.Cmax:
            task_order = sorted(
                range(n),
                key=lambda i: -(L[i] * rate[fs.assign[i]] / mips[fs.assign[i]]),
            )
        else:
            task_order = sorted(
                range(n),
                key=lambda i: (
                    0 if i in late_set else (1 if fs.assign[i] in hot_vms else 2),
                    -(L[i] * rate[fs.assign[i]] / mips[fs.assign[i]]),
                ),
            )

        moves = 0
        for i in task_order:
            if (moves & 31) == 0 and time.process_time() >= deadline_cpu:
                break
            cur_vm = fs.assign[i]
            best_v = cur_vm
            best_f = fs.fitness - 1e-10
            for v in elig[i]:
                if v == cur_vm:
                    continue
                f_new = fs.eval_relocate(i, v)
                if f_new < best_f:
                    best_f = f_new
                    best_v = v
            if best_v != cur_vm:
                fs.apply_relocate(i, best_v)
                improved = True
                moves += 1
                if p_idx == 0 and moves in (12, 30, 60):
                    snapshots.append(list(fs.assign))
        if improved:
            snapshots.append(list(fs.assign))
        else:
            break
    return snapshots


# ---------------------------------------------------------------------------
# Main Solver Entrypoint
# ---------------------------------------------------------------------------
def solve(problem, evaluate, rng):
    t_cpu0 = time.process_time()
    t_wall0 = time.monotonic()
    cpu_safe = 0.78 * problem.cpu_limit_s
    wall_safe = 0.93 * problem.time_limit_s

    def has_time(frac: float = 1.0) -> bool:
        return (
            (time.process_time() - t_cpu0) < cpu_safe * frac
            and (time.monotonic() - t_wall0) < wall_safe * frac
        )

    n, m = problem.n, problem.m
    elig = [problem.eligible_vms(i) for i in range(n)]
    elig_sets = [set(ev) for ev in elig]
    multi_elig = [i for i in range(n) if len(elig[i]) > 1]
    dl = list(problem.deadline) if problem.deadline is not None else [float(i) for i in range(n)]
    priors = build_length_priors(problem)
    L_raw = priors["raw"]

    seen: set[tuple] = set()
    best_f = math.inf
    best_sla_est = math.inf
    best_assign: list[int] | None = None
    best_prio: list[float] | None = None

    def _est_sla(a: Sequence[int], p: Sequence[float]) -> float:
        fs_tmp = FastSurrogate(problem, L_raw, p, a)
        return (fs_tmp.tot_tard / n) / fs_tmp.Mn + fs_tmp.tot_late / n

    def _sol_key(a: Sequence[int], p: Sequence[float]) -> tuple:
        if p is dl:
            return (0, tuple(a))
        return (1, tuple(a), tuple(round(x, 4) for x in p))

    def eval_batch(
        cands: list[tuple[list[int], list[float], str]],
    ) -> list[tuple[float, list[int], list[float], str]]:
        nonlocal best_f, best_sla_est, best_assign, best_prio
        unique = []
        for a, p, tag in cands:
            k = _sol_key(a, p)
            if k not in seen:
                seen.add(k)
                unique.append((a, p, tag))
        if not unique or evaluate.remaining <= 0:
            return []
        unique = unique[: evaluate.remaining]
        res_list = evaluate([(a, p) for a, p, _ in unique])
        out = []
        for (a, p, tag), r in zip(unique, res_list):
            if r.feasible and r.fitness is not None:
                out.append((r.fitness, a, p, tag))
                if r.fitness < best_f:
                    best_f = r.fitness
                    best_assign = list(a)
                    best_prio = list(p)
                    best_sla_est = _est_sla(a, p)
                elif r.fitness == best_f and best_assign is not None:
                    # Tie-breaking pada pembulatan 4 angka penting: pilih SLA estimasi lebih patuh
                    s_est = _est_sla(a, p)
                    if s_est < best_sla_est - 1e-6:
                        best_sla_est = s_est
                        best_assign = list(a)
                        best_prio = list(p)
        return out

    best_prior_key = "raw"
    warm_f = math.inf
    warm_fe = 0

    try:
        # ------------------------------------------------------------------
        # FASE 1: Evaluasi Portofolio Konstruktif (build_initial_pool)
        # ------------------------------------------------------------------
        pool = build_initial_pool(problem, rng)
        phase1_res = eval_batch([(a, p, f"{name}|{pk}") for name, a, p, pk in pool])
        if phase1_res:
            phase1_res.sort(key=lambda x: x[0])
            best_prior_key = phase1_res[0][3].split("|")[-1]

        # ------------------------------------------------------------------
        # FASE 2: Fast Deterministic Incremental Polish (< 10% FE)
        # ------------------------------------------------------------------
        if best_assign is not None and has_time(0.40):
            polish_cands: list[tuple[list[int], list[float], str]] = []
            polish_specs = [
                (best_prior_key, 1.0),
                (best_prior_key, 1.45),  # Varian SLA-boosted untuk mendongkrak Compliance K
                ("raw", 1.0),
                ("raw", 1.45),
            ]
            if best_prior_key != "mild_shrink":
                polish_specs.append(("mild_shrink", 1.0))

            for pk, sm in polish_specs:
                if not has_time(0.40):
                    break
                fs = FastSurrogate(problem, priors[pk], dl, best_assign, sla_mult=sm)
                snaps = _deterministic_polish(
                    fs, elig, max_passes=4, deadline_cpu=t_cpu0 + cpu_safe * 0.40
                )
                for sn in snaps:
                    polish_cands.append((sn, dl, f"polish|{pk}"))

            if polish_cands:
                p2_res = eval_batch(polish_cands)
                if p2_res:
                    p2_res.sort(key=lambda x: x[0])
                    if p2_res[0][0] <= best_f:
                        best_prior_key = p2_res[0][3].split("|")[-1]

        warm_f = best_f
        warm_fe = evaluate.used

        # ------------------------------------------------------------------
        # FASE 3: EDD-Preserving Hybrid Surrogate + Direct-Oracle Coordinate Descent
        # ------------------------------------------------------------------
        if best_assign is not None and multi_elig and evaluate.remaining > 0:
            cost_per_mi = [problem.rate[j] / problem.mips[j] for j in range(m)]
            vm_by_cost = sorted(range(m), key=lambda j: cost_per_mi[j])
            cheap_vms = set(vm_by_cost[: max(2, m // 2)])
            expensive_vms = set(vm_by_cost[max(1, m // 2):])
            vm_by_speed = sorted(range(m), key=lambda j: problem.mips[j], reverse=True)
            fast_vms = vm_by_speed[: max(2, m // 3)]

            # Kelompokkan VM per tipe/kecepatan untuk direct-oracle tier probing
            est = priors["raw"]
            heavy_tasks = sorted(multi_elig, key=lambda i: est[i], reverse=True)
            tight_dl_tasks = sorted(multi_elig, key=lambda i: dl[i])

            is_tight = (problem.budget / max(1, n)) <= 8.0
            pool_size = 64 if is_tight else 48
            batch_k = 6 if is_tight else 14

            # Rotasi (prior, sla_mult) agar terhindar dari blind-spot estimasi & tetap ramah SLA
            surr_modes = [
                (best_prior_key, 1.15),
                (best_prior_key, 1.50),
                ("raw", 1.15),
                ("mild_shrink", 1.25),
                ("strong_shrink", 1.15),
                ("u07", 1.35),
            ]
            uniq_modes = []
            for md in surr_modes:
                if md not in uniq_modes:
                    uniq_modes.append(md)
            mode_idx = 0
            cur_pk, cur_sm = uniq_modes[0]
            fs_cur = FastSurrogate(problem, priors[cur_pk], dl, best_assign, sla_mult=cur_sm)

            stall = 0
            iter_no = 0
            sweep_ptr = 0

            while evaluate.remaining > 0 and has_time(1.0):
                iter_no += 1

                if stall >= 8:
                    mode_idx = (mode_idx + 1) % len(uniq_modes)
                    cur_pk, cur_sm = uniq_modes[mode_idx]
                    fs_cur = FastSurrogate(problem, priors[cur_pk], dl, best_assign, sla_mult=cur_sm)
                    stall = 0

                mk_order = sorted(range(m), key=lambda j: fs_cur.vm_mk[j], reverse=True)
                hot_vms = mk_order[: max(2, m // 4)]
                cold_vms = mk_order[-max(2, m // 3):]
                late_list = fs_cur.late_tasks()
                hot_tasks = [i for j in hot_vms for _, i in fs_cur.vm_items[j] if len(elig[i]) > 1]
                exp_tasks = [i for j in expensive_vms for _, i in fs_cur.vm_items[j] if len(elig[i]) > 1]

                picked_moves: list[tuple[int, tuple]] = []
                used_mv: set[tuple] = set()

                # Mode B adaptif: hemat di tight budget, agresif di normal budget
                if is_tight:
                    direct_oracle_mode = (iter_no % 6 == 0) or (stall >= 5)
                else:
                    direct_oracle_mode = (iter_no % 4 == 0) or (stall >= 4)

                if direct_oracle_mode:
                    # 1. Sweep sistematis pada task berat / deadline ketat / hot / expensive
                    target_n = min(batch_k, evaluate.remaining)
                    tries = 0
                    while len(picked_moves) < target_n and tries < target_n * 6:
                        tries += 1
                        r = rng.random()
                        if r < 0.30:
                            # Sweep task berat secara bergiliran -> coba pindah ke VM lebih dingin/murah/cepat
                            i = heavy_tasks[sweep_ptr % len(heavy_tasks)]
                            sweep_ptr += 1
                            cur_v = best_assign[i]
                            v = rng.choice(elig[i])
                            if v != cur_v and (0, (i, v)) not in used_mv:
                                used_mv.add((0, (i, v)))
                                picked_moves.append((0, (i, v)))
                        elif r < 0.55 and tight_dl_tasks:
                            # Fokus task ber-deadline ketat (meningkatkan SLA & Compliance K)
                            idx_lim = max(1, len(tight_dl_tasks) // 2)
                            i = tight_dl_tasks[rng.randrange(idx_lim)]
                            cur_v = best_assign[i]
                            cand_v = [v for v in fast_vms if v != cur_v and v in elig_sets[i]]
                            if not cand_v:
                                cand_v = [v for v in cold_vms if v != cur_v and v in elig_sets[i]]
                            v = rng.choice(cand_v) if cand_v else rng.choice(elig[i])
                            if v != cur_v and (0, (i, v)) not in used_mv:
                                used_mv.add((0, (i, v)))
                                picked_moves.append((0, (i, v)))
                        elif r < 0.78 and exp_tasks:
                            # Pindahkan task dari VM mahal ke VM lebih murah
                            i = rng.choice(exp_tasks)
                            cur_v = best_assign[i]
                            cand_v = [v for v in elig[i] if v in cheap_vms and v != cur_v]
                            v = rng.choice(cand_v) if cand_v else rng.choice(elig[i])
                            if v != cur_v and (0, (i, v)) not in used_mv:
                                used_mv.add((0, (i, v)))
                                picked_moves.append((0, (i, v)))
                        else:
                            # Swap lintas VM (menyeimbangkan load & biaya aktual)
                            i1 = rng.choice(multi_elig)
                            i2 = rng.choice(multi_elig)
                            u1, u2 = best_assign[i1], best_assign[i2]
                            if u1 != u2 and (u2 in elig_sets[i1]) and (u1 in elig_sets[i2]):
                                mk = (1, (i1, i2) if i1 < i2 else (i2, i1))
                                if mk not in used_mv:
                                    used_mv.add(mk)
                                    picked_moves.append(mk)
                else:
                    # Mode A: Surrogate-Screened High-Impact Pool via FastSurrogate (O(n/m))
                    scored_moves: list[tuple[float, int, tuple]] = []
                    for _ in range(pool_size):
                        r = rng.random()
                        if r < 0.30 and hot_tasks:
                            i = rng.choice(hot_tasks)
                            cur_v = fs_cur.assign[i]
                            if rng.random() < 0.65:
                                c_elig = [v for v in cold_vms if v != cur_v and v in elig_sets[i]]
                                v = rng.choice(c_elig) if c_elig else rng.choice(elig[i])
                            else:
                                v = rng.choice(elig[i])
                            if v != cur_v:
                                scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))
                        elif r < 0.52 and late_list:
                            i = rng.choice(late_list)
                            if len(elig[i]) > 1:
                                cur_v = fs_cur.assign[i]
                                c_elig = [v for v in fast_vms if v != cur_v and v in elig_sets[i]]
                                if not c_elig:
                                    c_elig = [v for v in cold_vms if v != cur_v and v in elig_sets[i]]
                                v = rng.choice(c_elig) if c_elig else rng.choice(elig[i])
                                if v != cur_v:
                                    scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))
                        elif r < 0.74 and exp_tasks:
                            i = rng.choice(exp_tasks)
                            cur_v = fs_cur.assign[i]
                            c_elig = [v for v in elig[i] if v in cheap_vms and v != cur_v]
                            v = rng.choice(c_elig) if c_elig else rng.choice(elig[i])
                            if v != cur_v:
                                scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))
                        elif r < 0.90:
                            i1 = rng.choice(hot_tasks if (hot_tasks and rng.random() < 0.5) else multi_elig)
                            i2 = rng.choice(multi_elig)
                            u1, u2 = fs_cur.assign[i1], fs_cur.assign[i2]
                            if u1 != u2 and (u2 in elig_sets[i1]) and (u1 in elig_sets[i2]):
                                scored_moves.append((fs_cur.eval_swap(i1, i2), 1, (i1, i2)))
                        else:
                            i = rng.choice(multi_elig)
                            cur_v = fs_cur.assign[i]
                            v = rng.choice(elig[i])
                            if v != cur_v:
                                scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))

                    scored_moves.sort(key=lambda x: x[0])
                    for _, mtype, data in scored_moves:
                        mk = (mtype, data)
                        if mk not in used_mv:
                            used_mv.add(mk)
                            picked_moves.append(mk)
                            if len(picked_moves) >= batch_k:
                                break

                if not picked_moves:
                    stall += 1
                    continue

                # Materialisasi & evaluasi batch terhadap base incumbent saat ini
                base_assign = list(best_assign)
                prev_best = best_f
                cand_batch: list[tuple[list[int], list[float], str]] = []
                mv_of_cand: list[tuple[int, tuple]] = []

                for mtype, data in picked_moves:
                    a_new = list(base_assign)
                    if mtype == 0:
                        i, v = data
                        a_new[i] = v
                    else:
                        i1, i2 = data
                        a_new[i1], a_new[i2] = a_new[i2], a_new[i1]
                    cand_batch.append((a_new, dl, "b"))
                    mv_of_cand.append((mtype, data))

                # Lakukan evaluasi batch dan kumpulkan semua move yang membaik terhadap prev_best
                unique_cands = []
                unique_mvs = []
                for (a, p, tag), mv in zip(cand_batch, mv_of_cand):
                    k = _sol_key(a, p)
                    if k not in seen:
                        seen.add(k)
                        unique_cands.append((a, p, tag))
                        unique_mvs.append(mv)

                if not unique_cands or evaluate.remaining <= 0:
                    stall += 1
                    continue

                take_n = min(len(unique_cands), evaluate.remaining)
                unique_cands = unique_cands[:take_n]
                unique_mvs = unique_mvs[:take_n]

                res_list = evaluate([(a, p) for a, p, _ in unique_cands])
                improving: list[tuple[float, tuple[int, tuple]]] = []
                for (a, p, _), mv, r in zip(unique_cands, unique_mvs, res_list):
                    if r.feasible and r.fitness is not None:
                        if r.fitness < prev_best:
                            improving.append((r.fitness, mv))
                        if r.fitness < best_f:
                            best_f = r.fitness
                            best_assign = list(a)
                            best_prio = list(p)
                            best_sla_est = _est_sla(a, p)
                        elif r.fitness == best_f and best_assign is not None:
                            s_est = _est_sla(a, p)
                            if s_est < best_sla_est - 1e-6:
                                best_sla_est = s_est
                                best_assign = list(a)
                                best_prio = list(p)

                # COMBO ACCEPTANCE: gabungkan beberapa move non-konflik yang sama-sama membaik!
                if len(improving) >= 2 and evaluate.remaining > 0 and has_time(1.0):
                    improving.sort(key=lambda x: x[0])
                    combo_batch: list[tuple[list[int], list[float], str]] = []
                    for cap in (2, 4, min(8, len(improving))):
                        if cap > len(improving):
                            continue
                        a_combo = list(base_assign)
                        touched: set[int] = set()
                        applied = 0
                        for _, (mtype, data) in improving[:cap]:
                            if mtype == 0:
                                i, v = data
                                if i not in touched:
                                    a_combo[i] = v
                                    touched.add(i)
                                    applied += 1
                            else:
                                i1, i2 = data
                                if i1 not in touched and i2 not in touched:
                                    a_combo[i1], a_combo[i2] = a_combo[i2], a_combo[i1]
                                    touched.add(i1)
                                    touched.add(i2)
                                    applied += 1
                        if applied >= 2:
                            combo_batch.append((a_combo, dl, "combo"))
                    if combo_batch:
                        eval_batch(combo_batch)

                if best_f < prev_best:
                    stall = 0
                    fs_cur = FastSurrogate(problem, priors[cur_pk], dl, best_assign, sla_mult=cur_sm)
                else:
                    stall += 1

    except BudgetExhausted:
        pass

    elapsed_cpu = time.process_time() - t_cpu0
    print(
        f"[track_a_v1] warm=({warm_fe} FE, fit={warm_f:.5g}, prior={best_prior_key}) "
        f"final=({evaluate.used}/{problem.budget} FE, fit={best_f:.5g}, cpu={elapsed_cpu:.2f}s/{problem.cpu_limit_s:.0f}s)",
        file=sys.stderr,
    )
    if best_assign is None:
        return [elig[i][0] for i in range(n)], dl
    return best_assign, best_prio if best_prio is not None else dl


if __name__ == "__main__":
    run(solve)
