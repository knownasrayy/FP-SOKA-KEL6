"""MHS-CalHybrid-C6 (v01) — Moore-Hodgson & Online-Calibrated Surrogate Hybrid.

Kelompok C-6 · PIC: Rayhan Agnan Kusuma (5027241102) · Kategori: Hybrid
Early Graded Lock-In candidate (1 berkas .py mandiri, pure Python stdlib).

Arsitektur 3-Tahap:
1. **Tahap 1 — Portofolio Konstruktif + Moore-Hodgson SLA Ordering (`build_initial_pool`):**
   - Membangkitkan kandidat deterministik beragam (0 FE): baseline klasik (`EDD-MCT`,
     `Max-Min+EDD`, `Min-Min+EDD`, `LST-MCT`, `RAM-First`), *Objective-Aware Composite Greedy*
     sadar biaya per MI (`SMALL`/`MEDIUM` vs `LARGE`/`XLARGE`), 6 prior koreksi estimasi,
     serta urutan prioritas **Moore-Hodgson** (mencegah task heavy-tail memblokir task pendek).
   - Evaluasi batch awal (~30 FE) + **Online 4-Bin Surrogate Calibration (0 FE)** dari arsip
     evaluasi resmi untuk memilih kurva koreksi estimasi terbaik tanpa hardcode ID instance.
2. **Tahap 2 — Fast Deterministic Incremental Polish + Priority Sweep (< 8% FE):**
   - Coordinate descent inkremental O(n/m) via `FastSurrogate` + penyegaran Moore-Hodgson
     agar skor sudah sangat tinggi sebelum checkpoint **10% FE** (`Efficiency E`).
3. **Tahap 3 — Adaptive Surrogate-Guided & Direct-Oracle Tier/Priority Coordinate Descent:**
   - Memadukan saringan cepat `FastSurrogate` (tahap awal) dengan **Direct-Oracle Probing**
     (menembus blind-spot estimasi vs durasi aktual!) mencakup:
     (a) *Tier-Shift Relocate* (pindah antar tier VM: `SMALL ↔ MEDIUM ↔ LARGE ↔ XLARGE`),
     (b) *Cross-VM Swap* (tukar penugasan dua task lintas VM/tier),
     (c) *Intra-VM Priority Rescue* (eject task panjang / promote task cepat / swap prio di VM
         yang sama langsung di evaluator aktual — memperbaiki `SLA` & `Compliance K` tanpa
         menambah biaya ataupun makespan pada VM 1-PE!),
     (d) *Calibrated ILS Bursts* dan *Combo Acceptance* (menggabungkan beberapa move yang
         sama-sama membaik dalam 1 batch secara simultan).

Ekspor reusable untuk Track B, C, dan D:
- `FastSurrogate`
- `build_moore_hodgson_prio(problem, assign, eff_length, deadline_margin=1.0)`
- `build_initial_pool(problem, rng=None)`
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

    def sla_metric(self) -> float:
        """Ukuran pelanggaran estimasi (SLA + lambda * penalty) sesuai scoring.violation_measure."""
        sla = ((self.tot_tard / self.n) / self.Mn + self.tot_late / self.n) if self.dl is not None else 0.0
        pen = 0.0
        if self.D:
            M = max(self.vm_mk)
            if M > self.D:
                pen += (M - self.D) / self.D
        if self.Cmax and self.tot_cost > self.Cmax:
            pen += (self.tot_cost - self.Cmax) / self.Cmax
        return sla + self.lam * pen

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

    def eval_relocate_sla(self, i: int, v: int) -> float:
        """Hitung metrik pelanggaran estimasi (SLA + lambda * penalty) setelah relocate O(n/m)."""
        u = self.assign[i]
        if u == v:
            return self.sla_metric()
        _, _, mk_u, c_u, _, td_u, lt_u = self._calc_vm(u, self.vm_items[u], skip_id=i)
        _, _, mk_v, c_v, _, td_v, lt_v = self._calc_vm(v, self.vm_items[v], add_item=(self.prio[i], i))
        sla = 0.0
        if self.dl is not None:
            tot_tard = self.tot_tard - self.vm_tard[u] - self.vm_tard[v] + td_u + td_v
            tot_late = self.tot_late - self.vm_late[u] - self.vm_late[v] + lt_u + lt_v
            sla = (tot_tard / self.n) / self.Mn + tot_late / self.n
        pen = 0.0
        if self.D:
            max_mk = mk_u if mk_u >= mk_v else mk_v
            for j in range(self.m):
                if j != u and j != v and self.vm_mk[j] > max_mk:
                    max_mk = self.vm_mk[j]
            if max_mk > self.D:
                pen += (max_mk - self.D) / self.D
        if self.Cmax:
            tot_cost = self.tot_cost - self.vm_cost[u] - self.vm_cost[v] + c_u + c_v
            if tot_cost > self.Cmax:
                pen += (tot_cost - self.Cmax) / self.Cmax
        return sla + self.lam * pen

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
# Moore-Hodgson & Hybrid Intra-VM Priority Ordering (Free Lunch for SLA & K!)
# ---------------------------------------------------------------------------
def build_moore_hodgson_prio(
    problem,
    assign: Sequence[int],
    eff_length: Sequence[float],
    deadline_margin: float = 1.0,
) -> list[float]:
    """Algoritma Moore-Hodgson per VM untuk meminimalkan jumlah task terlambat (1 || sum U_j)."""
    n, m = problem.n, problem.m
    if problem.deadline is None:
        return [float(i) for i in range(n)]

    dl = problem.deadline
    mips = problem.mips
    pes = problem.pes
    L = eff_length

    by_vm: list[list[int]] = [[] for _ in range(m)]
    for i, j in enumerate(assign):
        by_vm[j].append(i)

    prio = [0.0] * n
    for j in range(m):
        tasks = by_vm[j]
        if not tasks:
            continue
        if len(tasks) == 1:
            prio[tasks[0]] = float(dl[tasks[0]])
            continue

        tasks.sort(key=lambda i: (dl[i], L[i], i))
        pe = pes[j]
        mj = mips[j]

        if pe == 1:
            on_time: list[int] = []
            ejected: list[int] = []
            t = 0.0
            for i in tasks:
                et = L[i] / mj
                on_time.append(i)
                t += et
                if t > dl[i] * deadline_margin + LATE_TOLERANCE_S:
                    worst_pos = max(range(len(on_time)), key=lambda k: L[on_time[k]])
                    rem = on_time.pop(worst_pos)
                    t -= L[rem] / mj
                    ejected.append(rem)
            ejected.sort(key=lambda i: (L[i] / mj, dl[i]))
            seq = on_time + ejected
        else:
            on_time = []
            ejected = []
            free = [0.0] * pe
            for i in tasks:
                et = L[i] / mj
                k = free.index(min(free))
                if free[k] + et <= dl[i] * deadline_margin + LATE_TOLERANCE_S:
                    free[k] += et
                    on_time.append(i)
                else:
                    cand_ot = on_time + [i]
                    worst_pos = max(range(len(cand_ot)), key=lambda idx: L[cand_ot[idx]])
                    rem = cand_ot.pop(worst_pos)
                    f_test = [0.0] * pe
                    ok = True
                    for t_id in cand_ot:
                        ck = f_test.index(min(f_test))
                        f_test[ck] += L[t_id] / mj
                        if f_test[ck] > dl[t_id] * deadline_margin + LATE_TOLERANCE_S:
                            ok = False
                            break
                    if ok:
                        on_time = cand_ot
                        free = f_test
                        ejected.append(rem)
                    else:
                        ejected.append(i)
            ejected.sort(key=lambda i: (-L[i], dl[i]))
            seq = on_time + ejected

        # Deadline-anchored prio!
        # On-time tasks memakai deadline asli `dl[i]` sehingga saat dipindah ke VM lain tetap
        # berada di posisi EDD yang tepat (tidak pernah menyerobot task mendesak di VM tujuan!).
        # Task yang di-eject diberi offset `max_dl_global + ...` agar ditaruh di ekor antrean.
        max_dl_vm = max(dl[idx] for idx in tasks)
        shift_base = max_dl_vm * 2.0 + 1000.0
        for idx in on_time:
            prio[idx] = float(dl[idx])
        for rank_e, idx in enumerate(ejected):
            prio[idx] = shift_base + float(rank_e) * 10.0 + float(dl[idx]) * 1e-4
    return prio


def build_spt_edd_prio(
    problem,
    assign: Sequence[int],
    eff_length: Sequence[float],
    weight_len: float = 0.5,
) -> list[float]:
    n = problem.n
    if problem.deadline is None:
        return [float(i) for i in range(n)]
    dl = problem.deadline
    mips = problem.mips
    return [float(dl[i]) + weight_len * (eff_length[i] / mips[assign[i]]) for i in range(n)]


# ---------------------------------------------------------------------------
# Multi-Bin Length Priors & Fast Online 0-FE Calibration
# ---------------------------------------------------------------------------
def build_length_priors(problem) -> tuple[dict[str, list[float]], list[int]]:
    """Kumpulan prior koreksi estimasi durasi 4-bin berbasis kuantil (tanpa hardcode ID)."""
    est = [float(x) for x in problem.est_length]
    n = problem.n
    order = sorted(range(n), key=lambda i: est[i])
    bins = [0] * n
    rank_pct = [0.0] * n
    denom = max(1, n - 1)
    for r, idx in enumerate(order):
        pct = r / denom
        rank_pct[idx] = pct
        if pct < 0.25:
            bins[idx] = 0
        elif pct < 0.50:
            bins[idx] = 1
        elif pct < 0.75:
            bins[idx] = 2
        else:
            bins[idx] = 3

    bin_curves = {
        "raw": (1.00, 1.00, 1.00, 1.00),
        "mild": (0.55, 0.70, 0.85, 0.98),
        "moderate": (0.40, 0.58, 0.78, 0.95),
        "strong": (0.28, 0.45, 0.68, 0.92),
        "heavy_tail": (0.20, 0.35, 0.60, 0.88),
        "sharp_short": (0.15, 0.30, 0.55, 0.85),
        "u080": (0.80, 0.80, 0.80, 0.80),
        "u065": (0.65, 0.65, 0.65, 0.65),
        "u050": (0.50, 0.50, 0.50, 0.50),
        "u035": (0.35, 0.35, 0.35, 0.35),
        "flat_hi": (0.75, 0.82, 0.90, 1.05),
    }
    priors = {name: [est[i] * mults[bins[i]] for i in range(n)] for name, mults in bin_curves.items()}
    priors["smooth_mild"] = [est[i] * (0.50 + 0.50 * rank_pct[i]) for i in range(n)]
    return priors, bins


def calibrate_prior_from_archive(
    problem,
    priors: dict[str, list[float]],
    archive: list[tuple[float, list[int], list[float]]],
) -> str:
    """Pilih prior koreksi estimasi terbaik (0 FE, cepat < 0.05s) berdasar korelasi peringkat."""
    if len(archive) < 6:
        return "raw"
    best_part = sorted(archive, key=lambda x: x[0])[:10]
    recent_part = archive[-14:]
    sample_map: dict[tuple, tuple[float, list[int], list[float]]] = {}
    for item in best_part + recent_part:
        k = (tuple(item[1]), int(item[2][0] * 10))
        if k not in sample_map:
            sample_map[k] = item
    samples = list(sample_map.values())[:20]
    if len(samples) < 5:
        return "raw"

    y_true = [s[0] for s in samples]
    n_s = len(samples)
    y_order = sorted(range(n_s), key=lambda i: y_true[i])
    y_rank = [0.0] * n_s
    for r, idx in enumerate(y_order):
        y_rank[idx] = float(r)
    mean_yr = sum(y_rank) / n_s
    var_yr = sum((r - mean_yr) ** 2 for r in y_rank)
    if var_yr < 1e-9:
        return "raw"

    best_name = "raw"
    best_score = -1e9
    for name, Lp in priors.items():
        y_pred = [FastSurrogate(problem, Lp, p, a).fitness for _, a, p in samples]
        p_order = sorted(range(n_s), key=lambda i: y_pred[i])
        p_rank = [0.0] * n_s
        for r, idx in enumerate(p_order):
            p_rank[idx] = float(r)
        mean_pr = sum(p_rank) / n_s
        var_pr = sum((r - mean_pr) ** 2 for r in p_rank)
        if var_pr < 1e-9:
            rho = 0.0
        else:
            cov = sum((p_rank[i] - mean_pr) * (y_rank[i] - mean_yr) for i in range(n_s))
            rho = cov / math.sqrt(var_pr * var_yr)
        mae = sum(abs(y_pred[i] - y_true[i]) for i in range(n_s)) / n_s
        sc = rho - 0.35 * mae
        if sc > best_score:
            best_score = sc
            best_name = name
    return best_name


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
                    sc += alpha_sla * (inv_n * 5.0)
            if D and fin > D:
                sc += lam * (fin - D) / D
            if Cmax and (cur_cost + dcost) > Cmax:
                sc += lam * ((cur_cost + dcost - Cmax) / Cmax) * 2.5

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
    """Portofolio konstruktif deterministik (0 FE) untuk warm-start Track A/B/C/D.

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

    priors, _ = build_length_priors(problem)
    w = problem.weights
    wM = float(w["makespan"])
    wC = float(w["cost"])
    wI = float(w["imbalance"])
    wS = float(w.get("sla", 0.30))

    profiles = [
        ("bal", wM * 1.4, wM * 0.25, wC * 2.2, wI * 1.5, wS * 1.6),
        ("cost", wM * 1.0, wM * 0.15, wC * 4.2, wI * 1.3, wS * 1.5),
        ("cost_hi", wM * 0.8, wM * 0.10, wC * 6.5, wI * 1.2, wS * 1.4),
        ("sla_cost", wM * 1.2, wM * 0.22, wC * 3.2, wI * 1.5, wS * 3.8),
        ("sla", wM * 1.2, wM * 0.30, wC * 1.5, wI * 1.2, wS * 5.2),
        ("mk_bal", wM * 2.0, wM * 0.40, wC * 1.4, wI * 2.5, wS * 1.8),
    ]

    raw_pool: list[tuple[str, list[int], list[float], str]] = []
    L_raw = priors["raw"]

    # 0. Jangkar zero-penalty untuk instance dengan cost_max sangat ketat (min cost per MI, RAM-eligible)
    cpmi = [problem.rate[j] / problem.mips[j] for j in range(problem.m)]
    cheapest_assign = [0] * n
    load_tmp = [0.0] * problem.m
    for i in ord_edd:
        min_c = min(cpmi[j] for j in elig[i])
        best_tier = [j for j in elig[i] if cpmi[j] <= min_c * 1.001]
        pick_j = min(best_tier, key=lambda j: load_tmp[j])
        cheapest_assign[i] = pick_j
        load_tmp[pick_j] += L_raw[i] / (problem.mips[pick_j] * problem.pes[pick_j])
    raw_pool.append(("min_cost_ram", cheapest_assign, dl, "raw"))

    for nm, ord_i in (
        ("edd_mct", ord_edd),
        ("maxmin_edd", ord_lpt),
        ("minmin_edd", ord_spt),
        ("lst_mct", ord_lst),
        ("ram_edd_mct", ord_ram_edd),
    ):
        a = _list_mct(problem, ord_i, L_raw, elig)
        raw_pool.append((nm, a, dl, "raw"))
        if problem.deadline is not None:
            raw_pool.append((f"{nm}_mh", a, build_moore_hodgson_prio(problem, a, L_raw, 1.0), "raw"))

    for prof_name, am, af, ac, ab, asla in profiles:
        for ord_name, order in (
            ("edd", ord_edd),
            ("lpt", ord_lpt),
            ("lst", ord_lst),
            ("ram_edd", ord_ram_edd),
        ):
            a = _composite_greedy(problem, order, L_raw, elig, am, af, ac, ab, asla)
            raw_pool.append((f"cg_{prof_name}_{ord_name}_raw", a, dl, "raw"))
            if problem.deadline is not None:
                raw_pool.append(
                    (f"cg_{prof_name}_{ord_name}_mh_raw", a, build_moore_hodgson_prio(problem, a, L_raw, 1.0), "raw")
                )

    for ord_name, order in (("ram_lpt", ord_ram_lpt), ("urg", ord_urg)):
        a = _composite_greedy(
            problem, order, L_raw, elig, wM * 1.4, wM * 0.25, wC * 2.8, wI * 1.5, wS * 2.4
        )
        raw_pool.append((f"cg_bal_{ord_name}_raw", a, dl, "raw"))
        if problem.deadline is not None:
            raw_pool.append(
                (f"cg_bal_{ord_name}_mh_raw", a, build_moore_hodgson_prio(problem, a, L_raw, 1.0), "raw")
            )

    for pkey in ("mild", "moderate", "strong", "heavy_tail", "u050", "u035"):
        Lp = priors[pkey]
        for prof_name, am, af, ac, ab, asla in (profiles[0], profiles[1], profiles[3]):
            for ord_name, order in (("edd", ord_edd), ("lpt", ord_lpt)):
                a = _composite_greedy(problem, order, Lp, elig, am, af, ac, ab, asla)
                raw_pool.append((f"cg_{prof_name}_{ord_name}_{pkey}", a, dl, pkey))
                if problem.deadline is not None:
                    raw_pool.append(
                        (f"cg_{prof_name}_{ord_name}_mh_{pkey}", a, build_moore_hodgson_prio(problem, a, Lp, 1.0), pkey)
                    )

    scored = []
    for name, a, p, pkey in raw_pool:
        f_own = FastSurrogate(problem, priors[pkey], p, a).fitness
        f_raw = FastSurrogate(problem, L_raw, p, a).fitness if pkey != "raw" else f_own
        scored.append((0.6 * f_own + 0.4 * f_raw, name, a, p, pkey))
    scored.sort(key=lambda x: x[0])

    selected: list[tuple[str, list[int], list[float], str]] = []
    used_keys: set[tuple] = set()

    def _add(item):
        _, name, a, p, pkey = item
        k = (tuple(a), 0 if p is dl else tuple(round(x, 1) for x in p))
        if k not in used_keys:
            used_keys.add(k)
            selected.append((name, a, p, pkey))

    for pkey in ("raw", "mild", "moderate", "strong", "heavy_tail", "u050", "u035"):
        cnt = 0
        for item in scored:
            if item[4] == pkey:
                _add(item)
                cnt += 1
                if cnt >= 4:
                    break
    for item in scored:
        if len(selected) >= 32:
            break
        _add(item)

    return selected


