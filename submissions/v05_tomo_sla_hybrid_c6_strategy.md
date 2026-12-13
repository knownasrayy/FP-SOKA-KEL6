# Strategy Card — `TomoSLA-Hybrid-C6` (`v05`)

> **Kelompok:** `C-6`  
> **PIC Penyusun:** Anggota 1 — Rayhan Agnan Kusuma (`5027241102`) *(Champion Hybrid — Iterasi Pasca-Graded #66)*  
> **Berkas Solver:** [`submissions/v05_tomo_sla_hybrid_c6.py`](./v05_tomo_sla_hybrid_c6.py) *(104.9 KB, pure stdlib)*  
> **Nama Algoritma (Form Submit):** `TomoSLA-Hybrid-C6`  
> **Kategori (Form Submit):** `Hybrid`  
> **Tujuan Submission:** Kandidat **Champion Final (`★`)** penerus `Submission #66` (`OP-CalHybrid-C6`, `85/100 · AB`) yang memperbaiki seluruh 4 bottleneck empiris dari laporan PDF 14 halaman `#66` untuk menembus **Grade A (88–90+)** di server.

---

## Teks Strategy Card Siap Salin (Ke Form Graded Run SOKA Judge)

### 1. Ide Utama Algoritma
```text
TomoSLA-Hybrid-C6 adalah evolusi hybrid 3-tahap (pure Python stdlib) dari OP-CalHybrid-C6 (#66) yang memadukan portofolio konstruktif Moore-Hodgson, FastSurrogate inkremental O(n/m) dengan cache top-3 extrema O(1), Progress-Aware Exact-Slack Batched Oracle Tomography + Simultaneous Multi-VM Ceiling Shave, Deterministic Phase-2 + Diverse-Elite Memetic Crossover, serta Final Pareto-Rubric Compliance Polish.

Tahap 1 membangkitkan portofolio deterministik (0 FE) lintas baseline klasik (min_cost_ram, EDD-MCT, Max-Min, Min-Min, LST-MCT, RAM-First) dan Objective-Aware Composite Greedy pada 6 profil bobot serta prior koreksi estimasi shrinkage maupun dua-arah (over_tail, under_tail) berpasangan dengan Deadline-Anchored Moore-Hodgson, diikuti kalibrasi 0-FE (Spearman + MAE).

Tahap 2 menjalankan fast 3-pass incremental polish dan 2 kandidat VM-Cluster Crossover + Lamarckian Memetic Repair secara deterministik (seed tetap) agar kualitas tinggi tercapai sebelum checkpoint 10% FE tanpa menambah varians antar-seed.

Tahap 3 menggabungkan 67% Surrogate-Screened (termasuk DI-Balancer gratis 0-FE) dan 33% Direct-Oracle (Tier-Shift, Intra-VM Priority Rescue + Per-VM Moore-Hodgson, Cross-VM Swap, Cost Downgrade, Blocker Rescue + Multi-Tier Combo Acceptance). Untuk memecah flat minimax ceiling di seluruh tier dan ukuran instance, solver menjalankan Progress-Aware Exact-Slack Batched Oracle Tomography (berbasis kemajuan efektif max(fe_frac, wall_frac, cpu_frac)): 1 batch Tail-Add-Probe (m-1 FE, donor di ekor -> nol kerusakan SLA kolateral) untuk merekonstruksi slack riil tiap VM dalam detik seragam (1-PE & 2-PE) dengan retry donor otomatis jika n_ceil=0 serta skip otomatis pada instance ber-DI sangat rata (<0.13), diikuti 1 batch Simultaneous Multi-VM Ceiling Shave ber-repair Moore-Hodgson 0-FE. Saat stall, ILS Ruin-and-Recreate dipadukan dengan Diverse-Elite Memetic Crossover (arsip 5 elite berjarak Hamming >= n/25).
```

### 2. Pemakaian Evaluation Budget (FE) & Surrogate
```text
Budget FE dialokasikan ke 3 fase: ~34 FE portofolio awal, ~30-60 FE polish & crossover deterministik (< 8% FE untuk mendongkrak Efficiency E @ 10%), dan sisanya untuk loop pencarian adaptif.

FastSurrogate mengevaluasi setiap kandidat secara inkremental O(n/m) dengan cache top-3 extrema O(1) dan single-source scan (best_relocate_for_task), menyaring ~32-54 kandidat per batch (8 FE di tight, 16-20 FE di normal) sebelum memanggil evaluate(). Pada batas antarmuka evaluate(), prio dikompres secara inkremental menjadi rank integer rapat per-VM (0..k-1) yang bit-for-bit identik di Oracle & CloudSim Plus, memangkas payload JSON 36%-43% sekaligus mempercepat cache deduplikasi seen (0 FE duplikat).

Untuk mengatasi keterbatasan wall-time gVisor pada n=600..1000, solver mengukur kecepatan murni Phase 3 (p3_fe/p3_w sejak >= 260 FE & >= 3s) dan menskalakan batch_k secara adaptif hingga 104 (dalam batas max_batch=256) hanya bila proyeksi wall-time melampaui wall_safe. Penjadwalan milestone Tomography, sapuan akhir, dan compliance polish memakai kemajuan efektif max(fe_frac, wall_frac, cpu_frac) sehingga tetap tereksekusi meski wall-time habis sebelum budget FE. Seluruh solver dilindungi BudgetExhausted, guard CPU 0.82*cpu_limit_s, dan guard wall-time 0.94*time_limit_s.
```

### 3. Penanganan Deadline (SLA), Cost Cap, & Constraint RAM
```text
1. Constraint RAM (100% feasible): seluruh konstruksi (termasuk RAM-First), relocate, swap, tomography ceiling-shave, ILS, crossover, dan late-task rescue hanya memilih VM dari problem.eligible_vms(i).
2. Deadline / SLA (Compliance K): menggabungkan Deadline-Anchored Moore-Hodgson (reset otomatis prio[i]=dl[i] saat pindah VM + repair 0-FE pada VM tujuan ceiling-shave), Intra-VM Priority Rescue + Per-VM Moore-Hodgson, pelacakan confirmed_blockers, 1-PE 4-sig-digit Quantization Stacking (menggabungkan beberapa move tie intra-VM 1-PE dalam 1 FE agar penurunan sub-kuantisasi menembus batas pembulatan 0.001), serta Final Compliance Mode pada eff_prog >= 92% yang mengunci prior non-shrinkage (raw / under_tail, tidak terbutakan u035/u050) + sapuan Moore-Hodgson akhir & Late-Task Rescue lintas raw/under_tail dengan evaluasi Pareto-rubric ketat.
3. Cost Cap (cost_max) & Global Deadline (deadline_s): menyertakan jangkar zero-penalty min_cost_ram di portofolio awal, penalti eksplisit lambda*(cost-cost_max)/cost_max dan lambda*(M-deadline_s)/deadline_s di konstruksi & FastSurrogate, serta prioritas pemindahan task berbiaya tinggi saat tot_cost > cost_max.
```

### 4. Deklarasi Penggunaan AI
- **Dropdown:** `Memakai AI untuk menghasilkan sebagian kode` *(atau opsi terdekat di form)*.
- **Kotak Penjelasan:**
```text
Memakai asisten AI (Google Antigravity / Gemini) sebagai partner analisis laporan PDF 14 halaman Submission #66 (9 hidden instance), perancangan mekanisme Progress-Aware Oracle Tomography, Pure Phase-3 wall-rate pacing, 1-PE 4-sig-digit Quantization Stacking, dan un-shrunk Final Compliance Rescue, serta pengujian benchmark 18 run dan stress-test 5 skenario ekstrem. Seluruh logika, hasil ablasi A/B lokal (89/A, Q=89.8, S=99.7, E=86.4), dan alur setiap blok kode telah kami tinjau, uji, dan pahami sendiri untuk ujian lisan.
```

---

## Ringkasan Verifikasi Lokal (`v05_tomo_sla_hybrid_c6.py`)

### 1. Benchmark Resmi Lokal 18 Run (`6 Public Instances × 3 Seeds`, `tools/benchmark.py --jobs 6`)

| Instance | Tier | `N` / `M` | Budget | Median Fit | `CV%` | `FE Avg` | Wall | `Q` | `S` | `E` | `K` | Total |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | normal | 600 / 40 | 12,000 | `1.1365` | `0.40%` | 12,000 | `23.71s` | **`88.7`** | `100.0` | **`86.6`** | `78.0` | **`87.9`** |
| **P-G-T** | tight | 300 / 20 | 1,500 | `1.1172` | `0.57%` | 1,500 | `1.74s` | `89.4` | `98.4` | `80.2` | `75.9` | **`86.9`** |
| **P-R-N** | normal | 800 / 52 | 16,000 | **`0.9101`** | **`0.12%`** | 16,000 | `41.83s` | **`92.8`** | `100.0` | **`88.6`** | **`88.1`** | **`92.2`** |
| **P-R-T** | tight | 500 / 32 | 2,500 | `1.4353` | `0.06%` | 2,500 | `5.10s` | `83.7` | `100.0` | `82.0` | `71.9` | **`83.3`** |
| **P-S-N** | normal | 600 / 40 | 12,000 | `1.4745` | `0.27%` | 12,000 | `22.62s` | **`90.2`** | `100.0` | **`89.0`** | `71.1` | **`88.1`** |
| **P-S-T** | tight | 300 / 20 | 1,500 | `1.4579` | `0.39%` | 1,500 | `1.89s` | **`93.9`** | `100.0` | `91.7` | `84.4` | **`92.8`** |
| **Rata-rata** | **18 run** | — | — | — | **`0.30%`** | **100%** | — | **`89.8`** | **`99.7`** | **`86.4`** | **`78.2`** | **`89 (Grade A)`** |

- **CPMK:** `CPMK-1 = 78.2` · **`CPMK-2 = 86.4`** · **`CPMK-3 = 91.2`** (Rekor tertinggi di seluruh eksperimen!).

### 2. Stress-Test 5 Skenario Hidden-Instance Ekstrem (`5/5 OK`, `100% FE`, `pen = 0.0000`)

| Skenario | Status | Feasible | FE | CPU / Wall | Fitness | Penalty | DI | Late |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`S-1000-G`** *(n=1000, m=64, 20K FE)* | `OK` | `True` | `20,000/20,000` | `21.91s / 68.57s` | `1.0264` | `0.0000` | `0.239` | `26` |
| **`S-600-Tight`** *(n=600, m=40, 3K FE)* | `OK` | `True` | `3,000/3,000` | `3.31s / 8.92s` | **`0.9956`** | `0.0000` | `0.264` | `20` |
| **`S-CostCap`** *(`cost_max` + `deadline_s`)* | `OK` | `True` | `3,000/3,000` | `3.62s / 9.37s` | **`1.2723`** | `0.0000` | `1.239` | `150` |
| **`S-NoDL`** *(`deadline=None` + `cost_max`)* | `OK` | `True` | `1,500/1,500` | `0.79s / 2.41s` | **`1.1254`** | `0.0000` | `1.124` | `N/A` |
| **`S-MipsJit`** *(±16% hidden VM MIPS jitter)* | `OK` | `True` | `2,500/2,500` | `3.09s / 7.95s` | `1.1042` | `0.0000` | `0.197` | **`12`** |
