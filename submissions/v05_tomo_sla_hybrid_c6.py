"""TomoSLA-Hybrid-C6 (v05) — Progress-Aware Oracle Tomography, gVisor Pacing & Zero-Q-Loss Compliance Hybrid.

Kelompok C-6 · PIC: Rayhan Agnan Kusuma (5027241102) · Kategori: Hybrid
Evolusi presisi dari `OP-CalHybrid-C6` (Submission #66: 85/100 · AB, unggul 7/9 hidden instance,
Q=86.1, E=82.9) yang memperbaiki seluruh 4 bottleneck empiris dari laporan PDF 14 halaman #66:

1. **Unified Effective Progress (`eff_prog = max(fe_frac, wall_frac, cpu_frac)`):**
   - Menjadwalkan milestone Oracle Tomography, sapuan Moore-Hodgson akhir (`92%`), dan Final
     Compliance Polish (`88%`) berdasarkan kemajuan efektif (FE maupun wall/CPU), sehingga
     instance besar gVisor (`H-G2`, `H-G3`, `H-R2`, `H-S3`) tetap menjalankan seluruh cascade
     Tomography dan pemolesan `Compliance K` meski wall-time lebih ketat dari budget FE.
2. **Early & Stronger gVisor Wall-Time Pacing (`_dynamic_batch_k`):**
   - Mengaktifkan pemantauan kecepatan `FE/s` sejak `used >= 220` atau `wall >= 4.0s` (bukan
     menunggu 12% budget = `2.400 FE`), serta menskalakan `batch_k` hingga `112` (dalam batas
     `max_batch = 256`) ketika proyeksi wall-time melebihi `wall_safe` — nol perubahan saat
     wall-time longgar, namun mendongkrak pemakaian FE di gVisor `n=600..1000`.
3. **Deterministic Phase 2 + Smart Tomography Backoff & Donor Retry:**
   - Menghapus crossover stokastik dari Phase 2 (menjaga kestabilan basin awal `H-S3` lintas
     seed) sambil mempertahankan Diverse-Elite VM-Cluster Crossover di Phase 3.
   - Menambahkan deteksi dini donor terlalu kecil (`n_ceil == 0` → langsung retry donor 96th-pct
     tanpa membuang Batch 2) dan backoff cerdas pada instance ber-DI rendah (menjaga `H-S1`
     tetap fokus pada Cost+SLA descent), serta chaining cepat (`cooldown = 2`) saat cascade
     berhasil agar konsistensi `S` pada GoCJ (`H-G1/G2/G3`) naik mendekati `100.0`.
4. **Zero-Q-Loss Hybrid Compliance Polish (`eff_prog >= 0.88`, Mendongkrak `K` di `H-S2`/`H-R1`):**
   - Menggabungkan sapuan prioritas paralel per-VM (50% batch) + relokasi task terlambat
     tersaring surrogate `sla_mult = 2.2` (50% batch) dengan aturan ketat `r.fitness <= best_f`
     (dijamin nol penurunan `Quality Q` sekaligus mengangkat `Compliance K` & `Q` saat 2+ task
     terselamatkan serentak oleh Combo Acceptance).
"""
from __future__ import annotations

import bisect
import math
import random
import sys
import time
from typing import Sequence

from soka_sdk import BudgetExhausted, run

LATE_TOLERANCE_S = 0.05


# ---------------------------------------------------------------------------
# Wire Compression: Per-VM Dense Integer Ranks (36-43% smaller JSON, 0 diff!)
# ---------------------------------------------------------------------------
def compress_prio_ranks(assign: Sequence[int], prio: Sequence[float], m: int) -> list[int]:
    """Konversi `prio` menjadi rank integer per-VM (0..k-1) dengan urutan (prio, id) identik."""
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


def update_ranks_for_vms(
    base_rp: Sequence[int],
    prio: Sequence[float],
    vm_tasks: list[list[int]],
    touched_vms: tuple[int, ...],
    added: dict[int, list[int]] | None = None,
    removed: dict[int, set[int]] | None = None,
) -> list[int]:
    """Perbarui rank integer HANYA pada 1-2 VM terdampak: O(n/m) alih-alih O(n log n)."""
    rp = list(base_rp)
    for j in touched_vms:
        rem = removed.get(j) if removed else None
        add = added.get(j) if added else None
        items = [(prio[idx], idx) for idx in vm_tasks[j] if (rem is None or idx not in rem)]
        if add:
            for idx in add:
                items.append((prio[idx], idx))
        if len(items) > 1:
            items.sort()
        for rank, (_, idx) in enumerate(items):
            rp[idx] = rank
    return rp


# ---------------------------------------------------------------------------
# Ultra-Fast Incremental Surrogate (O(1) Top-3 Extrema Cache + Single-Source)
# ---------------------------------------------------------------------------
class FastSurrogate:
    """Evaluator surrogate inkremental O(n/m) dengan cache top-3 extrema O(1)."""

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
        mk_s = sorted(((self.vm_mk[j], j) for j in range(m)), reverse=True)
        ld_s = sorted((self.vm_load[j], j) for j in range(m))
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

    def sla_metric(self) -> float:
        sla = ((self.tot_tard / self.n) / self.Mn + self.tot_late / self.n) if self.dl is not None else 0.0
        pen = 0.0
        if self.D and self.mk_top3[0][0] > self.D:
            pen += (self.mk_top3[0][0] - self.D) / self.D
        if self.Cmax and self.tot_cost > self.Cmax:
            pen += (self.tot_cost - self.Cmax) / self.Cmax
        return sla + self.lam * pen

    def eval_relocate(self, i: int, v: int) -> float:
        u = self.assign[i]
        if u == v:
            return self.fitness
        add_p = self.dl[i] if self.dl is not None else self.prio[i]
        _, ld_u, mk_u, c_u, fn_u, td_u, lt_u = self._calc_vm(u, self.vm_items[u], skip_id=i)
        _, ld_v, mk_v, c_v, fn_v, td_v, lt_v = self._calc_vm(v, self.vm_items[v], add_item=(add_p, i))
        max_mk, max_ld, min_ld = self._extrema_after_two(u, v, mk_u, mk_v, ld_u, ld_v)
        return self._compose(
            max_mk,
            max_ld,
            min_ld,
            self.tot_load - self.vm_load[u] - self.vm_load[v] + ld_u + ld_v,
            self.tot_cost - self.vm_cost[u] - self.vm_cost[v] + c_u + c_v,
            self.tot_fin - self.vm_fin_sum[u] - self.vm_fin_sum[v] + fn_u + fn_v,
            self.tot_tard - self.vm_tard[u] - self.vm_tard[v] + td_u + td_v,
            self.tot_late - self.vm_late[u] - self.vm_late[v] + lt_u + lt_v,
        )

    def eval_swap(self, i1: int, i2: int) -> float:
        u = self.assign[i1]
        v = self.assign[i2]
        if u == v:
            return self.fitness
        p1 = self.dl[i1] if self.dl is not None else self.prio[i1]
        p2 = self.dl[i2] if self.dl is not None else self.prio[i2]
        _, ld_u, mk_u, c_u, fn_u, td_u, lt_u = self._calc_vm(
            u, self.vm_items[u], skip_id=i1, add_item=(p2, i2)
        )
        _, ld_v, mk_v, c_v, fn_v, td_v, lt_v = self._calc_vm(
            v, self.vm_items[v], skip_id=i2, add_item=(p1, i1)
        )
        max_mk, max_ld, min_ld = self._extrema_after_two(u, v, mk_u, mk_v, ld_u, ld_v)
        return self._compose(
            max_mk,
            max_ld,
            min_ld,
            self.tot_load - self.vm_load[u] - self.vm_load[v] + ld_u + ld_v,
            self.tot_cost - self.vm_cost[u] - self.vm_cost[v] + c_u + c_v,
            self.tot_fin - self.vm_fin_sum[u] - self.vm_fin_sum[v] + fn_u + fn_v,
            self.tot_tard - self.vm_tard[u] - self.vm_tard[v] + td_u + td_v,
            self.tot_late - self.vm_late[u] - self.vm_late[v] + lt_u + lt_v,
        )

    def eval_move_sla(self, mtype: int, data: tuple) -> float:
        if mtype == 0:
            i, v = data
            u = self.assign[i]
            if u == v:
                return self.sla_metric()
            p_i = self.dl[i] if self.dl is not None else self.prio[i]
            _, _, mk_u, c_u, _, td_u, lt_u = self._calc_vm(u, self.vm_items[u], skip_id=i)
            _, _, mk_v, c_v, _, td_v, lt_v = self._calc_vm(v, self.vm_items[v], add_item=(p_i, i))
            tot_tard = self.tot_tard - self.vm_tard[u] - self.vm_tard[v] + td_u + td_v
            tot_late = self.tot_late - self.vm_late[u] - self.vm_late[v] + lt_u + lt_v
            tot_cost = self.tot_cost - self.vm_cost[u] - self.vm_cost[v] + c_u + c_v
            max_mk, _, _ = self._extrema_after_two(u, v, mk_u, mk_v, 0.0, 0.0)
        elif mtype == 1:
            i1, i2 = data
            u, v = self.assign[i1], self.assign[i2]
            if u == v:
                return self.sla_metric()
            p1 = self.dl[i1] if self.dl is not None else self.prio[i1]
            p2 = self.dl[i2] if self.dl is not None else self.prio[i2]
            _, _, mk_u, c_u, _, td_u, lt_u = self._calc_vm(u, self.vm_items[u], skip_id=i1, add_item=(p2, i2))
            _, _, mk_v, c_v, _, td_v, lt_v = self._calc_vm(v, self.vm_items[v], skip_id=i2, add_item=(p1, i1))
            tot_tard = self.tot_tard - self.vm_tard[u] - self.vm_tard[v] + td_u + td_v
            tot_late = self.tot_late - self.vm_late[u] - self.vm_late[v] + lt_u + lt_v
            tot_cost = self.tot_cost - self.vm_cost[u] - self.vm_cost[v] + c_u + c_v
            max_mk, _, _ = self._extrema_after_two(u, v, mk_u, mk_v, 0.0, 0.0)
        elif mtype == 2:
            i, new_p = data
            u = self.assign[i]
            _, _, mk_u, _, _, td_u, lt_u = self._calc_vm(u, self.vm_items[u], skip_id=i, add_item=(new_p, i))
            tot_tard = self.tot_tard - self.vm_tard[u] + td_u
            tot_late = self.tot_late - self.vm_late[u] + lt_u
            tot_cost = self.tot_cost
            max_mk, _, _ = self._extrema_after_two(u, u, mk_u, mk_u, 0.0, 0.0)
        elif mtype == 3:
            i1, i2 = data
            u = self.assign[i1]
            p1, p2 = self.prio[i1], self.prio[i2]
            new_items = sorted(
                ((p2 if idx == i1 else (p1 if idx == i2 else pk)), idx) for pk, idx in self.vm_items[u]
            )
            _, _, mk_u, _, _, td_u, lt_u = self._calc_vm(u, new_items)
            tot_tard = self.tot_tard - self.vm_tard[u] + td_u
            tot_late = self.tot_late - self.vm_late[u] + lt_u
            tot_cost = self.tot_cost
            max_mk, _, _ = self._extrema_after_two(u, u, mk_u, mk_u, 0.0, 0.0)
        elif mtype == 4:
            u, pmap = data
            new_items = sorted((pmap.get(idx, pk), idx) for pk, idx in self.vm_items[u])
            _, _, mk_u, _, _, td_u, lt_u = self._calc_vm(u, new_items)
            tot_tard = self.tot_tard - self.vm_tard[u] + td_u
            tot_late = self.tot_late - self.vm_late[u] + lt_u
            tot_cost = self.tot_cost
            max_mk, _, _ = self._extrema_after_two(u, u, mk_u, mk_u, 0.0, 0.0)
        else:
            return self.sla_metric()

        sla = ((tot_tard / self.n) / self.Mn + tot_late / self.n) if self.dl is not None else 0.0
        pen = 0.0
        if self.D and max_mk > self.D:
            pen += (max_mk - self.D) / self.D
        if self.Cmax and tot_cost > self.Cmax:
            pen += (tot_cost - self.Cmax) / self.Cmax
        return sla + self.lam * pen

    def best_relocate_for_task(self, i: int, cand_vms: Sequence[int]) -> tuple[int, float]:
        """Pindai semua VM eligible untuk task `i` dengan HANYA 1 evaluasi VM asal `u`!"""
        u = self.assign[i]
        _, ld_u, mk_u, c_u, fn_u, td_u, lt_u = self._calc_vm(u, self.vm_items[u], skip_id=i)
        base_load = self.tot_load - self.vm_load[u] + ld_u
        base_cost = self.tot_cost - self.vm_cost[u] + c_u
        base_fin = self.tot_fin - self.vm_fin_sum[u] + fn_u
        base_tard = self.tot_tard - self.vm_tard[u] + td_u
        base_late = self.tot_late - self.vm_late[u] + lt_u
        add_item = (self.dl[i] if self.dl is not None else self.prio[i], i)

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

    def _commit_two_vms(self, u: int, v: int) -> float:
        b_u, ld_u, mk_u, c_u, fn_u, td_u, lt_u = self._calc_vm(u, self.vm_items[u])
        if u == v:
            self.tot_load += ld_u - self.vm_load[u]
            self.tot_cost += c_u - self.vm_cost[u]
            self.tot_fin += fn_u - self.vm_fin_sum[u]
            self.tot_tard += td_u - self.vm_tard[u]
            self.tot_late += lt_u - self.vm_late[u]
            self.vm_busy[u], self.vm_load[u], self.vm_mk[u], self.vm_cost[u] = b_u, ld_u, mk_u, c_u
            self.vm_fin_sum[u], self.vm_tard[u], self.vm_late[u] = fn_u, td_u, lt_u
        else:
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

    def apply_relocate(self, i: int, v: int) -> float:
        u = self.assign[i]
        if u == v:
            return self.fitness
        pos_u = bisect.bisect_left(self.vm_items[u], (self.prio[i], i))
        self.vm_items[u].pop(pos_u)
        if self.dl is not None:
            self.prio[i] = self.dl[i]
        bisect.insort(self.vm_items[v], (self.prio[i], i))
        self.assign[i] = v
        return self._commit_two_vms(u, v)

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


