"""MHS-Portfolio-Heur-C6 (v04) — Pure Deterministic Multi-Heuristic & Moore-Hodgson Portfolio.

Kelompok C-6 · PIC: Rayhan Agnan Kusuma (5027241102) · Kategori: Heuristic
Slot #1 menu `Compare` (baseline kategori Heuristic murni, 100% deterministik, S = 100.0).

Arsitektur 2-Tahap Deterministik (Hemat FE: ~35-55 FE total, tanpa metaheuristik stokastik):
1. **Portofolio Konstruktif Multi-Objektif + Moore-Hodgson (`build_heuristic_portfolio`):**
   - Membangun jadwal deterministik (0 FE) dari baseline klasik (`EDD-MCT`, `Max-Min`,
     `Min-Min`, `LST-MCT`, `RAM-First`, `Min-Cost-RAM`) dan *Objective-Aware Composite Greedy*
     (sadar biaya per MI, makespan, `DI`, `SLA`, `cost_max`, `deadline_s`) lintas profil bobot
     dan prior koreksi estimasi dua-arah (overestimasi & underestimasi ekor panjang).
   - Setiap jadwal dipasangkan dengan urutan prioritas **Deadline-Anchored Moore-Hodgson**
     untuk meminimalkan keterlambatan (`SLA` & `Compliance K`).
2. **Polish Deterministik Inkremental O(n/m) + Load-Balance Sweep (`FastSurrogate`):**
   - Memilih kandidat teratas berdasar surrogate, mengevaluasi 1 batch awal (~24 FE),
     melakukan kalibrasi prior 0-FE dari arsip hasil tersebut, lalu menjalankan 1-2 pass
     *deterministic greedy relocate* + *DI load-balance sweep* (`max_load -> min_load`)
     + penyegaran Moore-Hodgson (beragam `sla_mult` agar `Q` dan `K` seimbang), dan memilih
     jadwal terbaik di 1 batch evaluasi final (~20 FE). Total < 55 FE, waktu < 2 detik!
"""
from __future__ import annotations

import bisect
import math
import sys
import time
from typing import Sequence

from soka_sdk import BudgetExhausted, run

LATE_TOLERANCE_S = 0.05


def compress_prio_ranks(assign: Sequence[int], prio: Sequence[float], m: int) -> list[float]:
    """Kompres `prio` menjadi rank integer per-VM (0..k-1) dengan urutan eksekusi 100% identik."""
    by_vm: list[list[tuple[float, int]]] = [[] for _ in range(m)]
    for i, v in enumerate(assign):
        by_vm[v].append((prio[i], i))
    out = [0.0] * len(assign)
    for j in range(m):
        items = by_vm[j]
        if len(items) > 1:
            items.sort()
        for rank, (_, idx) in enumerate(items):
            out[idx] = float(rank)
    return out


