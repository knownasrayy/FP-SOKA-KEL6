"""SAMA-GA-C6 (v03) — Surrogate-Assisted Memetic Genetic Algorithm (Backup Track C).

Kelompok C-6 · PIC: Rayhan Agnan Kusuma (5027241102) · Kategori: Metaheuristic
Slot #2 menu `Compare` (kategori Metaheuristic murni berbasis Evolusi Populasi,
1 berkas .py mandiri, pure Python stdlib).

Arsitektur Surrogate-Assisted Memetic Genetic Algorithm (SAEA / Memetic GA):
1. **Inisialisasi Populasi Beragam (`pop_size = 24-30`):**
   - Menggabungkan kromosom konstruktif teracak (*Randomized Greedy* & *Perturbed List Scheduling*
     pada beberapa profil bobot biaya/makespan/SLA + pengurutan *Moore-Hodgson*), disaring oleh
     `FastSurrogate` lalu dievaluasi dalam 1 batch awal.
2. **Siklus Evolusi Generasional (`(μ + λ)` Elitist Replacement):**
   - **Seleksi:** *Tournament Selection* (`k = 3`) berbasis fitness aktual oracle.
   - **3 Operator Crossover Domain-Specific (100% RAM-feasible by construction):**
     (a) *Uniform Crossover*, (b) *VM-Cluster Crossover* (mempertahankan klaster beban VM terbaik),
     (c) *Deadline/Cost-Guided Crossover* (task ketat mengambil VM lebih cepat, task longgar mengambil VM lebih murah).
   - **3 Operator Mutasi Adaptif:** *Multi-Gene Relocate*, *Cross-VM Swap*, dan *Intra-VM Priority Rescue*
     (eject/promote/swap urutan dalam VM yang sama), dengan laju mutasi meningkat otomatis saat stagnasi.
   - **Surrogate Pre-Screening + Anti Blind-Spot:** Tiap generasi melahirkan ~3x keturunan, menyaringnya
     dengan `FastSurrogate` terkalibrasi (0 FE), lalu mengirim top-k + 25% keturunan langsung (diversity)
     ke `evaluate()` dengan kompresi rank `prio` per-VM (hemat 40% payload JSON gVisor).
   - **Memetic Local Repair & Hyper-Mutation Restart:** Setiap beberapa generasi, keturunan elite menjalani
     1-pass *Lamarckian greedy repair* (0 FE), dan separuh populasi terbawah di-restart bila keragaman turun.
"""
from __future__ import annotations

import bisect
import math
import sys
import time
from typing import Sequence

from soka_sdk import BudgetExhausted, run

LATE_TOLERANCE_S = 0.05


def compress_prio_ranks(assign: Sequence[int], prio: Sequence[float], m: int) -> list[int]:
    by_vm: list[list[tuple[float, int]]] = [[] for _ in range(m)]
    for i, v in enumerate(assign):
        by_vm[v].append((prio[i], i))
    out = [0] * len(assign)
    for j in range(m):
        items = by_vm[j]
        if len(items) > 1:
            items.sort()
        for rank, (_, idx) in enumerate(items):
            out[idx] = rank
    return out


