# 01 — Strategy Card Final & Verifikasi Klaim Terhadap Kode (`#203`)

> **Submission:** `#203` (`MultiTierID-MHSA-C6` · `Hybrid` · `96/100 · Grade A`)  
> **File Kode:** [`submissions/v06_multitier_id_mhsa_c6.py`](../submissions/v06_multitier_id_mhsa_c6.py) (`1.658` baris, `75,6 KB`)  
> **Tujuan Dokumen Ini:** Menyediakan teks Strategy Card yang 100% sinkron dengan isi kode aktual `#203` sekaligus **tabel bukti baris kode** untuk setiap klaim, sehingga tidak ada satu pun pernyataan di Strategy Card yang meleset saat dicek dosen.

---

## A. Teks Strategy Card Final (`MultiTierID-MHSA-C6`)

### 1. Ide Utama Algoritma
```text
MultiTierID-MHSA-C6 adalah algoritma hybrid 4-tahap (pure Python stdlib, tanpa numpy) hasil penggabungan Track A (M1) dan Track B (M2) Kelompok C-6:

1. Kalibrasi Empirical-Bayes 0-FE: membangun posterior awal (mean, var) tiap task secara deterministik dari est_length dan tabel kuantil publik calibration.json (20x51) tanpa memanggil evaluator, diikuti warm-start cepat (1 FE) dari portofolio konstruktif (EDD-MCT, LPT-MCT, SPT-MCT, Composite Greedy, dan min_cost saat ada cost_max).

2. 2-Wave, 3-Tier Cascade Duration Identification + Empty-Anchor VM (min_B == 0 mutlak): mengukur durasi aktual task lintas seluruh tier RAM secara bertingkat (SMALL 1-PE mips=500 -> MEDIUM 1-PE mips=1000 -> LARGE/XLARGE 2-PE dengan ballast LPT dari task terukur). Satu VM berkapasitas terkecil dikosongkan sebagai Empty-Anchor VM (queues[z_empty]=[]) sehingga min_B identik 0.0 pada base dan seluruh probe — menghilangkan bias DI (-17%/+24%) dan menekan galat median durasi menjadi 0.25%-1.06% melalui inversi Newton vektor-snapshot + 2 pass reinversi konsisten-diri 0-FE lintas tier. Pengukuran dibagi 2 gelombang (Wave 1 <= 9.4% FE + evaluasi SA sebelum checkpoint 10% FE; Wave 2 10%-24% FE pada tier tight sebelum 25% FE) dengan pra-filter 0-FE untuk task mini (sig_est < 0.0018).

3. Fast Incremental DigitalTwin + Two-Phase High-SLA SA -> Rubric-Phi Polish: model moment-aware inkremental O(n/m) dengan total inkremental & top-3 extrema O(1) menjalankan 5 run penuh pada 0 FE: 3 jangkar pure-F (sa_exact, sa_det, sa_rob1) dan 2 varian Two-Phase (SA ber-bobot SLA tinggi 2.8 & 4.5 untuk melewati barier diskrit deadline, lalu dipoles makespan & DI-nya pada bobot rubrik 1.75). Setiap run ditutup Exhaustive Deterministic Polish (best_relocate + Hot<->Cold 2-Opt Swap + Exact Per-VM Moore-Hodgson 1||sum U_j).

4. Oracle Local Search + Seleksi Akhir Sadar-Rubrik: sisa FE dipakai untuk pencarian lokal terpandu DigitalTwin (relocate, size-matched swap, targeted hot-VM/late-task rescue, per-VM Moore-Hodgson) dengan Multi-Tier Combo Acceptance, plateau walk sadar-tie_score pada 4 angka penting, deteksi otomatis model_gap > 2.5% (meningkatkan eksplorasi oracle dari 22% ke 45% bila ada hidden VM MIPS jitter), serta seleksi solusi akhir berbasis kurva Pareto terukur (Phi = F + 0.26*SLA_hat dengan pagar ketat dF <= 1.05% F*, otomatis nonaktif bila model_gap > 2.5%).
```

### 2. Pemakaian Evaluation Budget (FE) & Surrogate
```text
Alokasi budget FE dirancang sadar-checkpoint (10%, 25%, 50% FE):
- Tahap 1 memakai 1 FE untuk warm-start awal (anytime safety).
- Tahap 2A (Wave 1) dibatasi ketat di bawah 9.4% budget FE: pada tier normal (budget 12K-20K), 100% task terukur (3%-7% FE) selesai di Wave 1 diikuti evaluasi 5 kandidat Stage 3 sebelum checkpoint 10% FE. Pada tier tight (budget 1.5K-5K), Wave 1 mengukur task terberat dan mengevaluasi 2 kandidat Measured SA sebelum 10% FE, lalu Wave 2 melengkapi pengukuran + reinversi silang-gelombang 0-FE dan mengevaluasi 5 kandidat Stage 3 sebelum 25% FE.
- DigitalTwin inkremental menyaring pool kandidat (3x-4x batch_k, maks 84) pada 0 FE sebelum memanggil evaluate() secara batch (10 FE di tight, 20 FE di normal n<800, 28 FE di normal n>=800) dengan deduplikasi cache seen (0 FE duplikat) dan kompresi rank integer rapat per-VM (0..k-1) untuk memangkas payload JSON IPC ~40% di sandbox gVisor.
- Pacing batch_k adaptif mengukur laju murni Tahap 4 (p4_fe/p4_w) dan menskalakan batch_k hingga 96 bila proyeksi wall-time melebihi batas. Seluruh alur dilindungi BudgetExhausted, CPU guard 0.80*cpu_limit_s, dan wall-time guard 0.90*time_limit_s.
```