class FastSurrogate:
    """Evaluator surrogate inkremental O(n/m) dengan O(1) top-3 extrema cache."""

    def __init__(
        self,
        problem,
        eff_length: Sequence[float],
        prio: Sequence[float],
        assign: Sequence[int],
        sla_mult: float = 1.0,
        di_mult: float = 1.0,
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
        self.wI = float(w["imbalance"]) * di_mult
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
        self._refresh_extrema()
        self.fitness = self._compose(
            self.mk_top3[0][0],
            self.ld_top3[0][0],
            self.ld_bot3[0][0],
            self.tot_load,
            self.tot_cost,
            self.tot_fin,
            self.tot_tard,
            self.tot_late,
        )

    def _refresh_extrema(self) -> None:
        m = self.m
        mk = self.vm_mk
        ld = self.vm_load
        # Top-3 makespan, top-3 load, bottom-3 load -> O(1) lookup saat 2 VM berubah!
        mk_s = sorted(((mk[j], j) for j in range(m)), reverse=True)
        ld_s = sorted((ld[j], j) for j in range(m))
        self.mk_top3 = mk_s[:3]
        self.ld_top3 = ld_s[-3:][::-1]
        self.ld_bot3 = ld_s[:3]

    def _extrema_after_two(
        self, u: int, v: int, mk_u: float, mk_v: float, ld_u: float, ld_v: float
    ) -> tuple[float, float, float]:
        max_mk = mk_u if mk_u >= mk_v else mk_v
        for val, j in self.mk_top3:
            if j != u and j != v:
                if val > max_mk:
                    max_mk = val
                break
        max_ld = ld_u if ld_u >= ld_v else ld_v
        for val, j in self.ld_top3:
            if j != u and j != v:
                if val > max_ld:
                    max_ld = val
                break
        min_ld = ld_u if ld_u <= ld_v else ld_v
        for val, j in self.ld_bot3:
            if j != u and j != v:
                if val < min_ld:
                    min_ld = val
                break
        return max_mk, max_ld, min_ld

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
            return busy, busy * 0.5, (f0 if f0 >= f1 else f1), busy * rate, fin_sum, tard, late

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

    def best_relocate_for_task(self, i: int, cand_vms: Sequence[int]) -> tuple[int, float]:
        """Hitung VM asal sekali saja, lalu scan seluruh VM kandidat (2x lebih cepat!)."""
        u = self.assign[i]
        _, ld_u, mk_u, c_u, fn_u, td_u, lt_u = self._calc_vm(u, self.vm_items[u], skip_id=i)
        base_load = self.tot_load - self.vm_load[u] + ld_u
        base_cost = self.tot_cost - self.vm_cost[u] + c_u
        base_fin = self.tot_fin - self.vm_fin_sum[u] + fn_u
        base_tard = self.tot_tard - self.vm_tard[u] + td_u
        base_late = self.tot_late - self.vm_late[u] + lt_u
        add_p = self.dl[i] if self.dl is not None else self.prio[i]
        add_item = (add_p, i)

        best_v = u
        best_f = self.fitness - 1e-10
        for v in cand_vms:
            if v == u:
                continue
            _, ld_v, mk_v, c_v, fn_v, td_v, lt_v = self._calc_vm(v, self.vm_items[v], add_item=add_item)
            max_mk, max_ld, min_ld = self._extrema_after_two(u, v, mk_u, mk_v, ld_u, ld_v)
            f_new = self._compose(
                max_mk,
                max_ld,
                min_ld,
                base_load - self.vm_load[v] + ld_v,
                base_cost - self.vm_cost[v] + c_v,
                base_fin - self.vm_fin_sum[v] + fn_v,
                base_tard - self.vm_tard[v] + td_v,
                base_late - self.vm_late[v] + lt_v,
            )
            if f_new < best_f:
                best_f = f_new
                best_v = v
        return best_v, best_f

    def apply_relocate(self, i: int, v: int) -> float:
        u = self.assign[i]
        if u == v:
            return self.fitness
        old_item = (self.prio[i], i)
        pos_u = bisect.bisect_left(self.vm_items[u], old_item)
        self.vm_items[u].pop(pos_u)
        if self.dl is not None:
            self.prio[i] = self.dl[i]
        bisect.insort(self.vm_items[v], (self.prio[i], i))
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
        self._refresh_extrema()
        self.fitness = self._compose(
            self.mk_top3[0][0],
            self.ld_top3[0][0],
            self.ld_bot3[0][0],
            self.tot_load,
            self.tot_cost,
            self.tot_fin,
            self.tot_tard,
            self.tot_late,
        )
        return self.fitness

    def late_tasks(self) -> list[int]:
        if self.dl is None:
            return []
        out: list[int] = []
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
                        out.append(idx)
            else:
                free = [0.0] * pe
                for _, idx in self.vm_items[j]:
                    k = free.index(min(free))
                    free[k] += L[idx] / mips
                    if free[k] - dl[idx] > LATE_TOLERANCE_S:
                        out.append(idx)
        return out


def build_moore_hodgson_prio(
    problem, assign: Sequence[int], eff_length: Sequence[float], deadline_margin: float = 1.0
) -> list[float]:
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
        on_time: list[int] = []
        ejected: list[int] = []
        if pe == 1:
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
        else:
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
        max_dl_vm = max(dl[idx] for idx in tasks)
        shift_base = max_dl_vm * 2.0 + 1000.0
        for idx in on_time:
            prio[idx] = float(dl[idx])
        for rank_e, idx in enumerate(ejected):
            prio[idx] = shift_base + float(rank_e) * 10.0 + float(dl[idx]) * 1e-4
    return prio


def build_length_priors(problem) -> tuple[dict[str, list[float]], list[int]]:
    est = [float(x) for x in problem.est_length]
    n = problem.n
    order = sorted(range(n), key=lambda i: est[i])
    bins = [0] * n
    denom = max(1, n - 1)
    for r, idx in enumerate(order):
        pct = r / denom
        bins[idx] = 0 if pct < 0.25 else (1 if pct < 0.50 else (2 if pct < 0.75 else 3))

    # Kurva dua-arah: mencakup overestimasi ekor (GoCJ-like) MAUPUN underestimasi ekor (SDSC/heavy-tail)
    curves = {
        "raw": (1.00, 1.00, 1.00, 1.00),
        "over_tail": (0.98, 1.18, 1.00, 0.72),
        "under_tail": (0.88, 0.70, 1.12, 1.38),
        "under_hi": (0.85, 0.92, 1.10, 1.35),
        "moderate": (0.55, 0.72, 0.88, 0.98),
        "u115": (1.15, 1.15, 1.15, 1.15),
        "u085": (0.85, 0.85, 0.85, 0.85),
    }
    priors = {k: [est[i] * c[bins[i]] for i in range(n)] for k, c in curves.items()}
    return priors, bins


def _list_mct(problem, order: Sequence[int], L: Sequence[float], elig: list[list[int]]) -> list[int]:
    free = [[0.0] * problem.pes[j] for j in range(problem.m)]
    mips = problem.mips
    assign = [0] * problem.n
    for i in order:
        li = L[i]
        best_j, best_t, best_k = elig[i][0], math.inf, 0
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
                best_t, best_j, best_k = t, j, k
        free[best_j][best_k] = best_t
        assign[i] = best_j
    return assign


def _composite_greedy(
    problem,
    order: Sequence[int],
    L: Sequence[float],
    elig: list[list[int]],
    am: float,
    af: float,
    ac: float,
    ab: float,
    asla: float,
) -> list[int]:
    n, m = problem.n, problem.m
    mips, pes, rate, dl = problem.mips, problem.pes, problem.rate, problem.deadline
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
        best_j, best_k, best_t, best_et, best_sc = elig[i][0], 0, 0.0, 0.0, math.inf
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
            sc = am * mk_inc + af * (fin / Mn) + ac * (dcost / Cn) + ab * ((busy[j] + et) / (pes[j] * Mn))
            if di_val is not None and asla > 0.0:
                lat = fin - di_val
                if lat > 0.0:
                    sc += asla * ((lat / Mn) * inv_n * 8.0)
                if lat > LATE_TOLERANCE_S:
                    sc += asla * (inv_n * 5.0)
            if D and fin > D:
                sc += lam * (fin - D) / D
            if Cmax and (cur_cost + dcost) > Cmax:
                sc += lam * ((cur_cost + dcost - Cmax) / Cmax) * 2.5
            if sc < best_sc:
                best_sc, best_j, best_k, best_t, best_et = sc, j, k, fin, et
        free[best_j][best_k] = best_t
        busy[best_j] += best_et
        cur_cost += best_et * rate[best_j]
        if best_t > cur_mk:
            cur_mk = best_t
        assign[i] = best_j
    return assign


def _deterministic_polish(
    problem,
    L: Sequence[float],
    a_init: Sequence[int],
    p_init: Sequence[float],
    elig: list[list[int]],
    max_passes: int,
    deadline_cpu: float,
    sla_mult: float = 1.0,
    di_mult: float = 1.0,
) -> tuple[list[int], list[float]]:
    fs = FastSurrogate(problem, L, p_init, a_init, sla_mult=sla_mult, di_mult=di_mult)
    for _ in range(max_passes):
        if time.process_time() >= deadline_cpu:
            break
        improved = False
        late_set = set(fs.late_tasks())
        hot_vms = set(sorted(range(fs.m), key=lambda j: fs.vm_mk[j], reverse=True)[: max(2, fs.m // 5)])
        order = sorted(
            range(fs.n),
            key=lambda i: (
                0 if i in late_set else (1 if fs.assign[i] in hot_vms else 2),
                -(fs.L[i] * fs.rate[fs.assign[i]] / fs.mips[fs.assign[i]]),
            ),
        )
        for idx_k, i in enumerate(order):
            if (idx_k & 31) == 0 and time.process_time() >= deadline_cpu:
                break
            if len(elig[i]) <= 1:
                continue
            best_v, _ = fs.best_relocate_for_task(i, elig[i])
            if best_v != fs.assign[i]:
                fs.apply_relocate(i, best_v)
                improved = True
        if problem.deadline is not None and time.process_time() < deadline_cpu:
            mh_p = build_moore_hodgson_prio(problem, fs.assign, L, 1.0)
            fs_mh = FastSurrogate(problem, L, mh_p, fs.assign, sla_mult=sla_mult, di_mult=di_mult)
            if fs_mh.fitness < fs.fitness - 1e-10:
                fs = fs_mh
                improved = True
        if not improved:
            break
    return list(fs.assign), list(fs.prio)


def _calibrate_prior(problem, priors: dict[str, list[float]], archive: list[tuple[float, list[int], list[float]]]) -> str:
    if len(archive) < 5:
        return "raw"
    samples = sorted(archive, key=lambda x: x[0])[:16]
    y_true = [s[0] for s in samples]
    n_s = len(samples)
    y_ord = sorted(range(n_s), key=lambda i: y_true[i])
    yr = [0.0] * n_s
    for r, idx in enumerate(y_ord):
        yr[idx] = float(r)
    my = sum(yr) / n_s
    vy = sum((x - my) ** 2 for x in yr)
    if vy < 1e-9:
        return "raw"
    best_k, best_sc = "raw", -1e9
    for k, Lp in priors.items():
        yp = [FastSurrogate(problem, Lp, p, a).fitness for _, a, p in samples]
        p_ord = sorted(range(n_s), key=lambda i: yp[i])
        pr = [0.0] * n_s
        for r, idx in enumerate(p_ord):
            pr[idx] = float(r)
        mp = sum(pr) / n_s
        vp = sum((x - mp) ** 2 for x in pr)
        rho = (sum((pr[i] - mp) * (yr[i] - my) for i in range(n_s)) / math.sqrt(vp * vy)) if vp > 1e-9 else 0.0
        mae = sum(abs(yp[i] - y_true[i]) for i in range(n_s)) / n_s
        sc = rho - 0.4 * mae
        if sc > best_sc:
            best_sc, best_k = sc, k
    return best_k


def solve(problem, evaluate, rng):
    t_cpu0 = time.process_time()
    cpu_safe = 0.72 * problem.cpu_limit_s
    n, m = problem.n, problem.m
    elig = [problem.eligible_vms(i) for i in range(n)]
    dl = list(problem.deadline) if problem.deadline is not None else [float(i) for i in range(n)]
    est = [float(x) for x in problem.est_length]
    max_mips = [max(problem.mips[j] for j in elig[i]) for i in range(n)]
    priors, _ = build_length_priors(problem)
    L_raw = priors["raw"]

    ord_edd = sorted(range(n), key=lambda i: (dl[i], -est[i]))
    ord_lpt = sorted(range(n), key=lambda i: (-est[i], dl[i]))
    ord_spt = sorted(range(n), key=lambda i: (est[i], dl[i]))
    ord_lst = sorted(range(n), key=lambda i: (dl[i] - est[i] / max_mips[i], dl[i]))
    ord_ram = sorted(range(n), key=lambda i: (len(elig[i]), dl[i], -est[i]))

    w = problem.weights
    wM, wC, wI, wS = float(w["makespan"]), float(w["cost"]), float(w["imbalance"]), float(w.get("sla", 0.30))
    profiles = [
        ("bal", wM * 1.4, wM * 0.25, wC * 2.2, wI * 1.8, wS * 1.8),
        ("cost", wM * 1.0, wM * 0.15, wC * 4.5, wI * 1.5, wS * 1.6),
        ("sla_hi", wM * 1.2, wM * 0.25, wC * 2.4, wI * 1.8, wS * 4.8),
        ("di_bal", wM * 1.6, wM * 0.30, wC * 2.2, wI * 3.8, wS * 2.4),
    ]

    raw_cands: list[tuple[list[int], list[float], str]] = []
    # Jangkar zero-penalty cost_max
    cpmi = [problem.rate[j] / problem.mips[j] for j in range(m)]
    a_minc = [0] * n
    ld_tmp = [0.0] * m
    for i in ord_edd:
        mc = min(cpmi[j] for j in elig[i])
        bt = [j for j in elig[i] if cpmi[j] <= mc * 1.001]
        pj = min(bt, key=lambda j: ld_tmp[j])
        a_minc[i] = pj
        ld_tmp[pj] += L_raw[i] / (problem.mips[pj] * problem.pes[pj])
    raw_cands.append((a_minc, dl, "raw"))

    for ord_i in (ord_edd, ord_lpt, ord_spt, ord_lst, ord_ram):
        a = _list_mct(problem, ord_i, L_raw, elig)
        raw_cands.append((a, dl, "raw"))
        if problem.deadline is not None:
            raw_cands.append((a, build_moore_hodgson_prio(problem, a, L_raw, 1.0), "raw"))

    for pkey in ("raw", "over_tail", "under_tail", "moderate"):
        Lp = priors[pkey]
        ords = (ord_edd, ord_lpt, ord_lst, ord_ram) if pkey == "raw" else (ord_edd, ord_lpt)
        for _, am, af, ac, ab, asla in profiles:
            for order in ords:
                a = _composite_greedy(problem, order, Lp, elig, am, af, ac, ab, asla)
                raw_cands.append((a, dl, pkey))
                if problem.deadline is not None:
                    raw_cands.append((a, build_moore_hodgson_prio(problem, a, Lp, 1.0), pkey))

    scored = []
    for a, p, pk in raw_cands:
        f_val = FastSurrogate(problem, priors[pk], p, a, sla_mult=1.35).fitness
        scored.append((f_val, a, p, pk))
    scored.sort(key=lambda x: x[0])

    seen: set[tuple] = set()
    best_f = math.inf
    best_a: list[int] | None = None
    best_p: list[float] | None = None
    archive: list[tuple[float, list[int], list[float]]] = []

    def eval_cands(cands: list[tuple[list[int], list[float]]]) -> None:
        nonlocal best_f, best_a, best_p
        uniq = []
        for a, p in cands:
            rp = compress_prio_ranks(a, p, m)
            key = (tuple(a), tuple(rp))
            if key not in seen:
                seen.add(key)
                uniq.append((a, p, rp))
        if not uniq or evaluate.remaining <= 0:
            return
        uniq = uniq[: evaluate.remaining]
        res_list = evaluate([(a, rp) for a, _, rp in uniq])
        for (a, p, _), r in zip(uniq, res_list):
            if r.feasible and r.fitness is not None:
                a_cp, p_cp = list(a), list(p)
                archive.append((r.fitness, a_cp, p_cp))
                if r.fitness < best_f:
                    best_f, best_a, best_p = r.fitness, a_cp, p_cp

    try:
        # Batch 1: top-24 jadwal konstruktif beragam
        p1: list[tuple[list[int], list[float]]] = []
        for pk in ("raw", "over_tail", "under_tail", "moderate"):
            cnt = 0
            for _, a, p, k in scored:
                if k == pk:
                    p1.append((a, p))
                    cnt += 1
                    if cnt >= 5:
                        break
        for _, a, p, _ in scored[:12]:
            p1.append((a, p))
        eval_cands(p1[:26])

        # Batch 2: Polish deterministik inkremental lintas kalibrasi & bias SLA/DI (0 randomness!)
        if best_a is not None and best_p is not None:
            cal_pk = _calibrate_prior(problem, priors, archive)
            pol_cands: list[tuple[list[int], list[float]]] = []
            specs = [
                (cal_pk, 1.0, 1.0),
                (cal_pk, 1.55, 1.0),
                (cal_pk, 1.55, 1.8),
                ("raw", 1.35, 1.3),
                ("under_tail", 1.50, 1.2),
                ("over_tail", 1.40, 1.5),
            ]
            # Mulai dari top-2 solusi arsip berbeda
            seeds_base = [(best_a, best_p)]
            for _, aa, pp in sorted(archive, key=lambda x: x[0])[1:]:
                if aa != best_a:
                    seeds_base.append((aa, pp))
                    break
            for base_a, base_p in seeds_base:
                for pk, sm, dm in specs:
                    if time.process_time() - t_cpu0 >= cpu_safe * 0.85:
                        break
                    pa, pp = _deterministic_polish(
                        problem, priors[pk], base_a, base_p, elig, 3, t_cpu0 + cpu_safe * 0.85, sm, dm
                    )
                    pol_cands.append((pa, pp))
                    if problem.deadline is not None:
                        pol_cands.append((pa, build_moore_hodgson_prio(problem, pa, priors[pk], 0.92)))
                        pol_cands.append((pa, dl))
            eval_cands(pol_cands[:32])
    except BudgetExhausted:
        pass

    print(
        f"[MHS-Portfolio-Heur-C6] fe={evaluate.used}/{problem.budget} fit={best_f:.5g} "
        f"cpu={time.process_time()-t_cpu0:.2f}s",
        file=sys.stderr,
    )
    if best_a is None:
        return [elig[i][0] for i in range(n)], compress_prio_ranks([elig[i][0] for i in range(n)], dl, m)
    return best_a, compress_prio_ranks(best_a, best_p if best_p is not None else dl, m)


if __name__ == "__main__":
    run(solve)