class FastSurrogate:
    """Evaluator surrogate O(n) / O(n/m) dengan O(1) top-3 extrema cache untuk pre-screening GA."""

    def __init__(
        self,
        problem,
        eff_length: Sequence[float],
        prio: Sequence[float],
        assign: Sequence[int],
        sla_mult: float = 1.4,
        di_mult: float = 1.2,
    ):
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
        mk_s = sorted(((self.vm_mk[j], j) for j in range(m)), reverse=True)
        ld_s = sorted((self.vm_load[j], j) for j in range(m))
        self.mk_top3 = mk_s[:3]
        self.ld_top3 = ld_s[-3:][::-1]
        self.ld_bot3 = ld_s[:3]

    def _extrema_after_two(self, u: int, v: int, mk_u: float, mk_v: float, ld_u: float, ld_v: float):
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

    def _calc_vm(self, j: int, items: list[tuple[float, int]], skip_id: int = -1, add_item=None):
        mips, pe, rate, L, dl = self.mips[j], self.pes[j], self.rate[j], self.L, self.dl
        has_dl = dl is not None and self.wS > 0.0
        busy = fin_sum = tard = 0.0
        late = 0
        add_done = add_item is None
        ak = add_item[0] if add_item is not None else 0.0
        aid = add_item[1] if add_item is not None else -1

        if pe == 1:
            t = 0.0
            for pk, idx in items:
                if idx == skip_id:
                    continue
                if not add_done and (ak < pk or (ak == pk and aid < idx)):
                    et = L[aid] / mips
                    t += et
                    busy += et
                    fin_sum += t
                    if has_dl:
                        lat = t - dl[aid]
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
                et = L[aid] / mips
                t += et
                busy += et
                fin_sum += t
                if has_dl:
                    lat = t - dl[aid]
                    if lat > 0.0:
                        tard += lat
                    if lat > LATE_TOLERANCE_S:
                        late += 1
            return busy, busy, t, busy * rate, fin_sum, tard, late

        free = [0.0] * pe
        for pk, idx in items:
            if idx == skip_id:
                continue
            if not add_done and (ak < pk or (ak == pk and aid < idx)):
                et = L[aid] / mips
                busy += et
                k = free.index(min(free))
                free[k] += et
                fin = free[k]
                fin_sum += fin
                if has_dl:
                    lat = fin - dl[aid]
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
            et = L[aid] / mips
            busy += et
            k = free.index(min(free))
            free[k] += et
            fin = free[k]
            fin_sum += fin
            if has_dl:
                lat = fin - dl[aid]
                if lat > 0.0:
                    tard += lat
                if lat > LATE_TOLERANCE_S:
                    late += 1
        return busy, busy / pe, max(free), busy * rate, fin_sum, tard, late

    def _compose(self, M, max_ld, min_ld, tot_ld, tot_cost, tot_fin, tot_tard, tot_late) -> float:
        meanB = tot_ld / self.m
        di = (max_ld - min_ld) / meanB if meanB > 0.0 else 0.0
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
        u = self.assign[i]
        _, ld_u, mk_u, c_u, fn_u, td_u, lt_u = self._calc_vm(u, self.vm_items[u], skip_id=i)
        b_ld = self.tot_load - self.vm_load[u] + ld_u
        b_c = self.tot_cost - self.vm_cost[u] + c_u
        b_fn = self.tot_fin - self.vm_fin_sum[u] + fn_u
        b_td = self.tot_tard - self.vm_tard[u] + td_u
        b_lt = self.tot_late - self.vm_late[u] + lt_u
        add_item = (self.dl[i] if self.dl is not None else self.prio[i], i)
        best_v, best_f = u, self.fitness - 1e-10
        for v in cand_vms:
            if v == u:
                continue
            _, ld_v, mk_v, c_v, fn_v, td_v, lt_v = self._calc_vm(v, self.vm_items[v], add_item=add_item)
            max_mk, max_ld, min_ld = self._extrema_after_two(u, v, mk_u, mk_v, ld_u, ld_v)
            f_new = self._compose(
                max_mk,
                max_ld,
                min_ld,
                b_ld - self.vm_load[v] + ld_v,
                b_c - self.vm_cost[v] + c_v,
                b_fn - self.vm_fin_sum[v] + fn_v,
                b_td - self.vm_tard[v] + td_v,
                b_lt - self.vm_late[v] + lt_v,
            )
            if f_new < best_f:
                best_f, best_v = f_new, v
        return best_v, best_f

    def apply_relocate(self, i: int, v: int) -> float:
        u = self.assign[i]
        if u == v:
            return self.fitness
        self.vm_items[u].pop(bisect.bisect_left(self.vm_items[u], (self.prio[i], i)))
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


