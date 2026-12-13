# 07 — Cuplikan Kode Kunci Bernomor Baris (`MultiTierID-MHSA-C6` / `#203`)

> **Sumber Verbatim:** [`./v06_multitier_id_mhsa_c6.py`](./v06_multitier_id_mhsa_c6.py) (salinan identik byte-for-byte dari [`../submissions/v06_multitier_id_mhsa_c6.py`](../submissions/v06_multitier_id_mhsa_c6.py))  
> **SHA-256:** `48297a2eb7b8ca52...` · **Total:** `1658` baris (`75.6 KB`, pure Python stdlib)

Gunakan dokumen ini saat ujian lisan jika dosen menunjuk nomor baris tertentu (mis. *"coba lihat baris 889 atau 1318"*) agar bisa langsung membaca kode aslinya tanpa scroll panjang melewati tabel `RATIO_TABLE`.

---

## 1. Identitas, Guardrails CPU/Wall, & Kalibrasi Empirical-Bayes 0-FE (`L53–L58`, `L88–L147`)

> Menjawab pertanyaan dosen tentang *guard* `CPU_STOP`/`WALL_STOP`, alasan bebas `numpy`, dan cara menghitung posterior `(mean, var)` dari `RATIO_TABLE` (`soka-kit/calibration.json`) tanpa FE.

#### Baris `L53–L58`

```python
53 | ALGO = "MultiTierID-MHSA-C6"
54 | LATE_TOL = 0.05
55 | SQRT2 = math.sqrt(2.0)
56 | SQRT2PI = math.sqrt(2.0 * math.pi)
57 | CPU_STOP = 0.80
58 | WALL_STOP = 0.90
```

#### Baris `L88–L147`

```python
 88 | def calibrate_prior(est: Sequence[float]) -> tuple[list[float], list[float]]:
 89 |     """Hitung posterior (mean, var) per task dari est_length + RATIO_TABLE (0 FE, deterministik)."""
 90 |     n = len(est)
 91 |     if n == 0 or not RATIO_TABLE:
 92 |         return [float(x) for x in est], [(0.30 * float(x)) ** 2 for x in est]
 93 |     rng = random.Random(20261204)
 94 |     reps = 24 if n >= 600 else 36
 95 |     est_sorted = sorted(float(x) for x in est)
 96 |     pairs: list[tuple[float, float]] = []
 97 |     for rank, tl in enumerate(est_sorted):
 98 |         grp = min(19, (rank * 20) // n)
 99 |         row = RATIO_TABLE[grp]
100 |         for _ in range(reps):
101 |             u = rng.random() * 50.0
102 |             lo = int(u)
103 |             hi = 50 if lo >= 50 else lo + 1
104 |             frac = u - lo
105 |             r = row[lo] * (1.0 - frac) + row[hi] * frac
106 |             lfe = math.log(max(1.0, tl * r))
107 |             lc = math.log(max(1.0, tl)) - lfe
108 |             pairs.append((lfe, lc))
109 |     pairs.sort(key=lambda x: x[0])
110 |     n_bins = max(8, min(36, n // 8))
111 |     chunk = max(1, len(pairs) // n_bins)
112 |     xs: list[float] = []
113 |     ms: list[float] = []
114 |     sds: list[float] = []
115 |     for b in range(n_bins):
116 |         seg = pairs[b * chunk : (b + 1) * chunk if b < n_bins - 1 else len(pairs)]
117 |         if not seg:
118 |             continue
119 |         xm = seg[len(seg) // 2][0] + b * 1e-9
120 |         mc = sum(y for _, y in seg) / len(seg)
121 |         vc = sum((y - mc) ** 2 for _, y in seg) / len(seg)
122 |         xs.append(xm)
123 |         ms.append(mc)
124 |         sds.append(math.sqrt(vc))
125 | 
126 |     def _interp(xv: float, ys: list[float]) -> float:
127 |         if xv <= xs[0]:
128 |             return ys[0]
129 |         if xv >= xs[-1]:
130 |             return ys[-1]
131 |         idx = bisect.bisect_right(xs, xv) - 1
132 |         idx = max(0, min(len(xs) - 2, idx))
133 |         t = (xv - xs[idx]) / max(1e-12, xs[idx + 1] - xs[idx])
134 |         return ys[idx] * (1.0 - t) + ys[idx + 1] * t
135 | 
136 |     mean_out: list[float] = []
137 |     var_out: list[float] = []
138 |     for e in est:
139 |         ef = float(e)
140 |         le = math.log(max(1.0, ef))
141 |         cm = _interp(le, ms)
142 |         cs = _interp(le, sds)
143 |         mu = ef * math.exp(cm + 0.5 * cs * cs)
144 |         va = (mu * mu) * max(0.0, math.exp(cs * cs) - 1.0)
145 |         mean_out.append(mu)
146 |         var_out.append(va)
147 |     return mean_out, var_out
```

---

## 2. `DigitalTwin.compose()` + Cushion `0.997 * Cmax` & `FastSchedule.try_change()` $O(n/m)$ (`L317–L348`, `L408–L492`)

> Menjawab pertanyaan dosen tentang rumus fitness di surrogate, penanganan `cost_max` (0 penalti), `smooth` makespan, dan bagaimana evaluasi tetangga berjalan $O(n/m)$ dengan extrema top-3 $O(1)$.

#### Baris `L317–L348`

```python
317 |     def compose(
318 |         self,
319 |         M: float,
320 |         max_B: float,
321 |         min_B: float,
322 |         tot_B: float,
323 |         tot_cost: float,
324 |         tot_tard: float,
325 |         tot_late: float,
326 |         tot_fin: float,
327 |         C_all: Sequence[float] | None = None,
328 |     ) -> float:
329 |         mean_B = tot_B / self.m
330 |         di = (max_B - min_B) / mean_B if mean_B > 0.0 else 0.0
331 |         F = self.wM * M / self.Mn + self.wC * tot_cost / self.Cn + self.wI * di
332 |         if self.wR > 0.0:
333 |             F += self.wR * (tot_fin / self.n) / self.Mn
334 |         if self.wS > 0.0:
335 |             F += self.wS * ((tot_tard / self.n) / self.Mn + tot_late / self.n)
336 |         pen = 0.0
337 |         if self.D and M > self.D:
338 |             pen += (M - self.D) / self.D
339 |         if self.Cmax:
340 |             c_eff = 0.997 * self.Cmax
341 |             if tot_cost > c_eff:
342 |                 pen += (tot_cost - c_eff) / self.Cmax
343 |         F += self.lam * pen
344 |         if self.smooth and C_all is not None:
345 |             thr = 0.85 * M
346 |             exc = sum(c - thr for c in C_all if c > thr)
347 |             F += self.smooth * self.wM * exc / (self.m * self.Mn)
348 |         return F
```

#### Baris `L408–L492`