# ---------------------------------------------------------------------------
# Fast Deterministic Polish (Relocate + Moore-Hodgson Refresh)
# ---------------------------------------------------------------------------
def _deterministic_polish(
    problem,
    eff_length: Sequence[float],
    assign_init: Sequence[int],
    prio_init: Sequence[float],
    elig: list[list[int]],
    max_passes: int,
    deadline_cpu: float,
    sla_mult: float = 1.0,
) -> list[tuple[list[int], list[float]]]:
    fs = FastSurrogate(problem, eff_length, prio_init, assign_init, sla_mult=sla_mult)
    cur_prio = list(prio_init)
    snapshots: list[tuple[list[int], list[float]]] = []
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
                if p_idx == 0 and moves in (18, 50):
                    snapshots.append((list(fs.assign), list(cur_prio)))

        if problem.deadline is not None and time.process_time() < deadline_cpu:
            mh_p = build_moore_hodgson_prio(problem, fs.assign, eff_length, 1.0)
            fs_mh = FastSurrogate(problem, eff_length, mh_p, fs.assign, sla_mult=sla_mult)
            if fs_mh.fitness < fs.fitness - 1e-10:
                fs = fs_mh
                cur_prio = mh_p
                improved = True

        if improved:
            snapshots.append((list(fs.assign), list(cur_prio)))
        else:
            break
    return snapshots