### 3. Penanganan Deadline (SLA), Cost Cap, & Constraint RAM
```text
1. Constraint RAM (100% feasible): seluruh konstruksi awal, pengukuran lintas tier RAM (SMALL/MEDIUM/LARGE/XLARGE), operator relocate, size-matched swap, Hot<->Cold 2-opt swap, dan pencarian lokal oracle hanya memilih VM dari problem.eligible_vms(i).
2. Deadline / SLA (Compliance K): di setiap VM diterapkan Exact Per-VM Moore-Hodgson (1||sum U_j beserta ekstensi 2-PE) saat inisialisasi, selama SA/polish, dan pada sapuan akhir (4 variasi margin 0.86..1.12). Varian Two-Phase High-SLA SA -> Rubric-Phi Polish + seleksi akhir sadar-rubrik (berpagar dF <= 1.05% F* dan guard model_gap <= 2.5%) memangkas keterlambatan secara konsisten tanpa mengorbankan kualitas Q maupun konsistensi S.
3. Cost Cap (cost_max) & Global Deadline (deadline_s): menyertakan jangkar zero-penalty min_cost saat cost_max aktif, penalti eksplisit lambda*over di konstruksi & DigitalTwin dengan cushion aman 0.997*cost_max agar fluktuasi <0.3% durasi tidak menimbulkan penalti biaya (terbukti pen=0.0000 pada stress-test S-CostCap), serta operator khusus pemindahan task dari VM termahal ke termurah saat tot_cost > 0.98*cost_max.
```

### 4. Deklarasi Penggunaan AI
- **Kategori:** `Memakai AI untuk menghasilkan sebagian kode`
- **Penjelasan Jujur:**
```text
Memakai asisten AI (Google Antigravity / Gemini) sebagai partner analisis komparatif antara pendekatan Track A (OP-CalHybrid-C6 #66) dan Track B (MeasuredSA-LS #161), perancangan mekanisme Empty-Anchor VM (min_B=0) + 3-Tier Cascade Duration Identification + Two-Phase High-SLA SA -> Rubric-Phi Polish, penulisan ulang pure Python stdlib tanpa numpy, serta verifikasi benchmark 18 run dan stress-test 5 skenario hidden ekstrem. Seluruh matematika, alur solve(), dan hasil ablasi telah kami uji, audit, dan pahami bersama oleh anggota tim untuk kesiapan ujian lisan.
```

---

## B. Matriks Bukti: Setiap Klaim Strategy Card → Baris Kode Eksak

Jika dosen bertanya *"Di baris mana fitur X diimplementasikan?"*, langsung tunjukkan tabel ini:

| Klaim di Strategy Card | Fungsi / Kelas di `v06_multitier_id_mhsa_c6.py` | Nomor Baris Eksak | Detail Implementasi |
| :--- | :--- | :---: | :--- |
| Kalibrasi Empirical-Bayes 0-FE | `RATIO_TABLE`, `calibrate_prior()` | `L61–L82`, `L88–L147` | Tabel `20×51` kuantil dari `calibration.json`, seed tetap `20261204`, interpolasi log-normal posterior `(mean, var)` |
| Portofolio konstruktif + `min_cost` | `build_initial_starts()`, `_build_mct_queues()`, `_build_composite_queues()` | `L632–L736` | 5–6 konstruksi (`edd_mct`, `lpt_mct`, `spt_mct`, `cg_bal`, `cg_cost`, + `min_cost` bila `cost_max` aktif) |
| 3-Tier Cascade Duration ID | `measure_tier_batch()`, `_invert_tier()` | `L742–L977` | `probe_vms` per level RAM unik (1-PE & MIPS terkecil), pra-filter `sig_est < 0.0018` (`L864`), 5 iterasi Newton (`L798`) |
| Empty-Anchor VM (`min_B ≡ 0`) | `z_empty` di `measure_tier_batch()` | `L884–L893` | Pilih 1 VM kapasitas terkecil yang boleh dikosongkan tanpa merusak kelayakan RAM task mana pun |
| Reinversi 0-FE konsisten-diri | `reinvert_list` di `measure_tier_batch()` | `L969–L975` | 2 pass ulang `_invert_tier()` memakai `mean` terbaru lintas seluruh tier tersimpan (`saved_tiers`) |
| 2-Wave Checkpoint-Aware | `fe_10_cap`, `need_wave2`, `fe_25_cap` di `solve()` | `L1349–L1392` | Wave 1 `<= 9.4% FE` + 2 SA (`L1375`) sebelum 10%; Wave 2 sampai `ceil(0.25*B) - 8` sebelum 25% |
| DigitalTwin $O(n/m)$ + Top-3 $O(1)$ | `DigitalTwin`, `FastSchedule.try_change()` | `L171–L534` | Total inkremental (`tot_B`, `tot_cost`, `tot_tard`, `tot_late`, `tot_fin`) + `c_top3/b_top3/b_bot3` |
| Soft-Makespan SA + Targeted Mix | `run_sa()`, `_random_change()`, `_targeted_change()` | `L1010–L1158` | `smooth0 = 5.0` meluruh kuadratik sampai `progress = 0.55`; 25% `_targeted_change` saat `progress > 0.35` |
| Hot↔Cold 2-Opt Swap + Polish | `deterministic_twin_polish()` | `L1161–L1245` | `best_relocate` → swap top-4 VM terpanas × bottom-6 VM terdingin (`L1196–L1234`) → `apply_moore_hodgson_all` |
| Exact Per-VM Moore-Hodgson | `moore_hodgson_queue()`, `apply_moore_hodgson_all()` | `L553–L620` | Urut EDD, jika terlambat buang job ber-`L` terbesar ke belakang (eksak 1-PE $1 \mid\mid \sum U_j$, ekstensi 2-PE) |
| Two-Phase High-SLA SA → Rubric-Φ | `sa_plan` di `solve()` (`2ph_2.8`, `2ph_4.5`) | `L1400–L1434` | SA di `sla_mult = 2.8 / 4.5` lalu polish 2-opt di `tw_phi` (`sla_mult = 1.75`) |
| Kompresi Rank Integer per-VM | `queues_to_solution()` | `L537–L547` | `prio[i] = pos` (`0..k-1`), memotong payload JSON ~40% tanpa mengubah jadwal CloudSim |
| FE Deduplication Cache | `seen`, `evaluate_batch()` | `L1295`, `L1308–L1325` | `hash((tuple(a), tuple(p)))` memastikan 0 FE terbuang untuk solusi duplikat |
| Multi-Tier Combo Acceptance | `combo_items` di Stage 4 | `L1585–L1610` | Gabungkan 2, 4, atau maks 8 move non-konflik (himpunan VM terpisah) dalam 1–3 FE |
| Plateau Walk Sadar-`tie_score` | `_update_best()`, `ties` di Stage 4 | `L1298–L1305`, `L1617–L1625` | Memperbarui `best["sol"]` saat `fit == best["F"]` tetapi skor DigitalTwin lebih rendah |
| Cushion `cost_max` (`0.997*Cmax`) | `DigitalTwin.compose()`, `_targeted_change()` | `L339–L342`, `L1054–L1060` | Penalti mulai aktif di `99,7%` `cost_max` + operator pindah dari VM termahal ke termurah |
| Auto-Guard `model_gap > 2.5%` | `model_gap`, `n_rand_frac` di `solve()` | `L1483–L1485`, `L1637` | Jika prediksi meleset `> 2,5%` (mis. *VM MIPS jitter*), eksplorasi acak naik ke 45% & Pareto override nonaktif |
| Seleksi Akhir Sadar-Rubrik | `final_sol` & `pareto_pool` | `L1630–L1647` | Pilih `min(F_oracle + 0.26 * SLA_hat)` dengan pagar `F_oracle <= 1.0105 * F*` |
| Guard CPU, Wall, & `BudgetExhausted` | `CPU_STOP`, `WALL_STOP`, `time_left()`, `try/except` | `L57–L58`, `L1289–L1290`, `L1627` | Berhenti aman di `80%` CPU / `90%` wall time, tangkap `BudgetExhausted`, log hanya ke `sys.stderr` (`L1652`) |

---

## C. Tips Menjawab Pertanyaan Tentang Penggunaan AI
1. **Jangan defensif dan jangan menutupi:** Di SOKA Judge, memakai AI dengan deklarasi jujur **sah 100%**.
2. **Tunjukkan bukti kepemilikan ilmiah:** Jelaskan proses iterasi nyata kelompok kita:
   - Mulai dari `#61` (`83/AB`) → bedah PDF 14 halaman `#66` (`85/AB`) → M2 temukan ballast measurement `#161` (`92/A`) → kita analisis kelemahan `#161` (error `-17%/+24%` dari `min_B`, task `>2GB` tak terukur, `E @ 10%` anjlok di tight, `K = 78.6`) → kita lakukan eksperimen ablasi lokal (6 putaran benchmark 18 run + 5 stress-test) → lahir `#203` (`96/A`)!
3. **Buktikan paham kode:** Mampu menjelaskan angka di kode (`0.997`, `3.5 * quantum`, `min_B == 0`, `beta_k = 0.26`, `mgap > 0.025`) secara logis dengan kata-kata sendiri.