```python
408 |     def try_change(self, change: dict[int, list[int]]) -> tuple[float, dict[int, tuple]]:
409 |         """Nilai perubahan 1-2 VM dalam O(n/m) tanpa copy/zip seluruh m VM!"""
410 |         tw = self.twin
411 |         new_st: dict[int, tuple] = {}
412 |         dB = dC = dT = dL = dF = 0.0
413 |         for j, q in change.items():
414 |             ns = tw.vm_stats(j, q)
415 |             os = self.stats[j]
416 |             new_st[j] = ns
417 |             dB += ns[1] - os[1]
418 |             dC += ns[2] - os[2]
419 |             dT += ns[3] - os[3]
420 |             dL += ns[4] - os[4]
421 |             dF += ns[5] - os[5]
422 | 
423 |         # Extrema O(1) untuk 1-2 VM terdampak!
424 |         keys = tuple(new_st.keys())
425 |         if len(keys) == 1:
426 |             u = keys[0]
427 |             cu, bu = new_st[u][0], new_st[u][1]
428 |             M = cu
429 |             for val, j in self.c_top3:
430 |                 if j != u:
431 |                     if val > M:
432 |                         M = val
433 |                     break
434 |             max_B = bu
435 |             for val, j in self.b_top3:
436 |                 if j != u:
437 |                     if val > max_B:
438 |                         max_B = val
439 |                     break
440 |             min_B = bu
441 |             for val, j in self.b_bot3:
442 |                 if j != u:
443 |                     if val < min_B:
444 |                         min_B = val
445 |                     break
446 |         elif len(keys) == 2:
447 |             u, v = keys
448 |             cu, bu = new_st[u][0], new_st[u][1]
449 |             cv, bv = new_st[v][0], new_st[v][1]
450 |             M = cu if cu >= cv else cv
451 |             for val, j in self.c_top3:
452 |                 if j != u and j != v:
453 |                     if val > M:
454 |                         M = val
455 |                     break
456 |             max_B = bu if bu >= bv else bv
457 |             for val, j in self.b_top3:
458 |                 if j != u and j != v:
459 |                     if val > max_B:
460 |                         max_B = val
461 |                     break
462 |             min_B = bu if bu <= bv else bv
463 |             for val, j in self.b_bot3:
464 |                 if j != u and j != v:
465 |                     if val < min_B:
466 |                         min_B = val
467 |                     break
468 |         else:
469 |             C_tmp = list(self.C)
470 |             B_tmp = list(self.B)
471 |             for j, ns in new_st.items():
472 |                 C_tmp[j], B_tmp[j] = ns[0], ns[1]
473 |             M, max_B, min_B = max(C_tmp), max(B_tmp), min(B_tmp)
474 | 
475 |         C_all = None
476 |         if tw.smooth:
477 |             C_all = list(self.C)
478 |             for j, ns in new_st.items():
479 |                 C_all[j] = ns[0]
480 | 
481 |         F_new = tw.compose(
482 |             M,
483 |             max_B,
484 |             min_B,
485 |             self.tot_B + dB,
486 |             self.tot_cost + dC,
487 |             self.tot_tard + dT,
488 |             self.tot_late + dL,
489 |             self.tot_fin + dF,
490 |             C_all,
491 |         )
492 |         return F_new, new_st
```

---

## 3. Kompresi Rank Integer (`L537–L547`) & Exact Per-VM Moore-Hodgson (`L553–L602`)

> Menjawab pertanyaan dosen tentang cara memangkas payload JSON ~40% tanpa mengubah hasil CloudSim Plus, serta bukti optimalitas urutan intra-VM $1 \|\| \sum U_j$ (1-PE & 2-PE).

#### Baris `L537–L547`

```python
537 | def queues_to_solution(
538 |     queues: Sequence[Sequence[int]], n: int, change: dict[int, list[int]] | None = None
539 | ) -> tuple[list[int], list[int]]:
540 |     assign = [0] * n
541 |     prio = [0] * n
542 |     for j, q in enumerate(queues):
543 |         q_use = change[j] if (change and j in change) else q
544 |         for pos, i in enumerate(q_use):
545 |             assign[i] = j
546 |             prio[i] = pos
547 |     return assign, prio
```

#### Baris `L553–L602`

```python
553 | def moore_hodgson_queue(
554 |     tasks: Sequence[int], dl: Sequence[float], L: Sequence[float], mips_j: float, pe_j: int, margin: float = 1.0
555 | ) -> list[int]:
556 |     """Urutan intra-VM optimal Moore-Hodgson (1||sum U_j + ekstensi 2-PE)."""
557 |     if len(tasks) <= 1:
558 |         return list(tasks)
559 |     ordered = sorted(tasks, key=lambda i: (dl[i], L[i], i))
560 |     on_time: list[int] = []
561 |     ejected: list[int] = []
562 |     inv = 1.0 / mips_j
563 |     if pe_j == 1:
564 |         t = 0.0
565 |         for i in ordered:
566 |             et = L[i] * inv
567 |             on_time.append(i)
568 |             t += et
569 |             if t > dl[i] * margin + LATE_TOL:
570 |                 wp = max(range(len(on_time)), key=lambda k: L[on_time[k]])
571 |                 rem = on_time.pop(wp)
572 |                 t -= L[rem] * inv
573 |                 ejected.append(rem)
574 |         ejected.sort(key=lambda i: (L[i], dl[i]))
575 |     else:
576 |         free = [0.0] * pe_j
577 |         for i in ordered:
578 |             et = L[i] * inv
579 |             k = free.index(min(free))
580 |             if free[k] + et <= dl[i] * margin + LATE_TOL:
581 |                 free[k] += et
582 |                 on_time.append(i)
583 |             else:
584 |                 cand_ot = on_time + [i]
585 |                 wp = max(range(len(cand_ot)), key=lambda idx: L[cand_ot[idx]])
586 |                 rem = cand_ot.pop(wp)
587 |                 ft = [0.0] * pe_j
588 |                 ok = True
589 |                 for tid in cand_ot:
590 |                     ck = ft.index(min(ft))
591 |                     ft[ck] += L[tid] * inv
592 |                     if ft[ck] > dl[tid] * margin + LATE_TOL:
593 |                         ok = False
594 |                         break
595 |                 if ok:
596 |                     on_time = cand_ot
597 |                     free = ft
598 |                     ejected.append(rem)
599 |                 else:
600 |                     ejected.append(i)
601 |         ejected.sort(key=lambda i: (-L[i], dl[i]))
602 |     return on_time + ejected
```

---

## 4. Inti Inovasi: 3-Tier Cascade Ballast + Empty-Anchor VM (`min_B ≡ 0`) + Snapshot Newton & 2× Reinversi 0-FE (`L742–L977`)

> Blok yang paling sering dibedah dosen: bagaimana durasi aktual diukur dari 1 angka fitness bulat 4 angka penting, fungsi `z_empty` (`L889`), pemanggilan `evaluate_batch` (`L955`), dan 2 pass reinversi 0-FE (`L969–L975`).

#### Baris `L742–L814`