# ---------------------------------------------------------------------------
# Calibrated Ruin-and-Recreate ILS Burst (1 FE per polished escape!)
# ---------------------------------------------------------------------------
def _ils_ruin_recreate(
    problem,
    eff_length: Sequence[float],
    base_assign: Sequence[int],
    base_prio: Sequence[float],
    elig: list[list[int]],
    rng,
    sla_mult: float,
    ruin_k: int,
) -> tuple[list[int], list[float]]:
    fs = FastSurrogate(problem, eff_length, base_prio, base_assign, sla_mult=sla_mult)
    m = fs.m
    mk_order = sorted(range(m), key=lambda j: fs.vm_mk[j], reverse=True)
    hot_vms = mk_order[: max(2, m // 4)]
    late_list = fs.late_tasks()

    cand_tasks: list[int] = list(late_list)
    for j in hot_vms:
        for _, idx in fs.vm_items[j]:
            if len(elig[idx]) > 1:
                cand_tasks.append(idx)
    if not cand_tasks:
        cand_tasks = [i for i in range(fs.n) if len(elig[i]) > 1]

    picked: list[int] = []
    seen_t: set[int] = set()
    tries = 0
    while len(picked) < ruin_k and tries < ruin_k * 5:
        tries += 1
        i = rng.choice(cand_tasks) if (cand_tasks and rng.random() < 0.75) else rng.randrange(fs.n)
        if i not in seen_t and len(elig[i]) > 1:
            seen_t.add(i)
            picked.append(i)

    for i in picked:
        cur_v = fs.assign[i]
        alts = [v for v in elig[i] if v != cur_v]
        if alts:
            fs.apply_relocate(i, rng.choice(alts))

    focus = list(picked)
    new_hot = sorted(range(m), key=lambda j: fs.vm_mk[j], reverse=True)[: max(2, m // 5)]
    for j in new_hot:
        for _, idx in fs.vm_items[j]:
            if idx not in seen_t and len(elig[idx]) > 1:
                seen_t.add(idx)
                focus.append(idx)
                if len(focus) >= ruin_k * 2 + 4:
                    break
    rng.shuffle(focus)

    for _ in range(2):
        changed = False
        for i in focus:
            cur_v = fs.assign[i]
            best_v = cur_v
            best_f = fs.fitness - 1e-10
            for v in elig[i]:
                if v == cur_v:
                    continue
                f_new = fs.eval_relocate(i, v)
                if f_new < best_f:
                    best_f = f_new
                    best_v = v
            if best_v != cur_v:
                fs.apply_relocate(i, best_v)
                changed = True
        if not changed:
            break

    out_prio = list(base_prio)
    if problem.deadline is not None:
        mh_p = build_moore_hodgson_prio(problem, fs.assign, eff_length, 1.0)
        if FastSurrogate(problem, eff_length, mh_p, fs.assign, sla_mult=sla_mult).fitness < fs.fitness:
            out_prio = mh_p
    return list(fs.assign), out_prio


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
    priors, _ = build_length_priors(problem)
    L_raw = priors["raw"]

    # Kelompokkan VM berdasarkan tier (mips, pes, rate) untuk Tier-Shift Probing
    tier_map: dict[tuple[float, int, float], list[int]] = {}
    for j in range(m):
        tk = (float(problem.mips[j]), int(problem.pes[j]), float(problem.rate[j]))
        tier_map.setdefault(tk, []).append(j)
    tier_list = list(tier_map.values())
    vm_tier_idx = [0] * m
    for tidx, vms_in_t in enumerate(tier_list):
        for j in vms_in_t:
            vm_tier_idx[j] = tidx

    seen: set[tuple] = set()
    archive: list[tuple[float, list[int], list[float]]] = []
    best_f = math.inf
    best_assign: list[int] | None = None
    best_prio: list[float] | None = None
    active_prior_key = "raw"

    def _sol_key(a: Sequence[int], p: Sequence[float]) -> tuple:
        if p is dl:
            return (0, tuple(a))
        return (1, tuple(a), tuple(round(x, 2) for x in p))

    def eval_batch(
        cands: list[tuple[list[int], list[float], str]],
    ) -> list[tuple[float, list[int], list[float], str]]:
        nonlocal best_f, best_assign, best_prio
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
                a_cp = list(a)
                p_cp = list(p)
                if len(archive) < 300:
                    archive.append((r.fitness, a_cp, p_cp))
                out.append((r.fitness, a_cp, p_cp, tag))
                if r.fitness < best_f:
                    best_f = r.fitness
                    best_assign = a_cp
                    best_prio = p_cp
        return out

    warm_f = math.inf
    warm_fe = 0

    try:
        # ------------------------------------------------------------------
        # TAHAP 1: Evaluasi Portofolio Konstruktif (build_initial_pool)
        # ------------------------------------------------------------------
        pool = build_initial_pool(problem, rng)
        p1_res = eval_batch([(a, p, f"{name}|{pk}") for name, a, p, pk in pool])
        if p1_res:
            p1_res.sort(key=lambda x: x[0])
            active_prior_key = p1_res[0][3].split("|")[-1]

        cal_pk = calibrate_prior_from_archive(problem, priors, archive)
        if cal_pk in priors:
            active_prior_key = cal_pk

        # ------------------------------------------------------------------
        # TAHAP 2: Multi-Priority Sweep + Fast Deterministic Polish (< 8% FE)
        # ------------------------------------------------------------------
        if best_assign is not None and best_prio is not None and has_time(0.28):
            if problem.deadline is not None:
                prio_tests: list[tuple[list[int], list[float], str]] = [
                    (best_assign, dl, "p_edd"),
                ]
                for pk_t in (active_prior_key, "raw", "moderate"):
                    Lp_t = priors[pk_t]
                    for mg in (0.85, 1.00, 1.15):
                        prio_tests.append(
                            (best_assign, build_moore_hodgson_prio(problem, best_assign, Lp_t, mg), f"p_mh|{pk_t}")
                        )
                    prio_tests.append(
                        (best_assign, build_spt_edd_prio(problem, best_assign, Lp_t, 0.5), f"p_spt|{pk_t}")
                    )
                eval_batch(prio_tests)

            polish_cands: list[tuple[list[int], list[float], str]] = []
            polish_specs = [
                (active_prior_key, 1.0),
                (active_prior_key, 1.55),
                ("raw", 1.0),
                ("raw", 1.55),
            ]
            if active_prior_key != "moderate":
                polish_specs.append(("moderate", 1.25))

            base_a2 = list(best_assign)
            base_p2 = list(best_prio)
            for pk, sm in polish_specs:
                if not has_time(0.28):
                    break
                snaps = _deterministic_polish(
                    problem,
                    priors[pk],
                    base_a2,
                    base_p2,
                    elig,
                    max_passes=3,
                    deadline_cpu=t_cpu0 + cpu_safe * 0.28,
                    sla_mult=sm,
                )
                for sn_a, sn_p in snaps:
                    polish_cands.append((sn_a, sn_p, f"pol|{pk}"))
                    if problem.deadline is not None:
                        polish_cands.append((sn_a, dl, f"pol_edd|{pk}"))

            if polish_cands:
                eval_batch(polish_cands)

            active_prior_key = calibrate_prior_from_archive(problem, priors, archive)

        warm_f = best_f
        warm_fe = evaluate.used

        # ------------------------------------------------------------------
        # TAHAP 3: Adaptive Surrogate-Guided + Direct-Oracle Tier/Priority Rescue
        # ------------------------------------------------------------------
        if best_assign is not None and best_prio is not None and multi_elig and evaluate.remaining > 0:
            cost_per_mi = [problem.rate[j] / problem.mips[j] for j in range(m)]
            vm_by_cost = sorted(range(m), key=lambda j: cost_per_mi[j])
            cheap_vms = set(vm_by_cost[: max(2, m // 2)])
            expensive_vms = set(vm_by_cost[max(1, m // 2):])
            vm_by_speed = sorted(range(m), key=lambda j: problem.mips[j], reverse=True)
            fast_vms = vm_by_speed[: max(2, m // 3)]

            heavy_tasks = sorted(multi_elig, key=lambda i: L_raw[i], reverse=True)
            tight_dl_tasks = sorted(multi_elig, key=lambda i: dl[i])

            is_tight = (problem.budget / max(1, n)) <= 8.0
            if n >= 900:
                pool_size = 40 if is_tight else 32
                batch_k = 10 if is_tight else 20
            else:
                pool_size = 54 if is_tight else 40
                batch_k = 8 if is_tight else 16

            uniq_modes = []
            for md in (
                (active_prior_key, 1.25),
                (active_prior_key, 1.65),
                ("raw", 1.25),
                ("moderate", 1.40),
                ("u050", 1.35),
                ("u035", 1.35),
                ("heavy_tail", 1.25),
            ):
                if md not in uniq_modes:
                    uniq_modes.append(md)

            mode_idx = 0
            cur_pk, cur_sm = uniq_modes[0]
            fs_cur = FastSurrogate(problem, priors[cur_pk], best_prio, best_assign, sla_mult=cur_sm)
            best_sla_est = fs_cur.sla_metric()

            # Peta VM -> daftar task saat ini (untuk Intra-VM Priority Rescue ultra-cepat)
            def _vm_task_map(assign_vec: Sequence[int]) -> list[list[int]]:
                res = [[] for _ in range(m)]
                for idx, v in enumerate(assign_vec):
                    res[v].append(idx)
                return res

            vm_tasks = _vm_task_map(best_assign)

            stall = 0
            iter_no = 0
            heavy_ptr = 0
            all_ptr = 0
            prio_ptr = 0
            ils_cooldown = 0

            while evaluate.remaining > 0 and has_time(1.0):
                iter_no += 1
                fe_frac = evaluate.used / max(1, problem.budget)

                # Saat stall & cooldown selesai: 1-2 ILS burst + rotasi prior (hemat CPU!)
                if stall >= 7 and ils_cooldown <= 0 and has_time(0.92):
                    burst_cands: list[tuple[list[int], list[float], str]] = []
                    if problem.deadline is not None:
                        for mg in (0.88, 1.00, 1.15):
                            burst_cands.append(
                                (
                                    list(best_assign),
                                    build_moore_hodgson_prio(problem, best_assign, priors[cur_pk], mg),
                                    "mh_ref",
                                )
                            )
                    ruin_k = max(3, min(8, n // 50))
                    a_ils, p_ils = _ils_ruin_recreate(
                        problem, priors[cur_pk], best_assign, best_prio, elig, rng, cur_sm, ruin_k
                    )
                    burst_cands.append((a_ils, p_ils, "ils"))

                    prev_b = best_f
                    eval_batch(burst_cands)
                    ils_cooldown = 8

                    if best_f < prev_b:
                        stall = 0
                        fs_cur = FastSurrogate(
                            problem, priors[cur_pk], best_prio, best_assign, sla_mult=cur_sm
                        )
                        best_sla_est = fs_cur.sla_metric()
                        vm_tasks = _vm_task_map(best_assign)
                        continue
                    mode_idx = (mode_idx + 1) % len(uniq_modes)
                    cur_pk, cur_sm = uniq_modes[mode_idx]
                    fs_cur = FastSurrogate(
                        problem, priors[cur_pk], best_prio, best_assign, sla_mult=cur_sm
                    )
                    best_sla_est = fs_cur.sla_metric()
                    stall = 0
                else:
                    if ils_cooldown > 0:
                        ils_cooldown -= 1

                # Jaga keseimbangan: Surrogate-Screened (~65%) + Direct-Oracle Tier/Priority (~35%)
                # agar FE tidak terbuang pada mutasi acak, namun blind-spot estimasi tetap tertembus!
                if is_tight:
                    use_direct = (iter_no % 4 == 0) or (stall >= 4)
                else:
                    use_direct = (iter_no % 3 == 0) or (stall >= 3)

                mk_order = sorted(range(m), key=lambda j: fs_cur.vm_mk[j], reverse=True)
                hot_vms = mk_order[: max(2, m // 4)]
                cold_vms = mk_order[-max(2, m // 3):]
                late_list = fs_cur.late_tasks()
                hot_tasks = [i for j in hot_vms for _, i in fs_cur.vm_items[j] if len(elig[i]) > 1]
                exp_tasks = [i for j in expensive_vms for _, i in fs_cur.vm_items[j] if len(elig[i]) > 1]

                tier_lightest = [min(vms_t, key=lambda j: fs_cur.vm_load[j]) for vms_t in tier_list]

                base_assign = list(best_assign)
                base_prio = list(best_prio)
                prev_best = best_f

                cand_items: list[tuple[list[int], list[float], tuple]] = []
                used_desc: set[tuple] = set()

                def _push_move(mtype: int, data: tuple) -> bool:
                    desc = (mtype, data)
                    if desc in used_desc:
                        return False
                    used_desc.add(desc)
                    if mtype == 0:
                        i, v = data
                        a_n = list(base_assign)
                        a_n[i] = v
                        # Reset prio task yang pindah VM ke deadline aslinya (deadline-anchored EDD!)
                        if problem.deadline is not None and base_prio[i] != dl[i]:
                            p_n = list(base_prio)
                            p_n[i] = dl[i]
                            cand_items.append((a_n, p_n, desc))
                        else:
                            cand_items.append((a_n, base_prio, desc))
                    elif mtype == 1:
                        i1, i2 = data
                        a_n = list(base_assign)
                        a_n[i1], a_n[i2] = a_n[i2], a_n[i1]
                        if problem.deadline is not None and (base_prio[i1] != dl[i1] or base_prio[i2] != dl[i2]):
                            p_n = list(base_prio)
                            p_n[i1] = dl[i1]
                            p_n[i2] = dl[i2]
                            cand_items.append((a_n, p_n, desc))
                        else:
                            cand_items.append((a_n, base_prio, desc))
                    elif mtype == 2:
                        i, new_p = data
                        p_n = list(base_prio)
                        p_n[i] = new_p
                        cand_items.append((base_assign, p_n, desc))
                    elif mtype == 3:
                        i1, i2 = data
                        p_n = list(base_prio)
                        p_n[i1], p_n[i2] = p_n[i2], p_n[i1]
                        cand_items.append((base_assign, p_n, desc))
                    return True

                target_k = min(batch_k, evaluate.remaining)

                if use_direct:
                    tries = 0
                    while len(cand_items) < target_k and tries < target_k * 8:
                        tries += 1
                        r = rng.random()
                        if r < 0.26:
                            # 1. Tier-Shift sistematis: coba pindahkan task ke VM teringan di tier lain!
                            if rng.random() < 0.65:
                                i = heavy_tasks[heavy_ptr % len(heavy_tasks)]
                                heavy_ptr += 1
                            else:
                                i = multi_elig[all_ptr % len(multi_elig)]
                                all_ptr += 1
                            cur_v = base_assign[i]
                            cur_t = vm_tier_idx[cur_v]
                            other_tiers = [t for t in range(len(tier_list)) if t != cur_t]
                            if other_tiers and rng.random() < 0.75:
                                t_pick = rng.choice(other_tiers)
                                v = tier_lightest[t_pick]
                                if v not in elig_sets[i]:
                                    v = rng.choice(elig[i])
                            else:
                                v = rng.choice(elig[i])
                            if v != cur_v:
                                _push_move(0, (i, v))
                        elif r < 0.50 and problem.deadline is not None:
                            # 2. Intra-VM Priority Rescue langsung di oracle (gratis biaya & makespan di 1-PE!)
                            v_j = prio_ptr % m
                            prio_ptr += 1
                            vt = vm_tasks[v_j]
                            if len(vt) < 2:
                                continue
                            # Urutkan task di VM v_j berdasarkan prio saat ini
                            vt_sorted = sorted(vt, key=lambda idx: (base_prio[idx], idx))
                            sub_r = rng.random()
                            if sub_r < 0.45:
                                # Eject task terpanjang (atau besar acak) di separuh depan ke ekor antrean!
                                front = vt_sorted[: max(1, (len(vt_sorted) * 2) // 3)]
                                i_long = max(front, key=lambda idx: L_raw[idx]) if rng.random() < 0.6 else rng.choice(front)
                                max_p = base_prio[vt_sorted[-1]]
                                if i_long != vt_sorted[-1]:
                                    _push_move(2, (i_long, max_p + 10.0))
                            elif sub_r < 0.75:
                                # Promote task dari separuh belakang ke depan (menolong task yg dioverestimasi!)
                                back = vt_sorted[len(vt_sorted) // 2:]
                                i_back = min(back, key=lambda idx: dl[idx]) if rng.random() < 0.6 else rng.choice(back)
                                min_p = base_prio[vt_sorted[0]]
                                # Taruh sebelum task pertama atau di posisi tengah-depan
                                target_pos = rng.randrange(0, max(1, len(vt_sorted) // 2))
                                if target_pos == 0:
                                    new_p = min_p - 10.0
                                else:
                                    new_p = 0.5 * (base_prio[vt_sorted[target_pos - 1]] + base_prio[vt_sorted[target_pos]])
                                if new_p < base_prio[i_back]:
                                    _push_move(2, (i_back, new_p))
                            else:
                                # Swap prio dua task dalam VM yang sama
                                pos1 = rng.randrange(len(vt_sorted))
                                pos2 = rng.randrange(len(vt_sorted))
                                if pos1 != pos2:
                                    i1, i2 = vt_sorted[pos1], vt_sorted[pos2]
                                    if base_prio[i1] != base_prio[i2]:
                                        _push_move(3, (i1, i2) if i1 < i2 else (i2, i1))
                        elif r < 0.72:
                            # 3. Cross-VM Swap (tukar beban antar VM/tier berbeda)
                            i1 = rng.choice(hot_tasks if (hot_tasks and rng.random() < 0.45) else multi_elig)
                            i2 = rng.choice(multi_elig)
                            u1, u2 = base_assign[i1], base_assign[i2]
                            if u1 != u2 and (u2 in elig_sets[i1]) and (u1 in elig_sets[i2]):
                                _push_move(1, (i1, i2) if i1 < i2 else (i2, i1))
                        elif r < 0.88 and exp_tasks:
                            # 4. Downgrade task dari VM mahal ke VM lebih murah
                            i = rng.choice(exp_tasks)
                            cur_v = base_assign[i]
                            cand_v = [v for v in elig[i] if v in cheap_vms and v != cur_v]
                            v = rng.choice(cand_v) if cand_v else rng.choice(elig[i])
                            if v != cur_v:
                                _push_move(0, (i, v))
                        else:
                            # 5. Rescue deadline ketat ke VM cepat/ringan
                            idx_lim = max(1, len(tight_dl_tasks) // 2)
                            i = tight_dl_tasks[rng.randrange(idx_lim)]
                            cur_v = base_assign[i]
                            cand_v = [v for v in fast_vms if v != cur_v and v in elig_sets[i]]
                            if not cand_v:
                                cand_v = [v for v in cold_vms if v != cur_v and v in elig_sets[i]]
                            v = rng.choice(cand_v) if cand_v else rng.choice(elig[i])
                            if v != cur_v:
                                _push_move(0, (i, v))
                else:
                    # Surrogate-Screened Pool (O(n/m) via FastSurrogate)
                    scored_moves: list[tuple[float, int, tuple]] = []
                    for _ in range(pool_size):
                        r = rng.random()
                        if r < 0.28 and hot_tasks:
                            i = rng.choice(hot_tasks)
                            cur_v = fs_cur.assign[i]
                            if rng.random() < 0.65:
                                c_elig = [v for v in cold_vms if v != cur_v and v in elig_sets[i]]
                                v = rng.choice(c_elig) if c_elig else rng.choice(elig[i])
                            else:
                                v = rng.choice(elig[i])
                            if v != cur_v:
                                scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))
                        elif r < 0.54 and late_list:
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
                        if _push_move(mtype, data) and len(cand_items) >= target_k:
                            break

                if not cand_items:
                    stall += 1
                    continue

                # Deduplikasi terhadap cache `seen`
                unique_items = []
                for a, p, desc in cand_items:
                    k = _sol_key(a, p)
                    if k not in seen:
                        seen.add(k)
                        unique_items.append((a, p, desc))

                if not unique_items or evaluate.remaining <= 0:
                    stall += 1
                    continue

                take_n = min(len(unique_items), evaluate.remaining)
                unique_items = unique_items[:take_n]

                res_list = evaluate([(a, p) for a, p, _ in unique_items])
                improving: list[tuple[float, tuple]] = []
                tie_improved = False

                for (a, p, desc), r in zip(unique_items, res_list):
                    if r.feasible and r.fitness is not None:
                        if r.fitness < prev_best:
                            improving.append((r.fitness, desc))
                        if r.fitness < best_f:
                            best_f = r.fitness
                            best_assign = list(a)
                            best_prio = list(p)
                        elif r.fitness == best_f and desc[0] == 0:
                            # Fast O(n/m) SLA tie-breaking pada 4 angka penting!
                            s_new = fs_cur.eval_relocate_sla(desc[1][0], desc[1][1])
                            if s_new < best_sla_est - 1e-6:
                                best_sla_est = s_new
                                best_assign = list(a)
                                best_prio = list(p)
                                tie_improved = True

                # COMBO ACCEPTANCE: gabungkan move non-konflik yang sama-sama membaik!
                if len(improving) >= 2 and evaluate.remaining > 0 and has_time(1.0):
                    improving.sort(key=lambda x: x[0])
                    combo_batch: list[tuple[list[int], list[float], str]] = []
                    for cap in (2, 4, min(8, len(improving))):
                        if cap > len(improving):
                            continue
                        a_c = list(base_assign)
                        p_c = list(base_prio)
                        touched_t: set[int] = set()
                        touched_vm_p: set[int] = set()
                        applied = 0
                        for _, (mtype, data) in improving[:cap]:
                            if mtype == 0:
                                i, v = data
                                if i not in touched_t:
                                    a_c[i] = v
                                    if problem.deadline is not None:
                                        p_c[i] = dl[i]
                                    touched_t.add(i)
                                    applied += 1
                            elif mtype == 1:
                                i1, i2 = data
                                if i1 not in touched_t and i2 not in touched_t:
                                    a_c[i1], a_c[i2] = a_c[i2], a_c[i1]
                                    if problem.deadline is not None:
                                        p_c[i1] = dl[i1]
                                        p_c[i2] = dl[i2]
                                    touched_t.add(i1)
                                    touched_t.add(i2)
                                    applied += 1
                            elif mtype == 2:
                                i, new_p = data
                                vj = base_assign[i]
                                if i not in touched_t and vj not in touched_vm_p:
                                    p_c[i] = new_p
                                    touched_t.add(i)
                                    touched_vm_p.add(vj)
                                    applied += 1
                            elif mtype == 3:
                                i1, i2 = data
                                vj = base_assign[i1]
                                if i1 not in touched_t and i2 not in touched_t and vj not in touched_vm_p:
                                    p_c[i1], p_c[i2] = p_c[i2], p_c[i1]
                                    touched_t.add(i1)
                                    touched_t.add(i2)
                                    touched_vm_p.add(vj)
                                    applied += 1
                        if applied >= 2:
                            combo_batch.append((a_c, p_c, "combo"))
                    if combo_batch:
                        eval_batch(combo_batch)

                if best_f < prev_best or tie_improved:
                    if best_f < prev_best:
                        stall = 0
                    fs_cur = FastSurrogate(
                        problem, priors[cur_pk], best_prio, best_assign, sla_mult=cur_sm
                    )
                    best_sla_est = fs_cur.sla_metric()
                    vm_tasks = _vm_task_map(best_assign)
                else:
                    stall += 1

    except BudgetExhausted:
        pass

    elapsed_cpu = time.process_time() - t_cpu0
    print(
        f"[MHS-CalHybrid-C6] warm=({warm_fe} FE, fit={warm_f:.5g}, cal={active_prior_key}) "
        f"final=({evaluate.used}/{problem.budget} FE, fit={best_f:.5g}, cpu={elapsed_cpu:.2f}s/{problem.cpu_limit_s:.0f}s)",
        file=sys.stderr,
    )
    if best_assign is None:
        return [elig[i][0] for i in range(n)], dl
    return best_assign, best_prio if best_prio is not None else dl


if __name__ == "__main__":
    run(solve)