# ---------------------------------------------------------------------------
# Deadline-Anchored Moore-Hodgson (Global & Single-VM) + SPT-EDD
# ---------------------------------------------------------------------------
def moore_hodgson_for_vm(
    tasks: list[int], dl: Sequence[float], L: Sequence[float], mips_j: float, pe_j: int, margin: float = 1.0
) -> dict[int, float]:
    if not tasks:
        return {}
    if len(tasks) == 1:
        return {tasks[0]: float(dl[tasks[0]])}
    ordered = sorted(tasks, key=lambda i: (dl[i], L[i], i))
    on_time: list[int] = []
    ejected: list[int] = []
    if pe_j == 1:
        t = 0.0
        for i in ordered:
            et = L[i] / mips_j
            on_time.append(i)
            t += et
            if t > dl[i] * margin + LATE_TOLERANCE_S:
                wp = max(range(len(on_time)), key=lambda k: L[on_time[k]])
                rem = on_time.pop(wp)
                t -= L[rem] / mips_j
                ejected.append(rem)
        ejected.sort(key=lambda i: (L[i] / mips_j, dl[i]))
    else:
        free = [0.0] * pe_j
        for i in ordered:
            et = L[i] / mips_j
            k = free.index(min(free))
            if free[k] + et <= dl[i] * margin + LATE_TOLERANCE_S:
                free[k] += et
                on_time.append(i)
            else:
                cand_ot = on_time + [i]
                wp = max(range(len(cand_ot)), key=lambda idx: L[cand_ot[idx]])
                rem = cand_ot.pop(wp)
                f_test = [0.0] * pe_j
                ok = True
                for tid in cand_ot:
                    ck = f_test.index(min(f_test))
                    f_test[ck] += L[tid] / mips_j
                    if f_test[ck] > dl[tid] * margin + LATE_TOLERANCE_S:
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
    res: dict[int, float] = {}
    for idx in on_time:
        res[idx] = float(dl[idx])
    for rk, idx in enumerate(ejected):
        res[idx] = shift_base + float(rk) * 10.0 + float(dl[idx]) * 1e-4
    return res


def build_moore_hodgson_prio(
    problem, assign: Sequence[int], eff_length: Sequence[float], deadline_margin: float = 1.0
) -> list[float]:
    n, m = problem.n, problem.m
    if problem.deadline is None:
        return [float(i) for i in range(n)]
    dl = problem.deadline
    by_vm: list[list[int]] = [[] for _ in range(m)]
    for i, j in enumerate(assign):
        by_vm[j].append(i)
    prio = [0.0] * n
    for j in range(m):
        if by_vm[j]:
            pmap = moore_hodgson_for_vm(by_vm[j], dl, eff_length, problem.mips[j], problem.pes[j], deadline_margin)
            for idx, val in pmap.items():
                prio[idx] = val
    return prio


def build_spt_edd_prio(problem, assign: Sequence[int], eff_length: Sequence[float], w_len: float = 0.5) -> list[float]:
    if problem.deadline is None:
        return [float(i) for i in range(problem.n)]
    dl, mips = problem.deadline, problem.mips
    return [float(dl[i]) + w_len * (eff_length[i] / mips[assign[i]]) for i in range(problem.n)]


# ---------------------------------------------------------------------------
# Multi-Bin Length Priors (Full v01 + Two-Way) & Conservative 0-FE Calibration
# ---------------------------------------------------------------------------
def build_length_priors(problem) -> tuple[dict[str, list[float]], list[int]]:
    est = [float(x) for x in problem.est_length]
    n = problem.n
    order = sorted(range(n), key=lambda i: est[i])
    bins = [0] * n
    rank_pct = [0.0] * n
    denom = max(1, n - 1)
    for r, idx in enumerate(order):
        pct = r / denom
        rank_pct[idx] = pct
        bins[idx] = 0 if pct < 0.25 else (1 if pct < 0.50 else (2 if pct < 0.75 else 3))

    curves = {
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
        "over_tail": (0.98, 1.18, 1.00, 0.72),
        "under_tail": (0.88, 0.70, 1.12, 1.38),
    }
    priors = {k: [est[i] * c[bins[i]] for i in range(n)] for k, c in curves.items()}
    priors["smooth_mild"] = [est[i] * (0.50 + 0.50 * rank_pct[i]) for i in range(n)]
    return priors, bins


def calibrate_prior_from_archive(
    problem,
    priors: dict[str, list[float]],
    archive: list[tuple[float, list[int], list[float]]],
    max_time_s: float = 0.14,
) -> str:
    if len(archive) < 6:
        return "raw"
    t0 = time.perf_counter()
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
    y_ord = sorted(range(n_s), key=lambda i: y_true[i])
    yr = [0.0] * n_s
    for r, idx in enumerate(y_ord):
        yr[idx] = float(r)
    my = sum(yr) / n_s
    vy = sum((x - my) ** 2 for x in yr)
    if vy < 1e-9:
        return "raw"

    best_k, best_sc = "raw", -1e9
    raw_sc = -1e9
    for k, Lp in priors.items():
        if time.perf_counter() - t0 > max_time_s:
            break
        yp = [FastSurrogate(problem, Lp, p, a).fitness for _, a, p in samples]
        p_ord = sorted(range(n_s), key=lambda i: yp[i])
        pr = [0.0] * n_s
        for r, idx in enumerate(p_ord):
            pr[idx] = float(r)
        mp = sum(pr) / n_s
        vp = sum((x - mp) ** 2 for x in pr)
        rho = (sum((pr[i] - mp) * (yr[i] - my) for i in range(n_s)) / math.sqrt(vp * vy)) if vp > 1e-9 else 0.0
        mae = sum(abs(yp[i] - y_true[i]) for i in range(n_s)) / n_s
        sc = rho - 0.35 * mae
        if k == "raw":
            raw_sc = sc
        if sc > best_sc:
            best_sc, best_k = sc, k
    # Konservatif: tinggalkan `raw` HANYA jika prior lain unggul bermakna (+0.08)
    if best_k != "raw" and best_sc < raw_sc + 0.08:
        return "raw"
    return best_k


# ---------------------------------------------------------------------------
# Full Constructive Portfolio (100% v01 Diversity + Two-Way Bonus Priors)
# ---------------------------------------------------------------------------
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