```python
742 | def _invert_tier(
743 |     problem,
744 |     mean: list[float],
745 |     var: list[float],
746 |     measured_set: set[int],
747 |     queues: list[list[int]],
748 |     probes: list[tuple[int, int, dict[int, list[int]]]],
749 |     res_map: dict[object, float],
750 |     f_base: float,
751 |     quantum: float,
752 |     count_new: bool = True,
753 | ) -> int:
754 |     """Inversi Newton vektor-snapshot (0 FE) untuk satu tier ballast terukur."""
755 |     n, m = problem.n, problem.m
756 |     det = DigitalTwin(problem, mean, [0.0] * n, safety=0.0, var_scale=0.0)
757 |     base_stats = [det.vm_stats(j, queues[j]) for j in range(m)]
758 |     new_mean_t = list(mean)
759 |     new_var_t = list(var)
760 |     added = 0
761 | 
762 |     def _pred_df(i_t: int, a_src_t: int, ch_t: dict[int, list[int]], x_val: float) -> float:
763 |         old = det.mean[i_t]
764 |         det.mean[i_t] = x_val
765 |         st = list(base_stats)
766 |         st[a_src_t] = det.vm_stats(a_src_t, queues[a_src_t])
767 |         fb = det.compose(
768 |             max(s[0] for s in st),
769 |             max(s[1] for s in st),
770 |             min(s[1] for s in st),
771 |             sum(s[1] for s in st),
772 |             sum(s[2] for s in st),
773 |             sum(s[3] for s in st),
774 |             sum(s[4] for s in st),
775 |             sum(s[5] for s in st),
776 |         )
777 |         for jj, qn in ch_t.items():
778 |             st[jj] = det.vm_stats(jj, qn)
779 |         fn = det.compose(
780 |             max(s[0] for s in st),
781 |             max(s[1] for s in st),
782 |             min(s[1] for s in st),
783 |             sum(s[1] for s in st),
784 |             sum(s[2] for s in st),
785 |             sum(s[3] for s in st),
786 |             sum(s[4] for s in st),
787 |             sum(s[5] for s in st),
788 |         )
789 |         det.mean[i_t] = old
790 |         return fn - fb
791 | 
792 |     for k, (i_t, a_src_t, ch_t) in enumerate(probes):
793 |         if k not in res_map:
794 |             continue
795 |         obs = res_map[k] - f_base
796 |         x = mean[i_t]
797 |         slope = 0.0
798 |         for _ in range(5):
799 |             g = _pred_df(i_t, a_src_t, ch_t, x)
800 |             dx = max(1.0, 0.01 * x)
801 |             slope = (_pred_df(i_t, a_src_t, ch_t, x + dx) - g) / dx
802 |             if abs(slope) < 1e-12:
803 |                 break
804 |             x = min(7.0 * mean[i_t], max(0.12 * mean[i_t], x + (obs - g) / slope))
805 |         if abs(slope) * x >= 3.5 * quantum:
806 |             new_mean_t[i_t] = x
807 |             new_var_t[i_t] = (quantum / abs(slope)) ** 2 + (0.012 * x) ** 2
808 |             if count_new and i_t not in measured_set:
809 |                 added += 1
810 |             measured_set.add(i_t)
811 | 
812 |     mean[:] = new_mean_t
813 |     var[:] = new_var_t
814 |     return added
```

#### Baris `L817–L977`

```python
817 | def measure_tier_batch(
818 |     problem,
819 |     mean: list[float],
820 |     var: list[float],
821 |     allowed: list[list[int]],
822 |     allowed_sets: list[set[int]],
823 |     measured_set: set[int],
824 |     max_fe_budget: int,
825 |     evaluate_batch,
826 |     saved_tiers: list | None = None,
827 | ) -> int:
828 |     """Ukur durasi asli task lintas seluruh tier RAM (SMALL 500 -> MEDIUM 1000 -> LARGE/XLARGE 2-PE)
829 |     dengan Empty-Anchor VM (`min_B == 0.0` mutlak!) + reinversi konsisten-diri 0-FE!"""
830 |     n, m = problem.n, problem.m
831 |     if max_fe_budget < 4:
832 |         return 0
833 | 
834 |     ram_levels = sorted(set(problem.ram))
835 |     probe_vms: list[tuple[int, int]] = []
836 |     for rcap in ram_levels:
837 |         cands = [j for j in range(m) if problem.ram[j] == rcap]
838 |         z = min(cands, key=lambda j: (problem.pes[j], problem.mips[j]))
839 |         probe_vms.append((rcap, z))
840 | 
841 |     tier_tasks: dict[int, list[int]] = {z: [] for _, z in probe_vms}
842 |     for i in range(n):
843 |         if i in measured_set or len(allowed[i]) <= 1:
844 |             continue
845 |         for _, z in probe_vms:
846 |             if z in allowed_sets[i]:
847 |                 tier_tasks[z].append(i)
848 |                 break
849 | 
850 |     wM = float(problem.weights["makespan"])
851 |     Mn = float(problem.bounds["makespan_norm"])
852 |     all_cands: list[tuple[float, float, int, int]] = []
853 |     for _, z in probe_vms:
854 |         inv_m = 1.0 / problem.mips[z]
855 |         for i in tier_tasks[z]:
856 |             sig_est = (wM * mean[i] * inv_m) / Mn
857 |             all_cands.append((mean[i], sig_est, z, i))
858 | 
859 |     all_cands.sort(key=lambda x: -x[0])
860 |     chosen_by_z: dict[int, list[int]] = {z: [] for _, z in probe_vms}
861 |     active_tiers: set[int] = set()
862 |     budget_left = max_fe_budget
863 |     for _, sig_est, z, i in all_cands:
864 |         if sig_est < 0.0018:
865 |             continue
866 |         extra_base = 0 if z in active_tiers else 1
867 |         if budget_left < 1 + extra_base:
868 |             continue
869 |         active_tiers.add(z)
870 |         chosen_by_z[z].append(i)
871 |         budget_left -= 1 + extra_base
872 | 
873 |     dl = problem.deadline
874 |     total_new_measured = 0
875 |     local_saved: list = []
876 | 
877 |     for _, z in probe_vms:
878 |         targets = chosen_by_z[z]
879 |         if not targets or evaluate_batch is None:
880 |             continue
881 | 
882 |         # Pilih 1 Empty-Anchor VM `z_empty != z` agar `min_B == 0.0` mutlak di base & semua probe!
883 |         # (Menghilangkan bias `min_B` -17% / +24% secara total!)
884 |         cand_empty = [
885 |             j
886 |             for j in range(m)
887 |             if j != z and all(any(v != z and v != j for v in allowed[i]) for i in range(n))
888 |         ]
889 |         z_empty = (
890 |             min(cand_empty, key=lambda j: (problem.ram[j], problem.pes[j], problem.mips[j]))
891 |             if cand_empty
892 |             else None
893 |         )
894 | 
895 |         det = DigitalTwin(problem, mean, [0.0] * n, safety=0.0, var_scale=0.0)
896 |         queues: list[list[int]] = [[] for _ in range(m)]
897 |         pe_free = [[0.0] * int(p) for p in problem.pes]
898 |         order_init = sorted(range(n), key=lambda i: dl[i] if dl is not None else i)
899 |         for i in order_init:
900 |             alts = [j for j in allowed[i] if j != z and j != z_empty]
901 |             if not alts:
902 |                 alts = [j for j in allowed[i] if j != z] or allowed[i]
903 |             jp = min(alts, key=lambda j: min(pe_free[j]) + mean[i] / problem.mips[j])
904 |             f = pe_free[jp]
905 |             f[f.index(min(f))] += mean[i] / problem.mips[jp]
906 |             queues[jp].append(i)
907 |         if dl is not None:
908 |             for j in range(m):
909 |                 queues[j].sort(key=lambda i: dl[i])
910 | 
911 |         vm_of = [0] * n
912 |         for j, q in enumerate(queues):
913 |             for idx in q:
914 |                 vm_of[idx] = j
915 | 
916 |         target_set = set(targets)
917 |         ballast_pool = sorted(
918 |             [i for i in range(n) if z in allowed_sets[i] and len(allowed[i]) > 1],
919 |             key=lambda i: (0 if i in measured_set else 1, 0 if i not in target_set else 1, -mean[i]),
920 |         )
921 |         max_targ_dt = max(mean[i] for i in targets) / problem.mips[z]
922 |         max_other_init = max(det.vm_stats(j, queues[j])[0] for j in range(m) if j != z)
923 |         pe_z = [0.0] * int(problem.pes[z])
924 |         for i in ballast_pool:
925 |             if min(pe_z) >= 1.85 * max_other_init + max_targ_dt:
926 |                 break
927 |             if vm_of[i] == z:
928 |                 continue
929 |             queues[vm_of[i]].remove(i)
930 |             queues[z].append(i)
931 |             vm_of[i] = z
932 |             k = pe_z.index(min(pe_z))
933 |             pe_z[k] += mean[i] / problem.mips[z]
934 |         if problem.pes[z] > 1:
935 |             queues[z].sort(key=lambda i: -mean[i])
936 | 
937 |         base_stats = [det.vm_stats(j, queues[j]) for j in range(m)]
938 |         C_base = [s[0] for s in base_stats]
939 | 
940 |         probes: list[tuple[int, int, dict[int, list[int]]]] = []
941 |         for i in targets:
942 |             a_src = vm_of[i]
943 |             if a_src == z:
944 |                 alts = [j for j in allowed[i] if j != z and j != z_empty] or [j for j in allowed[i] if j != z]
945 |                 if not alts:
946 |                     continue
947 |                 b_dst = min(alts, key=lambda j: C_base[j])
948 |                 ch = {z: [x for x in queues[z] if x != i], b_dst: queues[b_dst] + [i]}
949 |             else:
950 |                 ch = {a_src: [x for x in queues[a_src] if x != i], z: queues[z] + [i]}
951 |             probes.append((i, a_src, ch))
952 | 
953 |         items = [queues_to_solution(queues, n) + ("base",)]
954 |         items += [queues_to_solution(queues, n, ch) + (k,) for k, (_, _, ch) in enumerate(probes)]
955 |         res_map = {info: f for f, info in evaluate_batch(items)}
956 |         if "base" not in res_map:
957 |             continue
958 |         f_base = res_map["base"]
959 |         quantum = 10.0 ** (math.floor(math.log10(max(1e-6, f_base))) - 3)
960 |         rec = (queues, probes, res_map, f_base, quantum)
961 |         local_saved.append(rec)
962 |         if saved_tiers is not None:
963 |             saved_tiers.append(rec)
964 |         total_new_measured += _invert_tier(
965 |             problem, mean, var, measured_set, queues, probes, res_map, f_base, quantum, count_new=True
966 |         )
967 | 
968 |     # Reinversi konsisten-diri (0 FE!) lintas seluruh tier tersimpan agar `mean_B` & `dSLA` konvergen!
969 |     reinvert_list = saved_tiers if saved_tiers is not None else local_saved
970 |     if reinvert_list and total_new_measured > 0:
971 |         for _ in range(2):
972 |             for queues, probes, res_map, f_base, quantum in reinvert_list:
973 |                 _invert_tier(
974 |                     problem, mean, var, measured_set, queues, probes, res_map, f_base, quantum, count_new=False
975 |                 )
976 | 
977 |     return total_new_measured
```