def build_moore_hodgson_prio(problem, assign: Sequence[int], L: Sequence[float], margin: float = 1.0) -> list[float]:
    n, m = problem.n, problem.m
    if problem.deadline is None:
        return [float(i) for i in range(n)]
    dl, mips, pes = problem.deadline, problem.mips, problem.pes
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
        mj, pe = mips[j], pes[j]
        on_time: list[int] = []
        ejected: list[int] = []
        if pe == 1:
            t = 0.0
            for i in tasks:
                et = L[i] / mj
                on_time.append(i)
                t += et
                if t > dl[i] * margin + LATE_TOLERANCE_S:
                    wp = max(range(len(on_time)), key=lambda k: L[on_time[k]])
                    rem = on_time.pop(wp)
                    t -= L[rem] / mj
                    ejected.append(rem)
            ejected.sort(key=lambda i: (L[i] / mj, dl[i]))
        else:
            free = [0.0] * pe
            for i in tasks:
                et = L[i] / mj
                k = free.index(min(free))
                if free[k] + et <= dl[i] * margin + LATE_TOLERANCE_S:
                    free[k] += et
                    on_time.append(i)
                else:
                    ejected.append(i)
            ejected.sort(key=lambda i: (-L[i], dl[i]))
        shift_base = max(dl[idx] for idx in tasks) * 2.0 + 1000.0
        for idx in on_time:
            prio[idx] = float(dl[idx])
        for rk, idx in enumerate(ejected):
            prio[idx] = shift_base + float(rk) * 10.0 + float(dl[idx]) * 1e-4
    return prio


def _randomized_greedy(
    problem, order: Sequence[int], L: Sequence[float], elig: list[list[int]], rng, noise: float, ac: float, asla: float
) -> list[int]:
    n, m = problem.n, problem.m
    mips, pes, rate, dl = problem.mips, problem.pes, problem.rate, problem.deadline
    Mn, Cn = float(problem.bounds["makespan_norm"]), float(problem.bounds["cost_norm"])
    D, Cmax = problem.constraints.get("deadline_s"), problem.constraints.get("cost_max")
    lam = float(problem.weights.get("lambda", 3.0))
    free = [[0.0] * pes[j] for j in range(m)]
    busy = [0.0] * m
    cur_mk = cur_cost = 0.0
    assign = [0] * n
    inv_n = 1.0 / max(1, n)

    for i in order:
        li = L[i]
        di = dl[i] if dl is not None else None
        best_j, best_k, best_t, best_et, best_sc = elig[i][0], 0, 0.0, 0.0, math.inf
        for j in elig[i]:
            fj = free[j]
            k = 0 if len(fj) == 1 else (0 if fj[0] <= fj[1] else 1) if len(fj) == 2 else fj.index(min(fj))
            et = li / mips[j]
            fin = fj[k] + et
            dcost = et * rate[j]
            mk_inc = (fin - cur_mk) / Mn if fin > cur_mk else 0.0
            sc = 0.5 * mk_inc + 0.1 * (fin / Mn) + ac * (dcost / Cn) + 0.2 * ((busy[j] + et) / (pes[j] * Mn))
            if di is not None:
                lat = fin - di
                if lat > 0.0:
                    sc += asla * ((lat / Mn) * inv_n * 8.0)
                if lat > LATE_TOLERANCE_S:
                    sc += asla * (inv_n * 5.0)
            if D and fin > D:
                sc += lam * (fin - D) / D
            if Cmax and (cur_cost + dcost) > Cmax:
                sc += lam * ((cur_cost + dcost - Cmax) / Cmax) * 2.5
            if noise > 0.0:
                sc *= 1.0 + rng.uniform(-noise, noise)
            if sc < best_sc:
                best_sc, best_j, best_k, best_t, best_et = sc, j, k, fin, et
        free[best_j][best_k] = best_t
        busy[best_j] += best_et
        cur_cost += best_et * rate[best_j]
        if best_t > cur_mk:
            cur_mk = best_t
        assign[i] = best_j
    return assign