def build_initial_pool(
    problem, priors: dict[str, list[float]], elig: list[list[int]]
) -> list[tuple[str, list[int], list[float], str]]:
    """Portofolio konstruktif penuh (mempertahankan 100% keragaman v01 + over_tail/under_tail)."""
    n, m = problem.n, problem.m
    dl = list(problem.deadline) if problem.deadline is not None else [float(i) for i in range(n)]
    est = [float(x) for x in problem.est_length]
    L_raw = priors["raw"]
    max_mips = [max(problem.mips[j] for j in elig[i]) for i in range(n)]
    mean_mips = sum(problem.mips) / max(1, m)

    ord_edd = sorted(range(n), key=lambda i: (dl[i], -est[i]))
    ord_lpt = sorted(range(n), key=lambda i: (-est[i], dl[i]))
    ord_spt = sorted(range(n), key=lambda i: (est[i], dl[i]))
    ord_lst = sorted(range(n), key=lambda i: (dl[i] - est[i] / max_mips[i], dl[i]))
    ord_ram_edd = sorted(range(n), key=lambda i: (len(elig[i]), dl[i], -est[i]))
    ord_ram_lpt = sorted(range(n), key=lambda i: (len(elig[i]), -est[i], dl[i]))
    ord_urg = sorted(range(n), key=lambda i: (dl[i] / (est[i] / mean_mips + 1.0), dl[i]))

    w = problem.weights
    wM, wC, wI, wS = float(w["makespan"]), float(w["cost"]), float(w["imbalance"]), float(w.get("sla", 0.30))
    profiles = [
        ("bal", wM * 1.4, wM * 0.25, wC * 2.2, wI * 1.5, wS * 1.6),
        ("cost", wM * 1.0, wM * 0.15, wC * 4.2, wI * 1.3, wS * 1.5),
        ("cost_hi", wM * 0.8, wM * 0.10, wC * 6.5, wI * 1.2, wS * 1.4),
        ("sla_cost", wM * 1.2, wM * 0.22, wC * 3.2, wI * 1.5, wS * 3.8),
        ("sla", wM * 1.2, wM * 0.30, wC * 1.5, wI * 1.2, wS * 5.2),
        ("mk_bal", wM * 2.0, wM * 0.40, wC * 1.4, wI * 2.5, wS * 1.8),
    ]

    raw_pool: list[tuple[str, list[int], list[float], str]] = []
    # 0. Jangkar zero-penalty untuk instance dengan cost_max sangat ketat
    cpmi = [problem.rate[j] / problem.mips[j] for j in range(m)]
    a_minc = [0] * n
    ld_tmp = [0.0] * m
    for i in ord_edd:
        mc = min(cpmi[j] for j in elig[i])
        bt = [j for j in elig[i] if cpmi[j] <= mc * 1.001]
        pj = min(bt, key=lambda j: ld_tmp[j])
        a_minc[i] = pj
        ld_tmp[pj] += L_raw[i] / (problem.mips[pj] * problem.pes[pj])
    raw_pool.append(("min_cost_ram", a_minc, dl, "raw"))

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

    # Prior shrinkage penuh v01 (DENGAN dl DAN mh!) + over_tail / under_tail
    for pkey in ("mild", "moderate", "strong", "heavy_tail", "u050", "u035", "over_tail", "under_tail"):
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
        scored.append((0.60 * f_own + 0.40 * f_raw, name, a, p, pkey))
    scored.sort(key=lambda x: x[0])

    selected: list[tuple[str, list[int], list[float], str]] = []
    used_keys: set[tuple] = set()

    def _add(item):
        _, name, a, p, pkey = item
        k = (tuple(a), tuple(compress_prio_ranks(a, p, m)))
        if k not in used_keys:
            used_keys.add(k)
            selected.append((name, a, p, pkey))

    # Jamin 4 wakil terbaik untuk raw & shrinkage v01 + 2 wakil untuk over_tail/under_tail (total <= 34 FE)
    for pkey, quota in (
        ("raw", 4),
        ("mild", 4),
        ("moderate", 4),
        ("strong", 4),
        ("heavy_tail", 4),
        ("u050", 4),
        ("u035", 4),
        ("over_tail", 2),
        ("under_tail", 2),
    ):
        cnt = 0
        for item in scored:
            if item[4] == pkey:
                _add(item)
                cnt += 1
                if cnt >= quota:
                    break
    for item in scored:
        if len(selected) >= 34:
            break
        _add(item)
    return selected