---

## 5. Soft-Makespan SA (`L1113–L1158`) & Exhaustive 2-Opt Polish (`L1161–L1245`)

> Menjawab pertanyaan tentang peluruhan `smooth0 = 5.0` di 55% pertama SA, adaptive temperature, dan bagaimana *Hot↔Cold 2-Opt Swap* (`L1196–L1234`) memecah *local optimum* relocate tunggal.

#### Baris `L1113–L1158`

```python
1113 | def run_sa(
1114 |     sch: FastSchedule, rng: random.Random, ctx: dict, t_end: float, smooth0: float = 5.0, t0_scale: float = 1e-3
1115 | ) -> FastSchedule:
1116 |     if not ctx["movable"]:
1117 |         return sch
1118 |     tw = sch.twin
1119 |     t_start = time.process_time()
1120 |     span = max(1e-6, t_end - t_start)
1121 |     T = t0_scale * max(0.1, abs(sch.F))
1122 |     best: FastSchedule | None = None
1123 |     tried = accepted = step = 0
1124 |     progress = 0.0
1125 |     tw.smooth = smooth0
1126 |     sch.refresh()
1127 |     while True:
1128 |         step += 1
1129 |         if (step & 255) == 0:
1130 |             progress = (time.process_time() - t_start) / span
1131 |             if progress >= 1.0:
1132 |                 break
1133 |             if tw.smooth:
1134 |                 tw.smooth = smooth0 * max(0.0, 1.0 - progress / 0.55) ** 2
1135 |                 sch.refresh()
1136 |             target = 0.28 * (0.0015 / 0.28) ** progress
1137 |             if tried:
1138 |                 T *= 1.25 if (accepted / tried) < target else 0.80
1139 |             tried = accepted = 0
1140 |         if progress > 0.35 and (step & 3) == 0:
1141 |             change = _targeted_change(sch, rng, ctx)
1142 |         else:
1143 |             change = _random_change(sch, rng, ctx)
1144 |         if change is None:
1145 |             continue
1146 |         F_new, st_new = sch.try_change(change)
1147 |         delta = F_new - sch.F
1148 |         if delta > 0.0:
1149 |             tried += 1
1150 |             if rng.random() >= math.exp(-delta / max(1e-12, T)):
1151 |                 continue
1152 |             accepted += 1
1153 |         sch.apply(change, st_new, F_new)
1154 |         if tw.smooth == 0.0 and (best is None or F_new < best.F):
1155 |             best = sch.copy()
1156 |     tw.smooth = 0.0
1157 |     sch.refresh()
1158 |     return best if (best is not None and best.F < sch.F) else sch
```

#### Baris `L1161–L1245`