def _memetic_repair(
    problem, L: Sequence[float], a: Sequence[int], p: Sequence[float], elig: list[list[int]], rng, max_steps: int
) -> tuple[list[int], list[float]]:
    """Lamarckian 1-pass partial local repair (0 FE) untuk mempercepat konvergensi kromosom GA."""
    fs = FastSurrogate(problem, L, p, a, sla_mult=1.45, di_mult=1.30)
    idxs = [i for i in range(fs.n) if len(elig[i]) > 1]
    rng.shuffle(idxs)
    for i in idxs[:max_steps]:
        best_v, _ = fs.best_relocate_for_task(i, elig[i])
        if best_v != fs.assign[i]:
            fs.apply_relocate(i, best_v)
    out_p = build_moore_hodgson_prio(problem, fs.assign, L, 1.0) if problem.deadline is not None else list(fs.prio)
    return list(fs.assign), out_p


def solve(problem, evaluate, rng):
    t_cpu0 = time.process_time()
    t_wall0 = time.monotonic()
    cpu_safe = 0.80 * problem.cpu_limit_s
    wall_safe = 0.93 * problem.time_limit_s

    def has_time() -> bool:
        return (time.process_time() - t_cpu0) < cpu_safe and (time.monotonic() - t_wall0) < wall_safe

    n, m = problem.n, problem.m
    elig = [problem.eligible_vms(i) for i in range(n)]
    elig_sets = [set(ev) for ev in elig]
    multi_elig = [i for i in range(n) if len(elig[i]) > 1]
    dl = list(problem.deadline) if problem.deadline is not None else [float(i) for i in range(n)]
    est = [float(x) for x in problem.est_length]
    cpmi = [problem.rate[j] / problem.mips[j] for j in range(m)]
    med_dl = sorted(dl)[n // 2]

    # Kurva prior dua-arah untuk pre-screening surrogate dalam SAMA-GA
    order_est = sorted(range(n), key=lambda i: est[i])
    bins = [0] * n
    for r, idx in enumerate(order_est):
        pct = r / max(1, n - 1)
        bins[idx] = 0 if pct < 0.25 else (1 if pct < 0.50 else (2 if pct < 0.75 else 3))
    prior_L = {
        "raw": est,
        "moderate": [est[i] * (0.40, 0.58, 0.78, 0.95)[bins[i]] for i in range(n)],
        "over_tail": [est[i] * (0.98, 1.18, 1.00, 0.72)[bins[i]] for i in range(n)],
        "under_tail": [est[i] * (0.88, 0.70, 1.12, 1.38)[bins[i]] for i in range(n)],
    }
    cur_L = est

    ord_edd = sorted(range(n), key=lambda i: (dl[i], -est[i]))
    ord_lpt = sorted(range(n), key=lambda i: (-est[i], dl[i]))
    ord_ram = sorted(range(n), key=lambda i: (len(elig[i]), dl[i], -est[i]))

    is_tight = (problem.budget / max(1, n)) <= 8.0
    pop_size = 20 if is_tight else 26
    base_off = 12 if is_tight else (24 if n < 800 else 36)

    seen: set[tuple] = set()
    pop: list[tuple[float, list[int], list[float], list[int]]] = []
    best_f = math.inf
    best_a: list[int] | None = None
    best_rp: list[int] | None = None

    def eval_pop_cands(cands: list[tuple[list[int], list[float]]]) -> list[tuple[float, list[int], list[float], list[int]]]:
        nonlocal best_f, best_a, best_rp
        uniq = []
        for a, p in cands:
            rp = compress_prio_ranks(a, p, m)
            k = (tuple(a), tuple(rp))
            if k not in seen:
                seen.add(k)
                uniq.append((a, p, rp))
        if not uniq or evaluate.remaining <= 0:
            return []
        uniq = uniq[: evaluate.remaining]
        res_list = evaluate([(a, rp) for a, _, rp in uniq])
        out = []
        for (a, p, rp), r in zip(uniq, res_list):
            if r.feasible and r.fitness is not None:
                a_cp, p_cp = list(a), list(p)
                out.append((r.fitness, a_cp, p_cp, rp))
                if r.fitness < best_f:
                    best_f, best_a, best_rp = r.fitness, a_cp, rp
        return out

    def _tournament() -> tuple[float, list[int], list[float], list[int]]:
        k = min(3, len(pop))
        picks = [pop[rng.randrange(len(pop))] for _ in range(k)]
        return min(picks, key=lambda x: x[0])

    def _crossover(p1_a, p1_p, p2_a, p2_p) -> tuple[list[int], list[float]]:
        r = rng.random()
        if r < 0.40:
            # Uniform crossover (100% RAM-feasible)
            ca, cp = [0] * n, [0.0] * n
            for i in range(n):
                if rng.random() < 0.5:
                    ca[i], cp[i] = p1_a[i], p1_p[i]
                else:
                    ca[i], cp[i] = p2_a[i], p2_p[i]
            return ca, cp
        if r < 0.72:
            # VM-Cluster crossover: pertahankan blok VM dari parent 1, sisanya dari parent 2
            keep_vms = {j for j in range(m) if rng.random() < 0.5}
            ca, cp = [0] * n, [0.0] * n
            for i in range(n):
                if p1_a[i] in keep_vms:
                    ca[i], cp[i] = p1_a[i], p1_p[i]
                else:
                    ca[i], cp[i] = p2_a[i], p2_p[i]
            return ca, cp
        # Cost/Deadline-guided crossover: task ketat ambil VM lebih cepat, longgar ambil VM lebih murah
        ca, cp = [0] * n, [0.0] * n
        for i in range(n):
            v1, v2 = p1_a[i], p2_a[i]
            if v1 == v2:
                ca[i], cp[i] = v1, (p1_p[i] if rng.random() < 0.5 else p2_p[i])
            elif dl[i] < med_dl:
                if problem.mips[v1] >= problem.mips[v2]:
                    ca[i], cp[i] = v1, dl[i]
                else:
                    ca[i], cp[i] = v2, dl[i]
            else:
                if cpmi[v1] <= cpmi[v2]:
                    ca[i], cp[i] = v1, dl[i]
                else:
                    ca[i], cp[i] = v2, dl[i]
        return ca, cp

    def _mutate(a: list[int], p: list[float], mut_scale: float) -> tuple[list[int], list[float]]:
        a_m, p_m = list(a), list(p)
        n_genes = max(1, int(round(rng.uniform(1.0, 2.5) * mut_scale)))
        for _ in range(n_genes):
            rm = rng.random()
            if rm < 0.45 and multi_elig:
                # Gene relocate mutation (RAM-feasible)
                i = rng.choice(multi_elig)
                u = a_m[i]
                v = rng.choice(elig[i])
                if v != u:
                    a_m[i] = v
                    if problem.deadline is not None:
                        p_m[i] = dl[i]
            elif rm < 0.72 and len(multi_elig) >= 2:
                # Cross-VM swap mutation
                i1 = rng.choice(multi_elig)
                i2 = rng.choice(multi_elig)
                u1, u2 = a_m[i1], a_m[i2]
                if u1 != u2 and (u2 in elig_sets[i1]) and (u1 in elig_sets[i2]):
                    a_m[i1], a_m[i2] = u2, u1
                    if problem.deadline is not None:
                        p_m[i1], p_m[i2] = dl[i1], dl[i2]
            elif problem.deadline is not None:
                # Intra-VM priority mutation (eject blocker / promote tight task)
                i = rng.randrange(n)
                vj = a_m[i]
                same = [idx for idx in range(n) if a_m[idx] == vj]
                if len(same) >= 2:
                    if rng.random() < 0.55:
                        max_p = max(p_m[idx] for idx in same)
                        i_blk = max(same, key=lambda idx: est[idx]) if rng.random() < 0.5 else i
                        p_m[i_blk] = max_p + 10.0
                    else:
                        min_p = min(p_m[idx] for idx in same)
                        i_urg = min(same, key=lambda idx: dl[idx]) if rng.random() < 0.5 else i
                        p_m[i_urg] = min_p - 10.0
        return a_m, p_m

    try:
        # 1. Bangun populasi awal beragam (classic list seeds + randomized greedy + cost_max anchor + MH)
        init_pool: list[tuple[list[int], list[float]]] = []
        a_minc = [0] * n
        ld_tmp = [0.0] * m
        for i in ord_edd:
            mc = min(cpmi[j] for j in elig[i])
            bt = [j for j in elig[i] if cpmi[j] <= mc * 1.001]
            pj = min(bt, key=lambda j: ld_tmp[j])
            a_minc[i] = pj
            ld_tmp[pj] += est[i] / (problem.mips[pj] * problem.pes[pj])
        init_pool.append((a_minc, dl))

        # 4 classic list-MCT chromosomes (LPT/EDD/RAM) for heavy-tail tight resilience (e.g., P-R-T)
        for ord_c in (ord_edd, ord_lpt, ord_ram):
            free_c = [[0.0] * problem.pes[j] for j in range(m)]
            a_c = [0] * n
            for i in ord_c:
                li = est[i]
                bj, bt_v, bk = elig[i][0], math.inf, 0
                for j in elig[i]:
                    fj = free_c[j]
                    k = 0 if len(fj) == 1 else (0 if fj[0] <= fj[1] else 1) if len(fj) == 2 else fj.index(min(fj))
                    t_v = fj[k] + li / problem.mips[j]
                    if t_v < bt_v:
                        bt_v, bj, bk = t_v, j, k
                free_c[bj][bk] = bt_v
                a_c[i] = bj
            init_pool.append((a_c, dl))
            if problem.deadline is not None:
                init_pool.append((a_c, build_moore_hodgson_prio(problem, a_c, est, 1.0)))

        orders = (ord_edd, ord_lpt, ord_ram)
        pkeys = ("raw", "moderate", "over_tail", "under_tail")
        for idx_p in range(pop_size * 2):
            ord_use = orders[idx_p % 3]
            noise = 0.0 if idx_p < 12 else rng.uniform(0.04, 0.22)
            ac = (0.55, 1.10, 1.80, 0.80)[idx_p % 4]
            asla = (0.55, 0.75, 1.65, 1.15)[idx_p % 4]
            L_use = prior_L[pkeys[idx_p % 4]]
            a0 = _randomized_greedy(problem, ord_use, L_use, elig, rng, noise, ac, asla)
            p0 = build_moore_hodgson_prio(problem, a0, L_use, 1.0) if (problem.deadline and idx_p % 3 != 2) else dl
            init_pool.append((a0, p0))

        # Pre-screen ke pop_size individu awal terbaik
        init_scored = [(FastSurrogate(problem, est, p, a).fitness, a, p) for a, p in init_pool]
        init_scored.sort(key=lambda x: x[0])
        pop = eval_pop_cands([(a, p) for _, a, p in init_scored[:pop_size]])
        pop.sort(key=lambda x: x[0])

        # Pilih prior surrogate terbaik berdasar populasi awal (0 FE)
        if len(pop) >= 6:
            best_pk, best_mae = "raw", 1e9
            for pk, Lp in prior_L.items():
                mae = sum(abs(FastSurrogate(problem, Lp, p, a, 1.0, 1.0).fitness - f) for f, a, p, _ in pop[:10]) / 10.0
                if mae < best_mae:
                    best_mae, best_pk = mae, pk
            cur_L = prior_L[best_pk]

        # 1 Lamarckian memetic polish penuh pada top-4 individu awal (memperkuat P-R-T & P-S-N!)
        if pop and has_time():
            mem0 = [
                _memetic_repair(problem, cur_L, a, p, elig, rng, n)
                for _, a, p, _ in pop[:4]
            ]
            pop.extend(eval_pop_cands(mem0))
            pop.sort(key=lambda x: x[0])
            pop = pop[:pop_size]

        # 2. Loop Evolusi SAMA-GA (Generasional + Surrogate Pre-Selection + Memetic Repair)
        gen = 0
        stall_gens = 0
        while evaluate.remaining > 0 and has_time() and len(pop) >= 2:
            gen += 1
            elapsed_w = max(0.05, time.monotonic() - t_wall0)
            rem_w = max(0.1, wall_safe - elapsed_w)
            off_k = base_off
            if evaluate.used > 100 and (evaluate.remaining / max(1.0, evaluate.used / elapsed_w)) > rem_w * 0.9:
                off_k = min(64, int(base_off * 1.8))
            off_k = max(4, min(off_k, evaluate.remaining))

            mut_scale = 1.0 if stall_gens < 5 else (1.8 if stall_gens < 10 else 2.8)
            pool_mult = 2
            raw_off: list[tuple[list[int], list[float]]] = []
            for _ in range(off_k * pool_mult):
                p1 = _tournament()
                p2 = _tournament()
                if rng.random() < 0.78:
                    ca, cp = _crossover(p1[1], p1[2], p2[1], p2[2])
                else:
                    ca, cp = list(p1[1]), list(p1[2])
                ca, cp = _mutate(ca, cp, mut_scale)
                raw_off.append((ca, cp))

            # Surrogate pre-selection (75% top surrogate + 25% direct diversity agar anti blind-spot!)
            n_direct = max(2, off_k // 4)
            n_surr = off_k - n_direct
            scored_off = [(FastSurrogate(problem, cur_L, p, a).fitness, a, p) for a, p in raw_off]
            scored_off.sort(key=lambda x: x[0])
            chosen = [(a, p) for _, a, p in scored_off[:n_surr]]
            for a, p in raw_off[:n_direct]:
                chosen.append((a, p))

            # Setiap 4 generasi: Lamarckian memetic repair pada top-2 keturunan terbaik (0 FE)
            if gen % 4 == 0 and chosen and has_time():
                rep_steps = min(n, 90 if n >= 700 else 140)
                for idx_r in range(min(2, len(chosen))):
                    chosen[idx_r] = _memetic_repair(problem, cur_L, chosen[idx_r][0], chosen[idx_r][1], elig, rng, rep_steps)

            prev_b = best_f
            new_ind = eval_pop_cands(chosen)
            if new_ind:
                pop.extend(new_ind)
                pop.sort(key=lambda x: x[0])
                # Deduplikasi elitist survivor selection
                next_pop = []
                seen_p = set()
                for ind in pop:
                    key_a = tuple(ind[1])
                    if key_a not in seen_p or len(next_pop) < 2:
                        seen_p.add(key_a)
                        next_pop.append(ind)
                    if len(next_pop) >= pop_size:
                        break
                pop = next_pop

            if best_f < prev_b:
                stall_gens = 0
            else:
                stall_gens += 1

            # Hyper-mutation diversity injection pada separuh bawah populasi bila stagnan
            if stall_gens >= 8 and len(pop) >= 4 and has_time():
                keep = max(2, pop_size // 2)
                inject = []
                for idx_i in range(min(6, evaluate.remaining)):
                    base_ind = pop[idx_i % keep]
                    ma, mp = _mutate(base_ind[1], base_ind[2], 4.0)
                    ma, mp = _memetic_repair(problem, cur_L, ma, mp, elig, rng, min(n, 100))
                    inject.append((ma, mp))
                res_inj = eval_pop_cands(inject)
                pop = sorted(pop[:keep] + res_inj, key=lambda x: x[0])[:pop_size]
                stall_gens = 0

    except BudgetExhausted:
        pass

    print(
        f"[SAMA-GA-C6] fe={evaluate.used}/{problem.budget} fit={best_f:.5g} "
        f"cpu={time.process_time()-t_cpu0:.2f}s wall={time.monotonic()-t_wall0:.2f}s",
        file=sys.stderr,
    )
    if best_a is None:
        a_fb = [elig[i][0] for i in range(n)]
        return a_fb, compress_prio_ranks(a_fb, dl, m)
    return best_a, (best_rp if best_rp is not None else compress_prio_ranks(best_a, dl, m))


if __name__ == "__main__":
    run(solve)