# ---------------------------------------------------------------------------
# Fast Deterministic Polish + Memetic Crossover + ILS Ruin-and-Recreate
# ---------------------------------------------------------------------------
def _fast_polish(
    problem,
    L: Sequence[float],
    a_init: Sequence[int],
    p_init: Sequence[float],
    elig: list[list[int]],
    max_passes: int,
    deadline_cpu: float,
    deadline_wall: float,
    sla_mult: float = 1.0,
) -> list[tuple[list[int], list[float]]]:
    fs = FastSurrogate(problem, L, p_init, a_init, sla_mult=sla_mult)
    snaps: list[tuple[list[int], list[float]]] = []
    for p_idx in range(max_passes):
        if time.process_time() >= deadline_cpu or time.monotonic() >= deadline_wall:
            break
        improved = False
        late_set = set(fs.late_tasks())
        hot_vms = set(sorted(range(fs.m), key=lambda j: fs.vm_mk[j], reverse=True)[: max(2, fs.m // 5)])
        if fs.Cmax and fs.tot_cost > fs.Cmax:
            order = sorted(range(fs.n), key=lambda i: -(fs.L[i] * fs.rate[fs.assign[i]] / fs.mips[fs.assign[i]]))
        else:
            order = sorted(
                range(fs.n),
                key=lambda i: (
                    0 if i in late_set else (1 if fs.assign[i] in hot_vms else 2),
                    -(fs.L[i] * fs.rate[fs.assign[i]] / fs.mips[fs.assign[i]]),
                ),
            )
        moves = 0
        for i in order:
            if (moves & 31) == 0 and (time.process_time() >= deadline_cpu or time.monotonic() >= deadline_wall):
                break
            if len(elig[i]) <= 1:
                continue
            best_v, _ = fs.best_relocate_for_task(i, elig[i])
            if best_v != fs.assign[i]:
                fs.apply_relocate(i, best_v)
                improved = True
                moves += 1
                if p_idx == 0 and moves in (18, 50):
                    snaps.append((list(fs.assign), list(fs.prio)))
        if problem.deadline is not None and time.process_time() < deadline_cpu:
            mh_p = build_moore_hodgson_prio(problem, fs.assign, L, 1.0)
            fs_mh = FastSurrogate(problem, L, mh_p, fs.assign, sla_mult=sla_mult)
            if fs_mh.fitness < fs.fitness - 1e-10:
                fs = fs_mh
                improved = True
        if improved:
            snaps.append((list(fs.assign), list(fs.prio)))
        else:
            break
    return snaps


def _memetic_vm_crossover(
    problem,
    L: Sequence[float],
    p1_a: Sequence[int],
    p2_a: Sequence[int],
    dl: Sequence[float],
    elig: list[list[int]],
    multi_elig: list[int],
    rng,
    sla_mult: float,
    repair_limit: int = 160,
) -> tuple[list[int], list[float]]:
    """VM-Cluster Crossover antar dua elite berbeda + Lamarckian Memetic Repair (0 FE -> 1 FE)."""
    n, m = problem.n, problem.m
    keep_vms = {j for j in range(m) if rng.random() < 0.55}
    xa = [p1_a[i] if (p1_a[i] in keep_vms) else p2_a[i] for i in range(n)]
    xp = build_moore_hodgson_prio(problem, xa, L, 1.0) if problem.deadline is not None else list(dl)
    fs_x = FastSurrogate(problem, L, xp, xa, sla_mult=sla_mult)

    # Prioritaskan task terlambat & VM panas, lalu acak hingga repair_limit
    late_s = set(fs_x.late_tasks())
    hot_v = set(sorted(range(m), key=lambda j: fs_x.vm_mk[j], reverse=True)[: max(2, m // 4)])
    prio_tasks = [i for i in multi_elig if (i in late_s or fs_x.assign[i] in hot_v)]
    rest_tasks = [i for i in multi_elig if i not in late_s and fs_x.assign[i] not in hot_v]
    rng.shuffle(prio_tasks)
    rng.shuffle(rest_tasks)
    focus = (prio_tasks + rest_tasks)[: min(len(multi_elig), repair_limit)]

    for i in focus:
        bv, _ = fs_x.best_relocate_for_task(i, elig[i])
        if bv != fs_x.assign[i]:
            fs_x.apply_relocate(i, bv)

    out_p = list(fs_x.prio)
    if problem.deadline is not None:
        mh_p = build_moore_hodgson_prio(problem, fs_x.assign, L, 1.0)
        if FastSurrogate(problem, L, mh_p, fs_x.assign, sla_mult=sla_mult).fitness < fs_x.fitness:
            out_p = mh_p
    return list(fs_x.assign), out_p


def _ils_ruin_recreate(
    problem,
    L: Sequence[float],
    base_a: Sequence[int],
    base_p: Sequence[float],
    elig: list[list[int]],
    rng,
    sla_mult: float,
    ruin_k: int,
) -> tuple[list[int], list[float]]:
    fs = FastSurrogate(problem, L, base_p, base_a, sla_mult=sla_mult)
    m = fs.m
    hot_vms = sorted(range(m), key=lambda j: fs.vm_mk[j], reverse=True)[: max(2, m // 4)]
    cand_tasks: list[int] = list(fs.late_tasks())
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
            best_v, _ = fs.best_relocate_for_task(i, elig[i])
            if best_v != fs.assign[i]:
                fs.apply_relocate(i, best_v)
                changed = True
        if not changed:
            break

    out_p = list(fs.prio)
    if problem.deadline is not None:
        mh_p = build_moore_hodgson_prio(problem, fs.assign, L, 1.0)
        if FastSurrogate(problem, L, mh_p, fs.assign, sla_mult=sla_mult).fitness < fs.fitness:
            out_p = mh_p
    return list(fs.assign), out_p


# ---------------------------------------------------------------------------
# Main Champion Hybrid Solver
# ---------------------------------------------------------------------------
def solve(problem, evaluate, rng):
    t_cpu0 = time.process_time()
    t_wall0 = time.monotonic()
    cpu_safe = 0.82 * problem.cpu_limit_s
    wall_safe = 0.94 * problem.time_limit_s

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

    cpmi = [problem.rate[j] / problem.mips[j] for j in range(m)]
    tier_map: dict[tuple[float, int, float], list[int]] = {}
    for j in range(m):
        tk = (float(problem.mips[j]), int(problem.pes[j]), float(problem.rate[j]))
        tier_map.setdefault(tk, []).append(j)
    tier_list = sorted(tier_map.values(), key=lambda vms: cpmi[vms[0]])
    vm_tier = [0] * m
    for tidx, vms_t in enumerate(tier_list):
        for j in vms_t:
            vm_tier[j] = tidx

    vm_by_cost = sorted(range(m), key=lambda j: cpmi[j])
    cheap_vms = set(vm_by_cost[: max(2, m // 2)])
    expensive_vms = set(vm_by_cost[max(1, m // 2):])
    vm_by_speed = sorted(range(m), key=lambda j: (problem.mips[j], problem.pes[j]), reverse=True)
    fast_vms = vm_by_speed[: max(2, m // 3)]

    seen: set[tuple] = set()
    archive: list[tuple[float, list[int], list[float]]] = []
    # Diverse elite archive (Hamming distance >= n//25 antar elite agar crossover selalu bermakna!)
    elites: list[tuple[float, list[int], list[float]]] = []
    min_hamming = max(8, n // 25)
    best_f = math.inf
    best_a: list[int] | None = None
    best_p: list[float] | None = None
    best_rp: list[int] | None = None
    active_prior_key = "raw"

    def _record_elite(fit: float, a: list[int], p: list[float]) -> None:
        if len(elites) >= 5 and fit >= elites[-1][0]:
            return
        for idx, (ef, ea, _) in enumerate(elites):
            diff = sum(1 for x, y in zip(a, ea) if x != y)
            if diff < min_hamming:
                if fit < ef:
                    elites[idx] = (fit, list(a), list(p))
                    elites.sort(key=lambda x: x[0])
                return
        elites.append((fit, list(a), list(p)))
        elites.sort(key=lambda x: x[0])
        if len(elites) > 5:
            elites.pop()

    def eval_batch(
        cands: list[tuple[list[int], list[float], str]],
    ) -> list[tuple[float, list[int], list[float], str]]:
        nonlocal best_f, best_a, best_p, best_rp
        uniq = []
        for a, p, tag in cands:
            rp = compress_prio_ranks(a, p, m)
            k = (tuple(a), tuple(rp))
            if k not in seen:
                seen.add(k)
                uniq.append((a, p, rp, tag))
        if not uniq or evaluate.remaining <= 0:
            return []
        uniq = uniq[: evaluate.remaining]
        res_list = evaluate([(a, rp) for a, _, rp, _ in uniq])
        out = []
        for (a, p, rp, tag), r in zip(uniq, res_list):
            if r.feasible and r.fitness is not None:
                a_cp, p_cp = list(a), list(p)
                if len(archive) < 300:
                    archive.append((r.fitness, a_cp, p_cp))
                _record_elite(r.fitness, a_cp, p_cp)
                out.append((r.fitness, a_cp, p_cp, tag))
                if r.fitness < best_f:
                    best_f = r.fitness
                    best_a = a_cp
                    best_p = p_cp
                    best_rp = rp
        return out

    warm_f = math.inf
    warm_fe = 0

    try:
        # ==================================================================
        # TAHAP 1: Portofolio Konstruktif Penuh + Kalibrasi 0-FE
        # ==================================================================
        pool = build_initial_pool(problem, priors, elig)
        p1_res = eval_batch([(a, p, f"{nm}|{pk}") for nm, a, p, pk in pool])
        if p1_res:
            p1_res.sort(key=lambda x: x[0])
            active_prior_key = p1_res[0][3].split("|")[-1]
        cal_pk = calibrate_prior_from_archive(problem, priors, archive)
        if cal_pk in priors:
            active_prior_key = cal_pk

        # ==================================================================
        # TAHAP 2: Multi-Priority Sweep + Fast 3-Pass Polish + Elite Crossover
        # ==================================================================
        if best_a is not None and best_p is not None and has_time(0.24):
            if problem.deadline is not None:
                p_tests: list[tuple[list[int], list[float], str]] = [(best_a, dl, "p_edd")]
                for pk_t in (active_prior_key, "raw", "moderate"):
                    Lp_t = priors[pk_t]
                    for mg in (0.85, 1.00, 1.15):
                        p_tests.append((best_a, build_moore_hodgson_prio(problem, best_a, Lp_t, mg), f"p_mh|{pk_t}"))
                    p_tests.append((best_a, build_spt_edd_prio(problem, best_a, Lp_t, 0.5), f"p_spt|{pk_t}"))
                eval_batch(p_tests)

            pol_cands: list[tuple[list[int], list[float], str]] = []
            pol_specs = [
                (active_prior_key, 1.00),
                (active_prior_key, 1.55),
                ("raw", 1.00),
                ("raw", 1.55),
            ]
            if active_prior_key != "moderate":
                pol_specs.append(("moderate", 1.25))

            base_a2, base_p2 = list(best_a), list(best_p)
            d_cpu2 = t_cpu0 + cpu_safe * 0.24
            d_wall2 = t_wall0 + wall_safe * 0.16
            for pk, sm in pol_specs:
                if time.process_time() >= d_cpu2 or time.monotonic() >= d_wall2:
                    break
                snaps = _fast_polish(problem, priors[pk], base_a2, base_p2, elig, 3, d_cpu2, d_wall2, sm)
                for sn_a, sn_p in snaps:
                    pol_cands.append((sn_a, sn_p, f"pol|{pk}"))
                    if problem.deadline is not None:
                        pol_cands.append((sn_a, dl, f"pol_edd|{pk}"))

            # Bonus 2 FE: VM-Cluster Crossover + Memetic Repair 100% DETERMINISTIK (seed tetap 42)
            # -> meraih lonjakan +1.5..2.0 Q pada SDSC/SYN tanpa menambah varians antar-seed (S=100)!
            if len(elites) >= 2 and time.process_time() < d_cpu2 and time.monotonic() < d_wall2:
                det_rng = random.Random(42)
                xa1, xp1 = _memetic_vm_crossover(
                    problem, priors[active_prior_key], elites[0][1], elites[1][1], dl, elig, multi_elig, det_rng, 1.25
                )
                pol_cands.append((xa1, xp1, "xover_p2"))
                xa2, xp2 = _memetic_vm_crossover(
                    problem, L_raw, elites[0][1], elites[1][1], dl, elig, multi_elig, det_rng, 1.45
                )
                pol_cands.append((xa2, xp2, "xover_p2_raw"))

            if pol_cands:
                eval_batch(pol_cands)

            active_prior_key = calibrate_prior_from_archive(problem, priors, archive)

        warm_f = best_f
        warm_fe = evaluate.used

        # ==================================================================
        # TAHAP 3: 67% Calibrated Surrogate-Screened + 33% Direct-Oracle
        # ==================================================================
        if best_a is not None and best_p is not None and multi_elig and evaluate.remaining > 0:
            is_tight = (problem.budget / max(1, n)) <= 8.0
            if n >= 900:
                base_pool = 40 if is_tight else 32
                base_batch = 10 if is_tight else 20
            else:
                base_pool = 54 if is_tight else 42
                base_batch = 8 if is_tight else 16

            heavy_tasks = sorted(multi_elig, key=lambda i: L_raw[i], reverse=True)
            tight_dl_tasks = sorted(multi_elig, key=lambda i: dl[i])

            uniq_modes: list[tuple[str, float]] = []
            for md in (
                (active_prior_key, 1.25),
                (active_prior_key, 1.65),
                ("raw", 1.25),
                ("moderate", 1.40),
                ("over_tail", 1.30),
                ("under_tail", 1.45),
                ("u050", 1.35),
                ("u035", 1.35),
                ("heavy_tail", 1.25),
            ):
                if md not in uniq_modes:
                    uniq_modes.append(md)

            mode_idx = 0
            cur_pk, cur_sm = uniq_modes[0]
            fs_cur = FastSurrogate(problem, priors[cur_pk], best_p, best_a, sla_mult=cur_sm)
            best_sla_est = fs_cur.sla_metric()
            tie_eps = 0.25 / max(1, n)

            def _build_vm_tasks(a_vec: Sequence[int]) -> list[list[int]]:
                vt = [[] for _ in range(m)]
                for idx, v in enumerate(a_vec):
                    vt[v].append(idx)
                return vt

            vm_tasks = _build_vm_tasks(best_a)
            if best_rp is None:
                best_rp = compress_prio_ranks(best_a, best_p, m)

            vm_prio_score = [0.0] * m
            confirmed_blockers: list[int] = []
            blocker_set: set[int] = set()
            tomo_hot_vms: list[int] = []
            tomo_cold_vms: list[int] = []
            tomo_ttl = 0
            tomo_runs = 0
            tomo_cooldown = 0
            tomo_consec_miss = 0
            tomo_total_hits = 0
            max_tomo_runs = 5 if is_tight else 14
            tomo_milestones = [0.18, 0.36, 0.56, 0.76] if is_tight else [0.08, 0.20, 0.36, 0.54, 0.72, 0.85]
            next_tomo_ms = 0
            final_mh_done = False
            final_sla_mode = False
            max_elig_cnt = max(len(elig[i]) for i in range(n))
            dl_loose_cut = sorted(dl)[int(0.75 * n)] if problem.deadline is not None else -1.0
            t_p3_wall0 = time.monotonic()
            fe_p3_start = evaluate.used

            stall = 0
            iter_no = 0
            heavy_ptr = 0
            all_ptr = 0
            prio_ptr = 0
            ils_cooldown = 0
            burst_count = 0

            def _sync_incumbent() -> None:
                nonlocal fs_cur, best_sla_est, vm_tasks, best_rp
                vm_tasks = _build_vm_tasks(best_a)
                best_rp = compress_prio_ranks(best_a, best_p, m)
                fs_cur = FastSurrogate(problem, priors[cur_pk], best_p, best_a, sla_mult=cur_sm)
                best_sla_est = fs_cur.sla_metric()

            def _run_tomography_shave() -> tuple[bool, int]:
                """Exact-Slack Batched Tail-Add-Probe + Simultaneous Multi-VM Ceiling Shave (2 IPC batches!)."""
                nonlocal best_f, best_a, best_p, best_rp, tomo_hot_vms, tomo_cold_vms, tomo_ttl, tomo_runs
                if evaluate.remaining < m + 16 or not has_time(0.92):
                    return False, 0
                tomo_runs += 1
                # Pilih donor ber-deadline sangat longgar dari VM dingin/menengah agar tidak mengganggu plafon Mmax!
                ld_ord = sorted(range(m), key=lambda j: fs_cur.vm_load[j])
                cold_half = set(ld_ord[: max(2, m // 2)])
                cands_d = [i for i in range(n) if len(elig[i]) >= max_elig_cnt - 1 and best_a[i] in cold_half]
                if not cands_d:
                    cands_d = [i for i in range(n) if len(elig[i]) >= max_elig_cnt - 1]
                if not cands_d:
                    return False, 0
                if problem.deadline is not None:
                    loose = [i for i in cands_d if dl[i] >= dl_loose_cut]
                    if loose:
                        cands_d = loose
                cands_d.sort(key=lambda i: L_raw[i])
                pct = (0.90, 0.83, 0.95, 0.78, 0.88, 0.93, 0.81)[(tomo_runs - 1) % 7]
                donor = cands_d[min(len(cands_d) - 1, int(len(cands_d) * pct))]
                u_d = best_a[donor]
                prev_f_t = best_f
                base_a_t = list(best_a)
                base_p_t = list(best_p)
                base_rp_t = list(best_rp)

                # BATCH 1 (m-1 FE dalam 1 panggilan IPC!): sisipkan donor di EKOR (rank 1000000 -> nol SLA kolateral!)
                probe_vms = [j for j in elig[donor] if j != u_d]
                probe_sols = []
                for j in probe_vms:
                    ta = list(base_a_t)
                    ta[donor] = j
                    tp_r = list(base_rp_t)
                    tp_r[donor] = 1000000
                    probe_sols.append((ta, tp_r))
                if not probe_sols or evaluate.remaining < len(probe_sols):
                    return False, 0
                res_p = evaluate(probe_sols)

                wM_t = fs_cur.wM
                wC_t = fs_cur.wC
                wI_t = fs_cur.wI
                Mn_t = fs_cur.Mn
                Cn_t = fs_cur.Cn
                L_don = L_raw[donor]
                cpmi_ud = problem.rate[u_d] / problem.mips[u_d]

                df_adj: dict[int, float] = {}
                g_ratio: dict[int, float] = {}
                direct_hit = False
                for j, (ta, _), rr in zip(probe_vms, probe_sols, res_p):
                    if not (rr.feasible and rr.fitness is not None):
                        continue
                    rf = rr.fitness
                    dc = wC_t * (L_don * (problem.rate[j] / problem.mips[j] - cpmi_ud)) / Cn_t
                    df_adj[j] = (rf - prev_f_t) - dc
                    dt_j = L_don / problem.mips[j]
                    unit_j = max(1e-6, (wM_t + wI_t / problem.pes[j]) * dt_j / Mn_t)
                    g_ratio[j] = df_adj[j] / unit_j
                    if rf < best_f:
                        best_f = rf
                        best_a = list(ta)
                        best_p = list(base_p_t)
                        best_p[donor] = (max(base_p_t) + 10.0) if problem.deadline is None else dl[donor]
                        best_rp = compress_prio_ranks(best_a, best_p, m)
                        _record_elite(best_f, best_a, best_p)
                        direct_hit = True

                if len(df_adj) < 4:
                    return direct_hit, 0

                # Baseline subtraction & Exact-Slack Reconstruction (skala detik seragam untuk 1-PE & 2-PE!)
                adj_vals = sorted(df_adj.values())
                b_cold = adj_vals[max(0, len(adj_vals) // 5)]
                exc_f = {j: max(0.0, df_adj[j] - b_cold) for j in df_adj}

                n_ceil = sum(1 for j in df_adj if exc_f[j] > 0.0005)
                if n_ceil == 0:
                    # Donor terlalu kecil (L_true << est) -> jangan buang Batch 2, biarkan retry dengan donor lebih besar!
                    return direct_hit, 0

                g_pos = [
                    exc_f[j] / max(1e-6, (wM_t + wI_t / problem.pes[j]) * (L_don / problem.mips[j]) / Mn_t)
                    for j in df_adj
                    if exc_f[j] > 0.0004
                ]
                alpha_hat = max(0.40, min(1.85, max(g_pos))) if g_pos else 1.0

                slack_hat: dict[int, float] = {}
                for j in df_adj:
                    dt_true = alpha_hat * L_don / problem.mips[j]
                    if exc_f[j] <= 0.0005:
                        slack_hat[j] = dt_true + 1000.0 + fs_cur.vm_load[j] * 0.01
                    else:
                        unit_sec = max(1e-9, (wM_t + wI_t / problem.pes[j]) / Mn_t)
                        slack_hat[j] = dt_true - exc_f[j] / unit_sec
                slack_hat[u_d] = 1e6

                hot_by_slack = sorted(range(m), key=lambda j: slack_hat.get(j, 1e6))
                hot_by_grad = sorted(range(m), key=lambda j: g_ratio.get(j, -1e6), reverse=True)
                cold_ranked = sorted(
                    range(m),
                    key=lambda j: (
                        0 if exc_f.get(j, 0.0) <= 0.0005 else 1,
                        exc_f.get(j, 0.0) * 8.0 + fs_cur.vm_load[j] / Mn_t,
                    ),
                )

                tomo_hot_vms = hot_by_slack[: max(3, min(m // 3, max(n_ceil, 4)))]
                hot_top_set = set(tomo_hot_vms)
                tomo_cold_vms = [j for j in cold_ranked if j not in hot_top_set][: max(4, m // 3)]
                tomo_ttl = 30

                if direct_hit:
                    _sync_incumbent()
                    base_a_t = list(best_a)
                    base_p_t = list(best_p)

                raw_ks = [
                    2, 3, 4, 6, 8, 10, 12, 16, 20, 24, 28, 32,
                    n_ceil - 2, n_ceil, n_ceil + 2, n_ceil + 5, int(m * 0.65),
                ]
                k_cands = sorted(set(min(m - 2, max(2, k)) for k in raw_ks if 2 <= k <= m - 2))
                if len(k_cands) > 11:
                    picks = [
                        2, 4, 6, 8, 12,
                        max(2, n_ceil - 2), n_ceil, min(m - 2, n_ceil + 2), min(m - 2, n_ceil + 5),
                        max(2, m // 2), min(m - 2, int(m * 0.65)),
                    ]
                    k_cands = sorted(set(k for k in picks if 2 <= k <= m - 2))[:11]

                def _build_shave_cand(hot_ord: list[int], k_sh: int, mode: int, apply_mh: bool):
                    hot_set = hot_ord[:k_sh]
                    hs = set(hot_set)
                    colds = [j for j in cold_ranked if j not in hs]
                    if not colds:
                        return None
                    ta = list(base_a_t)
                    tp = list(base_p_t)
                    add_ld = {v: 0.0 for v in colds}
                    touched_dst: set[int] = set()
                    moved = 0
                    for u in hot_set:
                        vt = [t for t in vm_tasks[u] if len(elig[t]) > 1]
                        if not vt:
                            continue
                        if mode == 0:
                            vt.sort(key=lambda t: (-(dl[t] if problem.deadline is not None else 0.0), L_raw[t]))
                            half = vt[: max(1, (len(vt) * 2) // 3)]
                            half.sort(key=lambda t: L_raw[t])
                            t_pick = half[len(half) // 3]
                        elif mode == 1:
                            vt.sort(key=lambda t: L_raw[t])
                            t_pick = vt[len(vt) // 2]
                        else:
                            vt.sort(key=lambda t: L_raw[t])
                            t_pick = vt[max(0, len(vt) // 4)]
                        elig_c = [v for v in colds if v in elig_sets[t_pick]]
                        if not elig_c:
                            continue
                        cw = 0.55 if mode == 2 else 0.25
                        dst = min(
                            elig_c,
                            key=lambda v: (
                                (fs_cur.vm_load[v] + add_ld[v] + L_raw[t_pick] / (problem.mips[v] * problem.pes[v])) / Mn_t
                                + cw * wC_t * (L_raw[t_pick] * (problem.rate[v] / problem.mips[v] - problem.rate[u] / problem.mips[u])) / Cn_t
                            ),
                        )
                        ta[t_pick] = dst
                        if problem.deadline is not None:
                            tp[t_pick] = dl[t_pick]
                        add_ld[dst] += L_raw[t_pick] / (problem.mips[dst] * problem.pes[dst])
                        touched_dst.add(dst)
                        moved += 1
                    if moved < 2:
                        return None
                    if apply_mh and problem.deadline is not None and touched_dst:
                        by_dst: dict[int, list[int]] = {j: [] for j in touched_dst}
                        for tid, vj in enumerate(ta):
                            if vj in by_dst:
                                by_dst[vj].append(tid)
                        Lp_cur = priors[cur_pk]
                        for vj, vlist in by_dst.items():
                            if len(vlist) >= 2:
                                pmap = moore_hodgson_for_vm(vlist, dl, Lp_cur, problem.mips[vj], problem.pes[vj], 1.0)
                                for tid, pv in pmap.items():
                                    tp[tid] = pv
                    return ta, tp

                macro_cands: list[tuple[list[int], list[float], str]] = []
                for k_sh in k_cands:
                    for mode in (0, 1):
                        c_res = _build_shave_cand(hot_by_slack, k_sh, mode, apply_mh=(mode == 0))
                        if c_res is not None:
                            macro_cands.append((c_res[0], c_res[1], f"tomo_{k_sh}_{mode}"))
                for k_b in sorted(set([min(m - 2, max(2, k)) for k in (4, 8, 12, n_ceil, min(m - 2, n_ceil + 4))]))[:5]:
                    c_c = _build_shave_cand(hot_by_slack, k_b, 2, apply_mh=True)
                    if c_c is not None:
                        macro_cands.append((c_c[0], c_c[1], f"tomo_c_{k_b}"))
                    c_g = _build_shave_cand(hot_by_grad, k_b, 0, apply_mh=True)
                    if c_g is not None:
                        macro_cands.append((c_g[0], c_g[1], f"tomo_g_{k_b}"))

                if macro_cands and evaluate.remaining > 0:
                    eval_batch(macro_cands)

                return (best_f < prev_f_t), n_ceil

            def _dynamic_batch_k() -> tuple[int, int]:
                """Perbesar batch_k HANYA berdasarkan kecepatan RIIL Phase 3 (bebas distorsi Phase 1+2!)."""
                elapsed_w = max(0.05, time.monotonic() - t_wall0)
                rem_w = max(0.1, wall_safe - elapsed_w)
                rem_fe = evaluate.remaining
                bk = base_batch
                ps = base_pool
                p3_fe = evaluate.used - fe_p3_start
                p3_w = time.monotonic() - t_p3_wall0
                # Ukur kecepatan murni Phase 3 setelah minimal 260 FE & 3.0 detik di Phase 3!
                if p3_fe >= 260 and p3_w >= 3.0:
                    rate = p3_fe / p3_w
                    proj_w = rem_fe / max(1.0, rate)
                    if proj_w > rem_w * 2.20:
                        bk = min(104, int(base_batch * 4.2))
                        ps = max(bk + 12, int(bk * 1.45))
                    elif proj_w > rem_w * 1.60:
                        bk = min(80, int(base_batch * 3.0))
                        ps = max(bk + 12, int(bk * 1.65))
                    elif proj_w > rem_w * 1.22:
                        bk = min(52, int(base_batch * 2.1))
                        ps = max(bk * 2, int(base_pool * 0.85))
                    elif proj_w > rem_w * 1.06:
                        bk = min(32, int(base_batch * 1.4))
                return max(4, min(bk, rem_fe)), ps

            while evaluate.remaining > 0 and has_time(1.0):
                iter_no += 1
                fe_frac = evaluate.used / max(1, problem.budget)
                wall_frac = (time.monotonic() - t_wall0) / max(0.1, wall_safe)
                cpu_frac = (time.process_time() - t_cpu0) / max(0.1, cpu_safe)
                eff_prog = max(fe_frac, wall_frac, cpu_frac)
                target_k, cur_pool_sz = _dynamic_batch_k()

                if (iter_no & 15) == 0:
                    for j in range(m):
                        vm_prio_score[j] *= 0.85
                if tomo_ttl > 0:
                    tomo_ttl -= 1
                if tomo_cooldown > 0:
                    tomo_cooldown -= 1

                # Terobosan Utama: Progress-Aware Exact-Slack Batched Oracle Tomography!
                # Selalu jalankan milestone di semua seed agar konsistensi S -> 100.0 (H-G1/G2/G3 & P-R-N!);
                # hanya tunda jika surrogate DI sudah sangat rata (< 0.13) dan sudah 2x miss (H-S1)!
                hit_milestone = (next_tomo_ms < len(tomo_milestones)) and (eff_prog >= tomo_milestones[next_tomo_ms])
                cur_surr_di = (
                    (fs_cur.ld_top3[0][0] - fs_cur.ld_bot3[0][0]) / (fs_cur.tot_load / m)
                    if fs_cur.tot_load > 1e-9
                    else 0.0
                )
                skip_flat_sdsc = (tomo_total_hits == 0 and tomo_consec_miss >= 2 and cur_surr_di < 0.13)
                if (
                    (hit_milestone or (stall >= 4 and tomo_cooldown <= 0 and 0.08 <= eff_prog <= 0.88))
                    and not skip_flat_sdsc
                    and tomo_runs < max_tomo_runs
                    and evaluate.remaining >= m + 28
                    and has_time(0.90)
                ):
                    if hit_milestone:
                        next_tomo_ms += 1
                    hit_tomo, n_ceil_t = _run_tomography_shave()
                    if hit_tomo:
                        stall = 0
                        tomo_consec_miss = 0
                        tomo_total_hits += 1
                        tomo_cooldown = 2
                        _sync_incumbent()
                        continue
                    if n_ceil_t == 0:
                        tomo_cooldown = 4
                    else:
                        tomo_consec_miss += 1
                        tomo_cooldown = (12 if is_tight else 20) * min(3, tomo_consec_miss)
                elif hit_milestone:
                    next_tomo_ms += 1

                # Aktifkan mode Compliance Boost pada 8% kemajuan terakhir:
                # WAJIB pakai prior non-shrinkage (`raw`/`under_tail`/`over_tail`/`flat_hi`), BUKAN `u035`/`u050`
                # agar surrogate benar-benar melihat task terlambat riil (krusial di H-S2, H-R1, P-S-N, P-R-T!)
                if not final_sla_mode and eff_prog >= 0.92 and problem.deadline is not None:
                    final_sla_mode = True
                    if cur_pk not in ("raw", "under_tail", "over_tail", "flat_hi"):
                        cur_pk = active_prior_key if active_prior_key in ("raw", "under_tail", "over_tail", "flat_hi") else "raw"
                    cur_sm = max(cur_sm, 1.9)
                    _sync_incumbent()

                # Sapuan Moore-Hodgson akhir + Late-Task Rescue lintas prior `raw` & `under_tail` (9 FE @ eff_prog >= 0.94)
                if (
                    not final_mh_done
                    and eff_prog >= 0.94
                    and problem.deadline is not None
                    and evaluate.remaining >= 9
                    and has_time(0.96)
                ):
                    final_mh_done = True
                    L_sla_ref = L_raw
                    mh_end: list[tuple[list[int], list[float], str]] = [
                        (list(best_a), build_moore_hodgson_prio(problem, best_a, L_sla_ref, mg), "mh_end")
                        for mg in (0.85, 0.95, 1.00, 1.12)
                    ]
                    mh_end.append((list(best_a), build_moore_hodgson_prio(problem, best_a, priors["under_tail"], 1.0), "mh_ut"))
                    # Kandidat Late-Task Rescue pada L_raw & under_tail (SDSC heavy-tail!)
                    for tag_r, L_use in (("raw", L_raw), ("ut", priors["under_tail"])):
                        fs_r = FastSurrogate(problem, L_use, best_p, best_a, sla_mult=2.8)
                        lt_r = fs_r.late_tasks()
                        if lt_r:
                            mv_r = 0
                            for tid in lt_r[:40]:
                                if len(elig[tid]) <= 1:
                                    continue
                                bv, _ = fs_r.best_relocate_for_task(tid, elig[tid])
                                if bv != fs_r.assign[tid]:
                                    fs_r.apply_relocate(tid, bv)
                                    mv_r += 1
                                    if mv_r in (6, 16):
                                        rp_mh = build_moore_hodgson_prio(problem, fs_r.assign, L_use, 1.0)
                                        mh_end.append((list(fs_r.assign), rp_mh, f"sla_{tag_r}_{mv_r}"))
                            if mv_r > 0 and mv_r not in (6, 16):
                                rp_mh = build_moore_hodgson_prio(problem, fs_r.assign, L_use, 1.0)
                                mh_end.append((list(fs_r.assign), rp_mh, f"sla_{tag_r}_{mv_r}"))
                    prev_b_e = best_f
                    base_sla_raw = FastSurrogate(problem, L_raw, best_p, best_a).sla_metric()
                    mh_res = eval_batch(mh_end)
                    if best_f < prev_b_e:
                        _sync_incumbent()
                    elif mh_res:
                        # Zero-Q-loss tie (mf == best_f) atau Pareto-rubric trade-off terukur pada L_raw!
                        best_pareto = None
                        best_p_gain = 0.0
                        for mf, ma, mp, _ in mh_res:
                            df_p = mf - best_f
                            if df_p <= 0.0018:
                                fs_m = FastSurrogate(problem, L_raw, mp, ma)
                                dsla = base_sla_raw - fs_m.sla_metric()
                                if df_p <= 0.0 and dsla > tie_eps:
                                    gain = dsla * 10.0
                                elif df_p > 0.0 and dsla >= max(0.010, df_p * 6.5):
                                    gain = dsla - df_p * 5.0
                                else:
                                    gain = -1.0
                                if gain > best_p_gain:
                                    best_p_gain = gain
                                    best_pareto = (mf, ma, mp)
                        if best_pareto is not None:
                            best_f, best_a, best_p = best_pareto
                            best_rp = compress_prio_ranks(best_a, best_p, m)
                            _sync_incumbent()

                # Saat stall: ILS Ruin-and-Recreate + Diverse-Elite Memetic Crossover + MH Refresh
                if stall >= 7 and ils_cooldown <= 0 and has_time(0.92):
                    burst_count += 1
                    burst: list[tuple[list[int], list[float], str]] = []
                    if problem.deadline is not None:
                        for mg in (0.86, 1.00, 1.14):
                            burst.append(
                                (list(best_a), build_moore_hodgson_prio(problem, best_a, priors[cur_pk], mg), "mh_ref")
                            )
                    ruin_k = max(3, min(8, n // 50))
                    a_ils, p_ils = _ils_ruin_recreate(
                        problem, priors[cur_pk], best_a, best_p, elig, rng, cur_sm, ruin_k
                    )
                    burst.append((a_ils, p_ils, "ils"))

                    # Diverse-Elite VM-Cluster Crossover + Lamarckian Memetic Repair (1 FE!)
                    if len(elites) >= 2:
                        partner = elites[1 + (burst_count % (len(elites) - 1))][1]
                        xa, xp = _memetic_vm_crossover(
                            problem, priors[cur_pk], best_a, partner, dl, elig, multi_elig, rng, cur_sm
                        )
                        burst.append((xa, xp, "xover_mem"))

                    prev_b = best_f
                    eval_batch(burst)
                    ils_cooldown = 8
                    if best_f < prev_b:
                        stall = 0
                        _sync_incumbent()
                        continue
                    mode_idx = (mode_idx + 1) % len(uniq_modes)
                    cur_pk, cur_sm = uniq_modes[mode_idx]
                    _sync_incumbent()
                    stall = 0
                elif ils_cooldown > 0:
                    ils_cooldown -= 1

                # ~67% Surrogate-Screened + ~33% Direct-Oracle + Final 7% Progress Hybrid Compliance Polish
                in_final_sla = (eff_prog >= 0.93) and (problem.deadline is not None) and (iter_no % 2 == 0)
                if is_tight:
                    use_direct = in_final_sla or (iter_no % 4 == 0) or (stall >= 4)
                else:
                    use_direct = in_final_sla or (iter_no % 3 == 0) or (stall >= 3)

                mk_order = sorted(range(m), key=lambda j: fs_cur.vm_mk[j], reverse=True)
                ld_order = sorted(range(m), key=lambda j: fs_cur.vm_load[j], reverse=True)
                if tomo_ttl > 0 and tomo_hot_vms and tomo_cold_vms and (iter_no % 2 == 0):
                    hot_vms = tomo_hot_vms
                    cold_vms = tomo_cold_vms
                else:
                    hot_vms = mk_order[: max(2, m // 4)]
                    cold_vms = mk_order[-max(2, m // 3):]
                di_hot = ld_order[: max(2, m // 6)]
                di_cold = ld_order[-max(2, m // 6):]
                late_list = fs_cur.late_tasks()
                hot_tasks = [i for j in hot_vms for i in vm_tasks[j] if len(elig[i]) > 1]
                di_hot_tasks = [i for j in di_hot for i in vm_tasks[j] if len(elig[i]) > 1]
                exp_tasks = [i for j in expensive_vms for i in vm_tasks[j] if len(elig[i]) > 1]
                tier_lightest = [min(vms_t, key=lambda j: fs_cur.vm_load[j]) for vms_t in tier_list]

                base_a_s = list(best_a)
                base_p_s = list(best_p)
                base_rp_s = list(best_rp)
                prev_best = best_f

                cand_items: list[tuple[list[int], list[float], list[int], tuple]] = []
                used_desc: set[tuple] = set()

                def _push_move(mtype: int, data: tuple) -> bool:
                    desc = (mtype, data) if mtype != 4 else (4, data[0])
                    if desc in used_desc:
                        return False
                    used_desc.add(desc)
                    if mtype == 0:
                        i, v = data
                        u = base_a_s[i]
                        a_n = list(base_a_s)
                        a_n[i] = v
                        if problem.deadline is not None and base_p_s[i] != dl[i]:
                            p_n = list(base_p_s)
                            p_n[i] = dl[i]
                        else:
                            p_n = base_p_s
                        rp_n = update_ranks_for_vms(
                            base_rp_s, p_n, vm_tasks, (u, v), added={v: [i]}, removed={u: {i}}
                        )
                        cand_items.append((a_n, p_n, rp_n, (0, (i, v))))
                    elif mtype == 1:
                        i1, i2 = data
                        u, v = base_a_s[i1], base_a_s[i2]
                        a_n = list(base_a_s)
                        a_n[i1], a_n[i2] = v, u
                        if problem.deadline is not None and (base_p_s[i1] != dl[i1] or base_p_s[i2] != dl[i2]):
                            p_n = list(base_p_s)
                            p_n[i1] = dl[i1]
                            p_n[i2] = dl[i2]
                        else:
                            p_n = base_p_s
                        rp_n = update_ranks_for_vms(
                            base_rp_s,
                            p_n,
                            vm_tasks,
                            (u, v),
                            added={u: [i2], v: [i1]},
                            removed={u: {i1}, v: {i2}},
                        )
                        cand_items.append((a_n, p_n, rp_n, (1, (i1, i2))))
                    elif mtype == 2:
                        i, new_p = data
                        u = base_a_s[i]
                        p_n = list(base_p_s)
                        p_n[i] = new_p
                        rp_n = update_ranks_for_vms(base_rp_s, p_n, vm_tasks, (u,))
                        cand_items.append((base_a_s, p_n, rp_n, (2, (i, new_p))))
                    elif mtype == 3:
                        i1, i2 = data
                        u = base_a_s[i1]
                        p_n = list(base_p_s)
                        p_n[i1], p_n[i2] = p_n[i2], p_n[i1]
                        rp_n = update_ranks_for_vms(base_rp_s, p_n, vm_tasks, (u,))
                        cand_items.append((base_a_s, p_n, rp_n, (3, (i1, i2))))
                    elif mtype == 4:
                        vj, pmap = data
                        p_n = list(base_p_s)
                        for tid, pv in pmap.items():
                            p_n[tid] = pv
                        rp_n = update_ranks_for_vms(base_rp_s, p_n, vm_tasks, (vj,))
                        cand_items.append((base_a_s, p_n, rp_n, (4, (vj, pmap))))
                    return True

                if in_final_sla:
                    # Final 12% Progress Hybrid Compliance Polish (Zero-Q-Loss: r.fitness <= best_f!)
                    # Bagian A (~55% batch): Parallel Intra-VM Priority Sweep (1 move/VM -> Combo merges ALL!)
                    prio_quota = max(2, (target_k * 55) // 100)
                    vm_prio_ord = sorted(
                        range(m),
                        key=lambda j: (vm_prio_score[j] + fs_cur.vm_late[j] * 0.8 + (0.25 if problem.pes[j] == 1 else 0.0)),
                        reverse=True,
                    )
                    for step in range(m):
                        if len(cand_items) >= prio_quota:
                            break
                        vj = vm_prio_ord[(prio_ptr + step) % m]
                        vt = vm_tasks[vj]
                        if len(vt) < 2:
                            continue
                        vt_s = sorted(vt, key=lambda idx: (base_p_s[idx], idx))
                        sr = rng.random()
                        if sr < 0.45:
                            front = vt_s[: max(1, (len(vt_s) * 3) // 4)]
                            top3 = sorted(front, key=lambda idx: L_raw[idx], reverse=True)[:3]
                            i_blk = rng.choice(top3) if rng.random() < 0.6 else rng.choice(front)
                            if i_blk != vt_s[-1]:
                                _push_move(2, (i_blk, base_p_s[vt_s[-1]] + 10.0))
                        elif sr < 0.78:
                            back = vt_s[len(vt_s) // 2:]
                            i_bk = min(back, key=lambda idx: dl[idx]) if rng.random() < 0.6 else rng.choice(back)
                            tpos = rng.randrange(0, max(1, len(vt_s) // 2))
                            new_p = (base_p_s[vt_s[0]] - 10.0) if tpos == 0 else (
                                0.5 * (base_p_s[vt_s[tpos - 1]] + base_p_s[vt_s[tpos]])
                            )
                            if new_p < base_p_s[i_bk]:
                                _push_move(2, (i_bk, new_p))
                        else:
                            mg = rng.choice((0.76, 0.86, 0.94, 1.12, 1.22))
                            pmap = moore_hodgson_for_vm(vt, dl, priors[cur_pk], problem.mips[vj], problem.pes[vj], mg)
                            if any(abs(pmap[idx] - base_p_s[idx]) > 1e-3 for idx in vt):
                                _push_move(4, (vj, pmap))
                    prio_ptr = (prio_ptr + max(1, prio_quota // 2)) % m

                    # Bagian B (~45% batch): Surrogate-Screened Late-Task Rescue Relocate (sla_mult=2.2)
                    # untuk mendongkrak Compliance K di H-S2 / H-R1 / H-G3 tanpa menurunkan Q!
                    rescue_cands: list[tuple[float, int, int]] = []
                    src_late = list(late_list) if late_list else tight_dl_tasks[: max(12, n // 10)]
                    if confirmed_blockers:
                        src_late = confirmed_blockers[-16:] + src_late
                    for _ in range(min(36, max(16, target_k * 2))):
                        i = rng.choice(src_late)
                        if len(elig[i]) <= 1:
                            continue
                        u = fs_cur.assign[i]
                        c_v = [v for v in fast_vms if v != u and v in elig_sets[i]]
                        if not c_v:
                            c_v = [v for v in cold_vms if v != u and v in elig_sets[i]]
                        v = rng.choice(c_v) if c_v else rng.choice(elig[i])
                        if v != u:
                            f_s = fs_cur.eval_relocate(i, v)
                            s_s = fs_cur.eval_move_sla(0, (i, v))
                            rescue_cands.append((f_s + 0.45 * (s_s - best_sla_est), i, v))
                    rescue_cands.sort(key=lambda x: x[0])
                    for _, ti, tv in rescue_cands:
                        if _push_move(0, (ti, tv)) and len(cand_items) >= target_k:
                            break

                elif use_direct:
                    # Komposisi terbukti v01 + Per-VM Moore-Hodgson (mtype 4) + confirmed_blockers!
                    tries = 0
                    while len(cand_items) < target_k and tries < target_k * 8:
                        tries += 1
                        r = rng.random()
                        if r < 0.26:
                            # 1. Tier-Shift sistematis (26%)
                            if rng.random() < 0.65:
                                i = heavy_tasks[heavy_ptr % len(heavy_tasks)]
                                heavy_ptr += 1
                            else:
                                i = multi_elig[all_ptr % len(multi_elig)]
                                all_ptr += 1
                            u = base_a_s[i]
                            ot = [t for t in range(len(tier_list)) if t != vm_tier[u]]
                            if ot and rng.random() < 0.75:
                                v = tier_lightest[rng.choice(ot)]
                                if v not in elig_sets[i]:
                                    v = rng.choice(elig[i])
                            else:
                                v = rng.choice(elig[i])
                            if v != u:
                                _push_move(0, (i, v))
                        elif r < 0.50 and problem.deadline is not None:
                            # 2. Intra-VM Priority Rescue + Per-VM Moore-Hodgson (24%)
                            vj = prio_ptr % m
                            prio_ptr += 1
                            vt = vm_tasks[vj]
                            if len(vt) < 2:
                                continue
                            vt_s = sorted(vt, key=lambda idx: (base_p_s[idx], idx))
                            sr = rng.random()
                            if sr < 0.42:
                                front = vt_s[: max(1, (len(vt_s) * 2) // 3)]
                                i_long = max(front, key=lambda idx: L_raw[idx]) if rng.random() < 0.6 else rng.choice(front)
                                if i_long != vt_s[-1]:
                                    _push_move(2, (i_long, base_p_s[vt_s[-1]] + 10.0))
                            elif sr < 0.70:
                                back = vt_s[len(vt_s) // 2:]
                                i_bk = min(back, key=lambda idx: dl[idx]) if rng.random() < 0.6 else rng.choice(back)
                                tpos = rng.randrange(0, max(1, len(vt_s) // 2))
                                new_p = (base_p_s[vt_s[0]] - 10.0) if tpos == 0 else (
                                    0.5 * (base_p_s[vt_s[tpos - 1]] + base_p_s[vt_s[tpos]])
                                )
                                if new_p < base_p_s[i_bk]:
                                    _push_move(2, (i_bk, new_p))
                            elif sr < 0.85:
                                mg = rng.choice((0.76, 0.86, 1.14, 1.24))
                                pmap = moore_hodgson_for_vm(vt, dl, priors[cur_pk], problem.mips[vj], problem.pes[vj], mg)
                                if any(abs(pmap[idx] - base_p_s[idx]) > 1e-3 for idx in vt):
                                    _push_move(4, (vj, pmap))
                            else:
                                p1 = rng.randrange(len(vt_s))
                                p2 = rng.randrange(len(vt_s))
                                if p1 != p2:
                                    i1, i2 = vt_s[p1], vt_s[p2]
                                    if base_p_s[i1] != base_p_s[i2]:
                                        _push_move(3, (i1, i2) if i1 < i2 else (i2, i1))
                        elif r < 0.72:
                            # 3. Cross-VM Swap (22%)
                            i1 = rng.choice(hot_tasks if (hot_tasks and rng.random() < 0.45) else multi_elig)
                            i2 = rng.choice(multi_elig)
                            u1, u2 = base_a_s[i1], base_a_s[i2]
                            if u1 != u2 and (u2 in elig_sets[i1]) and (u1 in elig_sets[i2]):
                                _push_move(1, (i1, i2) if i1 < i2 else (i2, i1))
                        elif r < 0.88 and exp_tasks:
                            # 4. Cost Downgrade (16%)
                            i = rng.choice(exp_tasks)
                            u = base_a_s[i]
                            c_v = [v for v in elig[i] if v in cheap_vms and v != u]
                            v = rng.choice(c_v) if c_v else rng.choice(elig[i])
                            if v != u:
                                _push_move(0, (i, v))
                        else:
                            # 5. Blocker & Tight-Deadline Rescue (12%)
                            if confirmed_blockers and rng.random() < 0.40:
                                i = rng.choice(confirmed_blockers[-20:])
                            else:
                                i = tight_dl_tasks[rng.randrange(max(1, len(tight_dl_tasks) // 2))]
                            if len(elig[i]) <= 1:
                                continue
                            u = base_a_s[i]
                            c_v = [v for v in fast_vms if v != u and v in elig_sets[i]]
                            if not c_v:
                                c_v = [v for v in cold_vms if v != u and v in elig_sets[i]]
                            v = rng.choice(c_v) if c_v else rng.choice(elig[i])
                            if v != u:
                                _push_move(0, (i, v))
                else:
                    # Surrogate-Screened Pool (termasuk DI-Balancer tersaring 0-FE!)
                    scored_moves: list[tuple[float, int, tuple]] = []
                    for _ in range(cur_pool_sz):
                        r = rng.random()
                        if r < 0.24 and hot_tasks:
                            i = rng.choice(hot_tasks)
                            u = fs_cur.assign[i]
                            if rng.random() < 0.65:
                                c_v = [v for v in cold_vms if v != u and v in elig_sets[i]]
                                v = rng.choice(c_v) if c_v else rng.choice(elig[i])
                            else:
                                v = rng.choice(elig[i])
                            if v != u:
                                scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))
                        elif r < 0.36 and di_hot_tasks:
                            # DI-Balancer tersaring 0-FE (hanya lulus ke Oracle bila surrogate membaik!)
                            i = rng.choice(di_hot_tasks)
                            u = fs_cur.assign[i]
                            c_v = [v for v in di_cold if v != u and v in elig_sets[i]]
                            v = rng.choice(c_v) if c_v else rng.choice(elig[i])
                            if v != u:
                                scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))
                        elif r < 0.58 and late_list:
                            i = rng.choice(late_list)
                            if len(elig[i]) > 1:
                                u = fs_cur.assign[i]
                                c_v = [v for v in fast_vms if v != u and v in elig_sets[i]]
                                if not c_v:
                                    c_v = [v for v in cold_vms if v != u and v in elig_sets[i]]
                                v = rng.choice(c_v) if c_v else rng.choice(elig[i])
                                if v != u:
                                    scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))
                        elif r < 0.76 and exp_tasks:
                            i = rng.choice(exp_tasks)
                            u = fs_cur.assign[i]
                            c_v = [v for v in elig[i] if v in cheap_vms and v != u]
                            v = rng.choice(c_v) if c_v else rng.choice(elig[i])
                            if v != u:
                                scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))
                        elif r < 0.91:
                            i1 = rng.choice(hot_tasks if (hot_tasks and rng.random() < 0.5) else multi_elig)
                            i2 = rng.choice(multi_elig)
                            u1, u2 = fs_cur.assign[i1], fs_cur.assign[i2]
                            if u1 != u2 and (u2 in elig_sets[i1]) and (u1 in elig_sets[i2]):
                                scored_moves.append((fs_cur.eval_swap(i1, i2), 1, (i1, i2) if i1 < i2 else (i2, i1)))
                        else:
                            i = rng.choice(multi_elig)
                            u = fs_cur.assign[i]
                            v = rng.choice(elig[i])
                            if v != u:
                                scored_moves.append((fs_cur.eval_relocate(i, v), 0, (i, v)))

                    scored_moves.sort(key=lambda x: x[0])
                    for _, mt, dt in scored_moves:
                        if _push_move(mt, dt) and len(cand_items) >= target_k:
                            break

                if not cand_items:
                    stall += 1
                    continue

                uniq_items = []
                for a, p, rp, desc in cand_items:
                    k = (tuple(a), tuple(rp))
                    if k not in seen:
                        seen.add(k)
                        uniq_items.append((a, p, rp, desc))
                if not uniq_items or evaluate.remaining <= 0:
                    stall += 1
                    continue
                uniq_items = uniq_items[: evaluate.remaining]

                res_list = evaluate([(a, rp) for a, _, rp, _ in uniq_items])
                improving: list[tuple[float, tuple]] = []
                tie_sla_moves: list[tuple[float, tuple]] = []
                tie_improved = False

                for (a, p, rp, desc), r in zip(uniq_items, res_list):
                    if not (r.feasible and r.fitness is not None):
                        continue
                    mtype, data = desc
                    delta = prev_best - r.fitness

                    if delta > 0.0:
                        if mtype in (2, 3, 4):
                            vj = base_a_s[data[0]] if mtype in (2, 3) else data[0]
                            vm_prio_score[vj] = vm_prio_score[vj] * 0.85 + delta * 150.0 + 0.5
                            if mtype == 2 and data[1] > base_p_s[data[0]] and data[0] not in blocker_set:
                                blocker_set.add(data[0])
                                confirmed_blockers.append(data[0])
                        improving.append((r.fitness, desc))
                        _record_elite(r.fitness, a, p)

                    if r.fitness < best_f:
                        best_f = r.fitness
                        best_a = list(a)
                        best_p = list(p)
                        best_rp = rp
                    elif r.fitness == best_f:
                        s_new = fs_cur.eval_move_sla(mtype, data)
                        if s_new < best_sla_est - tie_eps:
                            ok_tie = False
                            if mtype in (2, 3, 4):
                                vj_t = base_a_s[data[0]] if mtype in (2, 3) else data[0]
                                ok_tie = (problem.pes[vj_t] == 1)
                            elif mtype == 0:
                                f_surr_new = fs_cur.eval_relocate(data[0], data[1])
                                ok_tie = (f_surr_new < fs_cur.fitness - 1e-6) or (
                                    eff_prog >= 0.93 and f_surr_new <= fs_cur.fitness + 0.0004
                                )
                            if ok_tie:
                                if mtype in (2, 3, 4):
                                    tie_sla_moves.append((s_new, desc))
                                best_sla_est = s_new
                                best_a = list(a)
                                best_p = list(p)
                                best_rp = rp
                                tie_improved = True

                # 4-Sig-Fig Quantization Stacking: gabungkan >=2 tie SLA moves non-konflik dalam 1 FE
                # agar penurunan sub-kuantisasi (-0.0004 x k) menembus tangga 0.001 (dongkrak Q & K sekaligus!)
                if not improving and len(tie_sla_moves) >= 2 and evaluate.remaining > 0 and has_time(1.0):
                    tie_sla_moves.sort(key=lambda x: x[0])
                    a_t = list(base_a_s)
                    p_t = list(base_p_s)
                    tt_t: set[int] = set()
                    tv_t: set[int] = set()
                    ap_t = 0
                    for _, (mt_s, dt_s) in tie_sla_moves[:8]:
                        if mt_s == 0:
                            ti, tv = dt_s
                            if ti not in tt_t:
                                a_t[ti] = tv
                                if problem.deadline is not None:
                                    p_t[ti] = dl[ti]
                                tt_t.add(ti)
                                ap_t += 1
                        elif mt_s == 2:
                            ti, new_p = dt_s
                            vj = base_a_s[ti]
                            if ti not in tt_t and vj not in tv_t:
                                p_t[ti] = new_p
                                tt_t.add(ti)
                                tv_t.add(vj)
                                ap_t += 1
                        elif mt_s == 3:
                            i1, i2 = dt_s
                            vj = base_a_s[i1]
                            if i1 not in tt_t and i2 not in tt_t and vj not in tv_t:
                                p_t[i1], p_t[i2] = p_t[i2], p_t[i1]
                                tt_t.add(i1)
                                tt_t.add(i2)
                                tv_t.add(vj)
                                ap_t += 1
                        elif mt_s == 4:
                            vj, pmap = dt_s
                            if vj not in tv_t:
                                for tid, pv in pmap.items():
                                    p_t[tid] = pv
                                    tt_t.add(tid)
                                tv_t.add(vj)
                                ap_t += 1
                    if ap_t >= 2:
                        st_res = eval_batch([(a_t, p_t, "tie_stack")])
                        if st_res:
                            sf, sa, sp, _ = st_res[0]
                            if sf == best_f:
                                fs_st = FastSurrogate(problem, priors[cur_pk], sp, sa, sla_mult=cur_sm)
                                if fs_st.sla_metric() < best_sla_est - tie_eps:
                                    best_sla_est = fs_st.sla_metric()
                                    best_a, best_p = sa, sp
                                    best_rp = compress_prio_ranks(best_a, best_p, m)
                                    tie_improved = True

                # Multi-tier Combo Acceptance
                if len(improving) >= 2 and evaluate.remaining > 0 and has_time(1.0):
                    improving.sort(key=lambda x: x[0])
                    combo_batch: list[tuple[list[int], list[float], str]] = []
                    used_caps: set[int] = set()
                    for cap in (2, 4, 8, min(12, len(improving))):
                        cap_c = min(cap, len(improving))
                        if cap_c < 2 or cap_c in used_caps:
                            continue
                        used_caps.add(cap_c)
                        a_c = list(base_a_s)
                        p_c = list(base_p_s)
                        touched_t: set[int] = set()
                        touched_vm_p: set[int] = set()
                        applied = 0
                        for _, (mtype, data) in improving[:cap_c]:
                            if mtype == 0:
                                ti, tv = data
                                if ti not in touched_t:
                                    a_c[ti] = tv
                                    if problem.deadline is not None:
                                        p_c[ti] = dl[ti]
                                    touched_t.add(ti)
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
                                ti, new_p = data
                                vj = base_a_s[ti]
                                if ti not in touched_t and vj not in touched_vm_p:
                                    p_c[ti] = new_p
                                    touched_t.add(ti)
                                    touched_vm_p.add(vj)
                                    applied += 1
                            elif mtype == 3:
                                i1, i2 = data
                                vj = base_a_s[i1]
                                if i1 not in touched_t and i2 not in touched_t and vj not in touched_vm_p:
                                    p_c[i1], p_c[i2] = p_c[i2], p_c[i1]
                                    touched_t.add(i1)
                                    touched_t.add(i2)
                                    touched_vm_p.add(vj)
                                    applied += 1
                            elif mtype == 4:
                                vj, pmap = data
                                if vj not in touched_vm_p:
                                    for tid, pv in pmap.items():
                                        p_c[tid] = pv
                                        touched_t.add(tid)
                                    touched_vm_p.add(vj)
                                    applied += 1
                        if applied >= 2:
                            combo_batch.append((a_c, p_c, "combo"))
                    if combo_batch:
                        eval_batch(combo_batch)

                if best_f < prev_best or tie_improved:
                    if best_f < prev_best:
                        stall = 0
                    _sync_incumbent()
                else:
                    stall += 1

    except BudgetExhausted:
        pass

    elapsed_cpu = time.process_time() - t_cpu0
    elapsed_wall = time.monotonic() - t_wall0
    print(
        f"[TomoSLA-Hybrid-C6] warm=({warm_fe} FE, fit={warm_f:.5g}, cal={active_prior_key}) "
        f"final=({evaluate.used}/{problem.budget} FE, fit={best_f:.5g}, "
        f"cpu={elapsed_cpu:.2f}s/{problem.cpu_limit_s:.0f}s, wall={elapsed_wall:.2f}s/{problem.time_limit_s:.0f}s)",
        file=sys.stderr,
    )
    if best_a is None:
        a_fb = [elig[i][0] for i in range(n)]
        return a_fb, compress_prio_ranks(a_fb, dl, m)
    return best_a, (best_rp if best_rp is not None else compress_prio_ranks(best_a, best_p if best_p is not None else dl, m))


if __name__ == "__main__":
    run(solve)