```python
1161 | def deterministic_twin_polish(sch: FastSchedule, ctx: dict, t_end: float, max_passes: int = 4) -> FastSchedule:
1162 |     """Coordinate-descent deterministik (best_relocate + hot/cold 2-opt swap + Moore-Hodgson) di Digital Twin (0 FE!)."""
1163 |     tw = sch.twin
1164 |     dl = ctx["dl"]
1165 |     al = ctx["allowed"]
1166 |     al_set = ctx["allowed_set"]
1167 |     mov = ctx["movable"]
1168 |     if not mov:
1169 |         return sch
1170 |     for _ in range(max_passes):
1171 |         if time.process_time() >= t_end:
1172 |             break
1173 |         improved = False
1174 |         # 1) Best-relocate (prioritaskan VM terpanas & task terlambat lebih dulu)
1175 |         hot_vms = {j for _, j in sch.c_top3}
1176 |         order = sorted(mov, key=lambda i: (0 if sch.vm_of[i] in hot_vms else 1, -tw.mean[i]))
1177 |         for idx_o, i in enumerate(order):
1178 |             if (idx_o & 31) == 0 and time.process_time() >= t_end:
1179 |                 break
1180 |             u = sch.vm_of[i]
1181 |             qa = [k for k in sch.queues[u] if k != i]
1182 |             best_f = sch.F - 1e-11
1183 |             best_ch = None
1184 |             best_st = None
1185 |             for v in al[i]:
1186 |                 if v == u:
1187 |                     continue
1188 |                 qv = list(sch.queues[v])
1189 |                 qv.insert(_edd_pos(qv, i, dl), i)
1190 |                 ch = {u: qa, v: qv}
1191 |                 f_n, st_n = sch.try_change(ch)
1192 |                 if f_n < best_f:
1193 |                     best_f, best_ch, best_st = f_n, ch, st_n
1194 |             if best_ch is not None:
1195 |                 sch.apply(best_ch, best_st, best_f)
1196 |                 improved = True
1197 | 
1198 |         # 2) Hot <-> Cold 2-opt Swap Pass (memecah local optimum relocate tunggal untuk MS & DI!)
1199 |         if time.process_time() < t_end:
1200 |             hot_list = [j for _, j in sorted(((sch.C[j], j) for j in range(sch.m)), reverse=True)[:4]]
1201 |             cold_list = [j for _, j in sorted((sch.B[j], j) for j in range(sch.m))[:6]]
1202 |             for u in hot_list:
1203 |                 if time.process_time() >= t_end:
1204 |                     break
1205 |                 for v in cold_list:
1206 |                     if v == u or not sch.queues[u] or not sch.queues[v]:
1207 |                         continue
1208 |                     best_f = sch.F - 1e-11
1209 |                     best_ch = None
1210 |                     best_st = None
1211 |                     qu = sch.queues[u]
1212 |                     qv = sch.queues[v]
1213 |                     # Cek pasangan task yang saling kompatibel RAM
1214 |                     for i1 in qu:
1215 |                         if v not in al_set[i1]:
1216 |                             continue
1217 |                         qa = [k for k in qu if k != i1]
1218 |                         l1 = tw.mean[i1]
1219 |                         for i2 in qv:
1220 |                             if u not in al_set[i2]:
1221 |                                 continue
1222 |                             l2 = tw.mean[i2]
1223 |                             if l2 >= 1.15 * l1:
1224 |                                 continue
1225 |                             qa2 = list(qa)
1226 |                             qa2.insert(_edd_pos(qa2, i2, dl), i2)
1227 |                             qb2 = [k for k in qv if k != i2]
1228 |                             qb2.insert(_edd_pos(qb2, i1, dl), i1)
1229 |                             ch = {u: qa2, v: qb2}
1230 |                             f_n, st_n = sch.try_change(ch)
1231 |                             if f_n < best_f:
1232 |                                 best_f, best_ch, best_st = f_n, ch, st_n
1233 |                     if best_ch is not None:
1234 |                         sch.apply(best_ch, best_st, best_f)
1235 |                         improved = True
1236 | 
1237 |         # 3) Exact Per-VM Moore-Hodgson Sweep
1238 |         if tw.deadline is not None and time.process_time() < t_end:
1239 |             prev_f = sch.F
1240 |             apply_moore_hodgson_all(sch, 1.0)
1241 |             if sch.F < prev_f - 1e-11:
1242 |                 improved = True
1243 |         if not improved:
1244 |             break
1245 |     return sch
```

---

## 6. Alur Utama `solve()`: `evaluate_batch` + Cache `seen`, 2-Wave Checkpoint, Two-Phase Portfolio, `model_gap`, Combo Acceptance, Plateau Walk, & Seleksi Akhir (`L1279–L1658`)

> Seluruh fungsi utama `solve()` verbatim bernomor baris — mencakup **1 titik tunggal `evaluate()` (`L1318`)** dan seluruh titik kontrol budget, constraint, serta seleksi akhir sadar-rubrik (`L1630–L1654`).

#### Baris `L1279–L1462`

```python
1279 | def solve(problem, evaluate, rng):
1280 |     t0 = time.process_time()
1281 |     w0 = time.monotonic()
1282 |     cpu_lim = problem.cpu_limit_s
1283 |     wall_lim = problem.time_limit_s
1284 |     cpu_end = t0 + CPU_STOP * cpu_lim
1285 |     wall_end = w0 + WALL_STOP * wall_lim
1286 |     n, m = problem.n, problem.m
1287 |     tight = (problem.budget / max(1, n)) <= 8.0
1288 | 
1289 |     def time_left(frac: float = 1.0) -> bool:
1290 |         return (time.process_time() - t0) < CPU_STOP * cpu_lim * frac and (time.monotonic() - w0) < WALL_STOP * wall_lim * frac
1291 | 
1292 |     allowed = [problem.eligible_vms(i) for i in range(n)]
1293 |     allowed_sets = [set(a) for a in allowed]
1294 | 
1295 |     seen: set[int] = set()
1296 |     best: dict = {"F": math.inf, "tie_score": math.inf, "sol": None}
1297 |     pareto_pool: list[tuple[float, float, tuple[list[int], list[int]]]] = []  # (F_oracle, sla_est, sol)
1298 | 
1299 |     def _update_best(fit: float, sol: tuple[list[int], list[int]], tie_score: float = math.inf) -> None:
1300 |         if fit < best["F"]:
1301 |             best["F"] = fit
1302 |             best["tie_score"] = tie_score
1303 |             best["sol"] = sol
1304 |         elif fit == best["F"] and tie_score < best["tie_score"] - 1e-9:
1305 |             best["tie_score"] = tie_score
1306 |             best["sol"] = sol
1307 | 
1308 |     def evaluate_batch(items: list[tuple[list[int], list[int], object]]) -> list[tuple[float, object]]:
1309 |         fresh = []
1310 |         for a, p, info in items:
1311 |             key = hash((tuple(a), tuple(p)))
1312 |             if key not in seen:
1313 |                 seen.add(key)
1314 |                 fresh.append((a, p, info))
1315 |         if not fresh or evaluate.remaining <= 0:
1316 |             return []
1317 |         fresh = fresh[: evaluate.remaining]
1318 |         results = evaluate([(a, p) for a, p, _ in fresh])
1319 |         out = []
1320 |         for (a, p, info), r in zip(fresh, results):
1321 |             if r.feasible and r.fitness is not None:
1322 |                 out.append((r.fitness, info))
1323 |                 if r.fitness < best["F"]:
1324 |                     _update_best(r.fitness, (list(a), list(p)), math.inf)
1325 |         return out
1326 | 
1327 |     # ------------------------------------------------------------------
1328 |     # TAHAP 1 (0 FE -> 1 FE): Kalibrasi 0-FE + Warm-Start Singkat
1329 |     # ------------------------------------------------------------------
1330 |     mean, var = calibrate_prior(problem.est_length)
1331 |     ctx = make_ctx(problem, allowed, mean)
1332 |     starts0 = build_initial_starts(problem, mean, allowed)
1333 |     tw0 = DigitalTwin(problem, mean, var, safety=0.85, var_scale=1.0, sla_mult=1.10)
1334 |     best_st0 = min(starts0, key=lambda k: FastSchedule(tw0, starts0[k]).F)
1335 |     first = run_sa(FastSchedule(tw0, starts0[best_st0]), rng, ctx, time.process_time() + 0.024 * cpu_lim)
1336 |     first = deterministic_twin_polish(first, ctx, time.process_time() + 0.008 * cpu_lim, max_passes=1)
1337 | 
1338 |     measured_set: set[int] = set()
1339 |     saved_tiers: list = []
1340 |     log: dict = {"start": best_st0}
1341 | 
1342 |     try:
1343 |         f_first = evaluate_batch([first.to_solution() + ("first",)])
1344 | 
1345 |         # ------------------------------------------------------------------
1346 |         # TAHAP 2A (Wave 1, STRICTLY < 9.4% FE!): 3-Tier Cascade + Empty-Anchor VM
1347 |         # ------------------------------------------------------------------
1348 |         fe_10_cap = int(0.094 * problem.budget)
1349 |         wave1_budget = max(0, fe_10_cap - evaluate.used - 6)
1350 |         n_m1 = measure_tier_batch(
1351 |             problem, mean, var, allowed, allowed_sets, measured_set, wave1_budget, evaluate_batch, saved_tiers
1352 |         )
1353 |         log["m1"] = n_m1
1354 | 
1355 |         wM = float(problem.weights["makespan"])
1356 |         Mn = float(problem.bounds["makespan_norm"])
1357 |         min_mips = min(problem.mips)
1358 |         unmeas_sig = sum(
1359 |             1 for i in range(n) if i not in measured_set and len(allowed[i]) > 1 and (wM * mean[i] / (min_mips * Mn)) >= 0.0022
1360 |         )
1361 |         need_wave2 = tight and unmeas_sig >= 12 and evaluate.remaining > int(0.18 * problem.budget)
1362 |         w1_kept: list[tuple[float, list[list[int]]]] = []
1363 | 
1364 |         if need_wave2 and time_left(0.50):
1365 |             # Wave 1: 2 SA tajam berdurasi penuh SEBELUM 10% FE (memaksimalkan E @ 10% di P-G-T & P-R-T!)
1366 |             ctx1 = make_ctx(problem, allowed, mean)
1367 |             tw1_a = DigitalTwin(problem, mean, var, safety=0.35, var_scale=0.65, sla_mult=1.08)
1368 |             tw1_b = DigitalTwin(problem, mean, var, safety=0.80, var_scale=1.00, sla_mult=1.20)
1369 |             st1 = build_initial_starts(problem, mean, allowed)
1370 |             b1 = min(st1, key=lambda k: FastSchedule(tw1_a, st1[k]).F)
1371 |             s1a = run_sa(FastSchedule(tw1_a, st1[b1]), rng, ctx1, time.process_time() + 0.085 * cpu_lim)
1372 |             s1a = deterministic_twin_polish(s1a, ctx1, time.process_time() + 0.025 * cpu_lim, max_passes=2)
1373 |             s1b = run_sa(FastSchedule(tw1_b, st1["lpt_mct"]), rng, ctx1, time.process_time() + 0.050 * cpu_lim)
1374 |             s1b = deterministic_twin_polish(s1b, ctx1, time.process_time() + 0.015 * cpu_lim, max_passes=2)
1375 |             w1_out = evaluate_batch(
1376 |                 [
1377 |                     s1a.to_solution() + (s1a.queues,),
1378 |                     s1b.to_solution() + (s1b.queues,),
1379 |                 ]
1380 |             )
1381 |             for fw1, qw1 in w1_out:
1382 |                 w1_kept.append((fw1, qw1))
1383 |             log["fe_w1"] = evaluate.used
1384 | 
1385 |             # TAHAP 2B (Wave 2: 10%..23.5% FE pada tight) + cross-wave 0-FE reinversi!
1386 |             fe_25_cap = math.ceil(0.25 * problem.budget) - 8
1387 |             wave2_budget = max(0, fe_25_cap - evaluate.used)
1388 |             n_m2 = measure_tier_batch(
1389 |                 problem, mean, var, allowed, allowed_sets, measured_set, wave2_budget, evaluate_batch, saved_tiers
1390 |             )
1391 |             log["m2"] = n_m2
1392 |         log["meas_tot"] = len(measured_set)
1393 |         log["fe_post_id"] = evaluate.used
1394 | 
1395 |         # ------------------------------------------------------------------
1396 |         # TAHAP 3 (0 FE -> 5 FE): Full Measured Digital-Twin Portfolio
1397 |         # (3 jangkar pure-F berdurasi penuh + 2 Two-Phase High-SLA SA -> Rubric-Phi Polish!)
1398 |         # ------------------------------------------------------------------
1399 |         ctx = make_ctx(problem, allowed, mean)
1400 |         tw_exact = DigitalTwin(problem, mean, var, safety=0.15, var_scale=0.35, sla_mult=1.00)
1401 |         tw_det = DigitalTwin(problem, mean, [0.0] * n, safety=0.0, var_scale=0.0, sla_mult=1.00)
1402 |         tw_rob1 = DigitalTwin(problem, mean, var, safety=0.55, var_scale=0.85, sla_mult=1.00)
1403 |         tw_phi = DigitalTwin(problem, mean, var, safety=0.15, var_scale=0.35, sla_mult=1.75)
1404 |         tw_hi1 = DigitalTwin(problem, mean, var, safety=0.16, var_scale=0.38, sla_mult=2.80)
1405 |         tw_hi2 = DigitalTwin(problem, mean, var, safety=0.16, var_scale=0.38, sla_mult=4.50)
1406 | 
1407 |         starts = build_initial_starts(problem, mean, allowed)
1408 |         b_ex = min(starts, key=lambda k: FastSchedule(tw_exact, starts[k]).F)
1409 |         b_hi = min(starts, key=lambda k: FastSchedule(tw_hi1, starts[k]).F)
1410 | 
1411 |         s3_scale = 0.72 if need_wave2 else 0.84
1412 |         # (name, tw_sa, tw_polish, q0, sa_share, polish_share)
1413 |         sa_plan = [
1414 |             ("sa_exact", tw_exact, tw_exact, starts[b_ex], 0.098 * s3_scale, 0.025 * s3_scale),
1415 |             ("sa_det", tw_det, tw_det, starts["lpt_mct"], 0.088 * s3_scale, 0.023 * s3_scale),
1416 |             ("2ph_2.8", tw_hi1, tw_phi, starts[b_hi], 0.095 * s3_scale, 0.028 * s3_scale),
1417 |             ("2ph_4.5", tw_hi2, tw_phi, starts["edd_mct"], 0.095 * s3_scale, 0.028 * s3_scale),
1418 |             ("sa_rob1", tw_rob1, tw_rob1, starts["cg_bal"], 0.060 * s3_scale, 0.018 * s3_scale),
1419 |         ]
1420 |         cands: list[tuple[str, FastSchedule]] = [("first", first)]
1421 |         for fw1, qw1 in w1_kept:
1422 |             sc_w1d = FastSchedule(tw_det, qw1)
1423 |             sla_w1 = sc_w1d.sla_metric()
1424 |             sol_w1 = queues_to_solution(qw1, n)
1425 |             _update_best(fw1, sol_w1, sc_w1d.F + 0.23 * sla_w1)
1426 |             pareto_pool.append((fw1, sla_w1, sol_w1))
1427 |         for nm, tw_sa, tw_pl, q0, sa_sh, pol_sh in sa_plan:
1428 |             if not time_left(0.84):
1429 |                 break
1430 |             sc = run_sa(FastSchedule(tw_sa, q0), rng, ctx, time.process_time() + sa_sh * cpu_lim)
1431 |             if tw_pl is not tw_sa:
1432 |                 sc = FastSchedule(tw_pl, sc.queues)
1433 |             sc = deterministic_twin_polish(sc, ctx, time.process_time() + pol_sh * cpu_lim, max_passes=4)
1434 |             cands.append((nm, sc))
1435 | 
1436 |         eval_items = [sc.to_solution() + (idx,) for idx, (_, sc) in enumerate(cands[1:], 1)]
1437 |         out = evaluate_batch(eval_items)
1438 |         out += [(f, 0) for f, _ in f_first]
1439 |         best_phi_queues: list[list[int]] | None = None
1440 |         best_phi_val = math.inf
1441 |         if out:
1442 |             scored_s3 = []
1443 |             for f_val, idx in out:
1444 |                 sc_det = FastSchedule(tw_det, cands[idx][1].queues)
1445 |                 sla_v = sc_det.sla_metric()
1446 |                 tie_s = sc_det.F + 0.20 * sla_v
1447 |                 phi_v = f_val + 0.20 * sla_v
1448 |                 sol_v = cands[idx][1].to_solution()
1449 |                 _update_best(f_val, sol_v, tie_s)
1450 |                 pareto_pool.append((f_val, sla_v, sol_v))
1451 |                 scored_s3.append((f_val, tie_s, idx))
1452 |                 if phi_v < best_phi_val:
1453 |                     best_phi_val = phi_v
1454 |                     best_phi_queues = [list(q) for q in cands[idx][1].queues]
1455 |             scored_s3.sort(key=lambda x: (x[0], x[1]))
1456 |             f_cur, _, win_idx = scored_s3[0]
1457 |             cur = FastSchedule(tw_exact, cands[win_idx][1].queues)
1458 |             log["warm"] = (cands[win_idx][0], f_cur)
1459 |         else:
1460 |             f_cur = best["F"]
1461 |             cur = FastSchedule(tw_exact, first.queues)
1462 | 
```

#### Baris `L1463–L1658`

```python
1463 |         # ------------------------------------------------------------------
1464 |         # TAHAP 4 (Sisa FE): Digital-Twin-Guided Oracle Local Search
1465 |         # + Multi-Tier Combo Acceptance + Rank Compression + gVisor Pacing!
1466 |         # ------------------------------------------------------------------
1467 |         base_k = 10 if tight else (28 if n >= 800 else 20)
1468 |         t_p4_w0 = time.monotonic()
1469 |         fe_p4_0 = evaluate.used
1470 |         n_accept = 0
1471 |         final_sla_switched = False
1472 |         final_pareto_done = False
1473 | 
1474 |         def _sync_best_cur(f_val: float, sch_cur: FastSchedule) -> None:
1475 |             sc_d = FastSchedule(tw_det, sch_cur.queues)
1476 |             sla_d = sc_d.sla_metric()
1477 |             sol_d = sch_cur.to_solution()
1478 |             _update_best(f_val, sol_d, sc_d.F + 0.24 * sla_d)
1479 |             pareto_pool.append((f_val, sla_d, sol_d))
1480 | 
1481 |         # Deteksi model-mismatch (mis. hidden VM MIPS jitter): bila error prediksi > 2.5%,
1482 |         # tingkatkan eksplorasi oracle di Stage 4 & nonaktifkan Pareto override berbasis SLA_hat!
1483 |         model_gap = abs(f_cur - FastSchedule(tw_det, cur.queues).F) / max(1e-6, f_cur) if math.isfinite(f_cur) else 0.0
1484 |         n_rand_frac = 0.45 if model_gap > 0.025 else 0.22
1485 |         log["mgap"] = round(model_gap, 4)
1486 | 
1487 |         while evaluate.remaining > 0 and time_left(1.0) and ctx["movable"]:
1488 |             fe_frac = evaluate.used / max(1, problem.budget)
1489 |             wall_frac = (time.monotonic() - w0) / max(0.1, WALL_STOP * wall_lim)
1490 |             cpu_frac = (time.process_time() - t0) / max(0.1, CPU_STOP * cpu_lim)
1491 |             eff_prog = max(fe_frac, wall_frac, cpu_frac)
1492 | 
1493 |             # Adaptive Pure Phase-4 gVisor wall-time pacing
1494 |             k_fe = base_k
1495 |             p4_fe = evaluate.used - fe_p4_0
1496 |             p4_w = time.monotonic() - t_p4_w0
1497 |             if p4_fe >= 200 and p4_w >= 2.0:
1498 |                 rate = p4_fe / p4_w
1499 |                 rem_w = max(0.1, WALL_STOP * wall_lim - (time.monotonic() - w0))
1500 |                 proj_w = evaluate.remaining / max(1.0, rate)
1501 |                 if proj_w > rem_w * 2.0:
1502 |                     k_fe = min(96, base_k * 4)
1503 |                 elif proj_w > rem_w * 1.45:
1504 |                     k_fe = min(64, int(base_k * 2.5))
1505 |                 elif proj_w > rem_w * 1.12:
1506 |                     k_fe = min(40, int(base_k * 1.6))
1507 |             k_fe = max(4, min(k_fe, evaluate.remaining))
1508 | 
1509 |             # Final 12% progress: fokus SLA tie-break lebih tajam di surrogate
1510 |             if not final_sla_switched and eff_prog >= 0.88 and problem.deadline is not None:
1511 |                 final_sla_switched = True
1512 |                 tw_end = DigitalTwin(problem, mean, var, safety=0.15, var_scale=0.30, sla_mult=1.85)
1513 |                 cur = FastSchedule(tw_end, cur.queues)
1514 | 
1515 |             # Sapuan Final Pareto + Moore-Hodgson (8 FE @ eff_prog >= 0.86, SESUDAH checkpoint 50% FE!)
1516 |             if (
1517 |                 not final_pareto_done
1518 |                 and ((eff_prog >= 0.86 and fe_frac >= 0.51) or max(wall_frac, cpu_frac) >= 0.90)
1519 |                 and problem.deadline is not None
1520 |                 and evaluate.remaining >= 8
1521 |             ):
1522 |                 final_pareto_done = True
1523 |                 p_cands: list[tuple[list[int], list[int], list[list[int]]]] = []
1524 |                 # 1) 4 varian margin Moore-Hodgson pada jadwal pure-F terbaik saat ini
1525 |                 for mg in (0.86, 0.95, 1.00, 1.12):
1526 |                     qs_m = [
1527 |                         moore_hodgson_queue(cur.queues[j], cur.twin.deadline, mean, problem.mips[j], int(problem.pes[j]), mg)
1528 |                         for j in range(m)
1529 |                     ]
1530 |                     p_cands.append(queues_to_solution(qs_m, n) + (qs_m,))
1531 |                 # 2) Polish 2-opt tambahan pada juara Phi Stage 3 (memeras sisa fitness & SLA!)
1532 |                 if best_phi_queues is not None and time_left(0.96):
1533 |                     for tw_ref in (tw_phi, tw_exact):
1534 |                         sc_r = deterministic_twin_polish(
1535 |                             FastSchedule(tw_ref, best_phi_queues), ctx, time.process_time() + 0.022 * cpu_lim, max_passes=3
1536 |                         )
1537 |                         p_cands.append(sc_r.to_solution() + (sc_r.queues,))
1538 |                 # 3) Two-Phase singkat dari cur.queues (SA sla=3.8 -> Polish tw_phi) bila masih ada CPU
1539 |                 if time_left(0.95):
1540 |                     tw_hi_f = DigitalTwin(problem, mean, var, safety=0.16, var_scale=0.38, sla_mult=3.80)
1541 |                     sc_p = run_sa(
1542 |                         FastSchedule(tw_hi_f, cur.queues), rng, ctx, time.process_time() + 0.045 * cpu_lim, smooth0=2.5
1543 |                     )
1544 |                     sc_p = deterministic_twin_polish(
1545 |                         FastSchedule(tw_phi, sc_p.queues), ctx, time.process_time() + 0.020 * cpu_lim, max_passes=3
1546 |                     )
1547 |                     p_cands.append(sc_p.to_solution() + (sc_p.queues,))
1548 |                 p_out = evaluate_batch(p_cands)
1549 |                 for pf, qs_p in p_out:
1550 |                     sc_pd = FastSchedule(tw_det, qs_p)
1551 |                     sla_pd = sc_pd.sla_metric()
1552 |                     sol_pd = queues_to_solution(qs_p, n)
1553 |                     _update_best(pf, sol_pd, sc_pd.F + 0.24 * sla_pd)
1554 |                     pareto_pool.append((pf, sla_pd, sol_pd))
1555 |                     if pf < f_cur:
1556 |                         cur = FastSchedule(cur.twin, qs_p)
1557 |                         f_cur = pf
1558 |                         n_accept += 1
1559 | 
1560 |             pool_sz = max(k_fe * 3, min(84, k_fe * 4))
1561 |             neighbours: list[tuple[float, dict[int, tuple], dict[int, list[int]]]] = []
1562 |             for q_idx in range(pool_sz):
1563 |                 ch = _targeted_change(cur, rng, ctx) if (q_idx % 2 == 0) else _random_change(cur, rng, ctx)
1564 |                 if ch is not None:
1565 |                     f_t, st_t = cur.try_change(ch)
1566 |                     neighbours.append((f_t, st_t, ch))
1567 |             if not neighbours:
1568 |                 continue
1569 |             neighbours.sort(key=lambda x: x[0])
1570 |             n_rand = max(1, round(n_rand_frac * k_fe))
1571 |             chosen = neighbours[: max(1, k_fe - n_rand)]
1572 |             rest = neighbours[max(1, k_fe - n_rand) :]
1573 |             if rest and n_rand > 0:
1574 |                 chosen += rng.sample(rest, min(n_rand, len(rest)))
1575 | 
1576 |             out = evaluate_batch([cur.to_solution(nb[2]) + (nb,) for nb in chosen])
1577 |             if not out:
1578 |                 continue
1579 | 
1580 |             improving = [(fn, nb) for fn, nb in out if fn < f_cur]
1581 |             if improving:
1582 |                 improving.sort(key=lambda x: (x[0], x[1][0]))
1583 |                 best_fn, best_nb = improving[0]
1584 |                 applied_combo = False
1585 |                 if len(improving) >= 2 and evaluate.remaining > 0 and time_left(1.0):
1586 |                     combo_items = []
1587 |                     for cap in (2, 4, min(8, len(improving))):
1588 |                         if cap > len(improving):
1589 |                             continue
1590 |                         merged: dict[int, list[int]] = {}
1591 |                         used_vms: set[int] = set()
1592 |                         cnt = 0
1593 |                         for _, (_, _, ch_m) in improving[:cap]:
1594 |                             if not (used_vms & set(ch_m.keys())):
1595 |                                 merged.update(ch_m)
1596 |                                 used_vms.update(ch_m.keys())
1597 |                                 cnt += 1
1598 |                         if cnt >= 2:
1599 |                             combo_items.append(cur.to_solution(merged) + (merged,))
1600 |                     if combo_items:
1601 |                         c_out = evaluate_batch(combo_items)
1602 |                         if c_out:
1603 |                             c_best_f, c_merged = min(c_out, key=lambda x: x[0])
1604 |                             if c_best_f < best_fn:
1605 |                                 f_m, st_m = cur.try_change(c_merged)
1606 |                                 cur.apply(c_merged, st_m, f_m)
1607 |                                 f_cur = c_best_f
1608 |                                 _sync_best_cur(f_cur, cur)
1609 |                                 n_accept += 1
1610 |                                 applied_combo = True
1611 |                 if not applied_combo:
1612 |                     cur.apply(best_nb[2], best_nb[1], best_nb[0])
1613 |                     f_cur = best_fn
1614 |                     _sync_best_cur(f_cur, cur)
1615 |                     n_accept += 1
1616 |             else:
1617 |                 # Plateau walk aman pada 4 angka penting: perbarui juga best["sol"] saat DigitalTwin membaik!
1618 |                 ties = [(fn, nb) for fn, nb in out if fn == f_cur]
1619 |                 if ties:
1620 |                     ties.sort(key=lambda x: x[1][0])
1621 |                     fn, (F_tw, st_tw, ch_tw) = ties[0]
1622 |                     if F_tw < cur.F - 1e-9:
1623 |                         cur.apply(ch_tw, st_tw, F_tw)
1624 |                         _sync_best_cur(f_cur, cur)
1625 |                         n_accept += 1
1626 |         log["ls_acc"] = n_accept
1627 |     except BudgetExhausted:
1628 |         pass
1629 | 
1630 |     # Seleksi Akhir Sadar-Rubrik (0.60 Q + 0.15 K) berbasis Two-Phase Pareto Frontier:
1631 |     # Phi = F_oracle + 0.26 * SLA_hat dengan pagar aman dF <= 1.05% F* (nonaktif bila model_gap > 2.5%)!
1632 |     final_sol = best["sol"] if best["sol"] is not None else first.to_solution()
1633 |     if (
1634 |         problem.deadline is not None
1635 |         and pareto_pool
1636 |         and len(measured_set) >= int(0.35 * n)
1637 |         and log.get("mgap", 0.0) <= 0.025
1638 |     ):
1639 |         f_star = best["F"]
1640 |         max_trade = 0.0105 * f_star
1641 |         beta_k = 0.26
1642 |         eligible = [(f_v + beta_k * s_v, f_v, s_v, sol_v) for f_v, s_v, sol_v in pareto_pool if f_v <= f_star + max_trade]
1643 |         if eligible:
1644 |             eligible.sort(key=lambda x: (x[0], x[1]))
1645 |             pick_phi, pick_f, pick_s, pick_sol = eligible[0]
1646 |             final_sol = pick_sol
1647 |             log["pareto"] = (round(f_star, 4), round(pick_f, 4), round(pick_s, 4))
1648 | 
1649 |     print(
1650 |         f"[{ALGO}] {log} FE={evaluate.used}/{problem.budget} best={best['F']:.5g} "
1651 |         f"cpu={time.process_time() - t0:.2f}s/{cpu_lim:.0f}s wall={time.monotonic() - w0:.2f}s/{wall_lim:.0f}s",
1652 |         file=sys.stderr,
1653 |     )
1654 |     return final_sol
1655 | 
1656 | 
1657 | if __name__ == "__main__":
1658 |     run(solve)
```

---
