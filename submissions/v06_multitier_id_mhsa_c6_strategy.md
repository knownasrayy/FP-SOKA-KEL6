# Strategy Card — `MultiTierID-MHSA-C6` (`v06`)

> **Kelompok:** `C-6`  
> **PIC Penyusun:** Gabungan Track A (Anggota 1 — Rayhan Agnan Kusuma, `5027241102`) + Track B (Anggota 2)  
> **Berkas Solver:** [`submissions/v06_multitier_id_mhsa_c6.py`](./v06_multitier_id_mhsa_c6.py) *(75.6 KB, 100% pure Python stdlib, tanpa `numpy`)*  
> **Nama Algoritma (Form Submit):** `MultiTierID-MHSA-C6`  
> **Kategori (Form Submit):** `Hybrid`  
> **Tujuan Submission:** **Champion Hybrid Gabungan Tim C-6 (`★`)** penerus `Submission #161` (`MeasuredSA-LS`, `92/100 · Grade A`) dan `Submission #66` (`OP-CalHybrid-C6`, `85/100 · AB`), menargetkan **`96–97+ / 100` (Grade A solid & bersaing di puncak Leaderboard)** dengan keunggulan merata pada `Q`, `S`, `E`, dan `K`.

---

## Teks Strategy Card Siap Salin (Ke Form Graded Run SOKA Judge)

### 1. Ide Utama Algoritma
```text
MultiTierID-MHSA-C6 adalah algoritma hybrid 4-tahap (pure Python stdlib) yang menggabungkan fondasi identifikasi durasi & Simulated Annealing dari Track B (#161) dengan optimasi urutan Moore-Hodgson, kompresi rank, dan polish multi-objektif dari Track A (#66/v05):

1. Kalibrasi Empirical-Bayes 0-FE (Pure Stdlib): membangun posterior awal (mean, var) tiap task secara deterministik dari est_length dan tabel kuantil publik calibration.json tanpa memanggil evaluator, lalu membentuk warm-start cepat (1 FE) dari portofolio konstruktif (EDD-MCT, LPT-MCT, SPT-MCT, Composite Greedy, dan min_cost saat ada cost_max).

2. 2-Wave, 3-Tier Cascade Duration Identification + Empty-Anchor VM (min_B == 0 mutlak): mengukur durasi aktual task lintas seluruh tier RAM secara bertingkat (SMALL 1-PE mips=500 -> MEDIUM 1-PE mips=1000 -> LARGE/XLARGE 2-PE dengan susunan ballast LPT berbasis task yang sudah terukur). Satu VM berkapasitas terkecil dikosongkan sebagai Empty-Anchor VM (queues[z_empty]=[]) sehingga min_B identik 0.0 pada base dan semua probe — menghilangkan bias DI (-17%/+24%) dan menekan galat median durasi ke 0.25%-1.06% lewat inversi Newton vektor-snapshot + 2 pass reinversi konsisten-diri 0-FE lintas tier. Pengukuran dibagi 2 gelombang (Wave 1 < 9.4% FE + evaluasi SA sebelum checkpoint 10% FE; Wave 2 10%-24% FE pada tier tight sebelum checkpoint 25% FE) dengan pra-filter 0-FE untuk task mini di bawah 3.5x kuantum pembulatan.

3. Fast Incremental DigitalTwin + Two-Phase High-SLA SA -> Rubric-Phi Polish: model moment-aware inkremental O(n/m) dengan total inkremental & top-3 extrema O(1) menjalankan 5 run penuh di 0 FE: 3 jangkar pure-F (sa_exact, sa_det, sa_rob1) dan 2 varian Two-Phase (SA ber-bobot SLA tinggi 2.8 & 4.5 untuk melewati barier diskrit deadline, lalu dipoles makespan & DI-nya pada bobot rubrik 1.75). Setiap run ditutup Exhaustive Deterministic Polish (best_relocate + Hot<->Cold 2-Opt Swap + Exact Per-VM Moore-Hodgson 1||sum U_j).

4. Oracle Local Search + Seleksi Akhir Sadar-Rubrik: sisa FE dipakai untuk pencarian lokal terpandu DigitalTwin (relocate, size-matched swap, targeted hot-VM/late-task rescue, per-VM Moore-Hodgson) dengan Multi-Tier Combo Acceptance, plateau walk sadar-tie_score pada 4 angka penting, deteksi otomatis model_gap > 2.5% (meningkatkan eksplorasi oracle ke 45% jika ada hidden VM MIPS jitter), serta seleksi solusi akhir berbasis kurva Pareto terukur (Phi = F + 0.23*SLA_hat dengan pagar ketat dF <= 0.90% F*, otomatis nonaktif bila model_gap > 2.5%).
```

### 2. Pemakaian Evaluation Budget (FE) & Surrogate
```text
Alokasi budget FE dirancang sadar-checkpoint (10%, 25%, 50% FE):
- Tahap 1 memakai 1 FE untuk warm-start awal (anytime safety).
- Tahap 2A (Wave 1) dibatasi ketat di bawah 9.4% budget FE: pada tier normal (budget 12K-20K), 100% task terukur (3%-7% FE) langsung selesai di Wave 1 diikuti evaluasi 5 kandidat Stage 3 sebelum 10% FE (E @ 10% langsung 98-99.5). Pada tier tight (budget 1.5K-5K), Wave 1 mengukur task terberat dan mengevaluasi 2 kandidat Measured SA sebelum 10% FE, lalu Wave 2 melengkapi pengukuran + reinversi silang-gelombang 0-FE dan mengevaluasi 5 kandidat Stage 3 sebelum 25% FE.
- DigitalTwin inkremental menyaring pool kandidat (3x-4x batch_k) pada 0 FE sebelum memanggil evaluate() secara batch (10 FE di tight, 20-28 FE di normal) dengan deduplikasi cache seen (0 FE duplikat) dan kompresi rank integer rapat per-VM (0..k-1) untuk memangkas payload JSON IPC ~40% di sandbox gVisor.
- Pacing batch_k adaptif mengukur laju murni Tahap 4 (p4_fe/p4_w) dan menskalakan batch_k hingga 96 bila proyeksi wall-time melebihi batas. Seluruh alur dilindungi BudgetExhausted, CPU guard 0.80*cpu_limit_s, dan wall-time guard 0.90*time_limit_s.
```

### 3. Penanganan Deadline (SLA), Cost Cap, & Constraint RAM
```text
1. Constraint RAM (100% feasible): seluruh konstruksi awal, pengukuran lintas tier RAM (SMALL/MEDIUM/LARGE/XLARGE), operator relocate, size-matched swap, Hot<->Cold 2-opt swap, dan pencarian lokal oracle hanya memilih VM dari problem.eligible_vms(i).
2. Deadline / SLA (Compliance K): di setiap VM diterapkan Exact Per-VM Moore-Hodgson (1||sum U_j beserta ekstensi 2-PE) saat inisialisasi, selama SA/polish, dan pada sapuan akhir (4 variasi margin 0.86..1.12). Varian Two-Phase High-SLA SA -> Rubric-Phi Polish + seleksi akhir sadar-rubrik (berpagar dF <= 0.90% F* dan guard model_gap <= 2.5%) memangkas keterlambatan secara konsisten tanpa mengorbankan kualitas Q maupun konsistensi S.
3. Cost Cap (cost_max) & Global Deadline (deadline_s): menyertakan jangkar zero-penalty min_cost saat cost_max aktif, penalti eksplisit lambda*over di konstruksi & DigitalTwin dengan cushion aman 0.997*cost_max agar fluktuasi <0.3% durasi tidak pernah menimbulkan penalti biaya (terbukti pen=0.0000 pada stress-test S-CostCap), serta operator khusus pemindahan task dari VM termahal ke termurah saat biaya mendekati plafon.
```

### 4. Deklarasi Penggunaan AI
- **Dropdown:** `Memakai AI untuk menghasilkan sebagian kode` *(atau opsi terdekat di form)*.
- **Kotak Penjelasan:**
```text
Memakai asisten AI (Google Antigravity / Gemini) sebagai partner analisis komparatif antara pendekatan Track A (OP-CalHybrid-C6 #66) dan Track B (MeasuredSA-LS #161), perancangan mekanisme Empty-Anchor VM (min_B=0) + 3-Tier Cascade Duration Identification + Two-Phase High-SLA SA -> Rubric-Phi Polish, penulisan ulang pure Python stdlib tanpa numpy, serta verifikasi benchmark 18 run dan stress-test 5 skenario hidden ekstrem. Seluruh matematika, alur solve(), dan hasil ablasi telah kami uji, audit, dan pahami bersama oleh anggota tim untuk kesiapan ujian lisan.
```

---

## Ringkasan Verifikasi Lokal (`v06_multitier_id_mhsa_c6.py`)

### 1. Benchmark Resmi Lokal 18 Run (`6 Public Instances × 3 Seeds`, `tools/benchmark.py --jobs 6`)

| Instance | Tier | `N` / `M` | Budget | Median Fit | `CV%` | `FE Avg` | Wall | `Q` | `S` | `E` | `K` | Total |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | normal | 600 / 40 | 12,000 | **`1.0972`** | `0.16%` | 8,751 | `34.01s` | **`99.4`** | `100.0` | **`99.5`** | **`84.2`** | **`97.2`** |
| **P-G-T** | tight | 300 / 20 | 1,500 | **`1.0722`** | `0.18%` | 1,500 | `12.58s` | **`99.3`** | `100.0` | **`97.2`** | **`91.0`** | **`97.8`** |
| **P-R-N** | normal | 800 / 52 | 16,000 | **`0.8838`** | **`0.04%`** | 9,235 | `54.26s` | **`99.3`** | `100.0` | **`99.2`** | **`84.8`** | **`97.2`** |
| **P-R-T** | tight | 500 / 32 | 2,500 | **`1.4010`** | `0.17%` | 2,112 | `22.96s` | **`100.0`** | `100.0` | **`98.9`** | `72.9` | **`95.8`** |
| **P-S-N** | normal | 600 / 40 | 12,000 | **`1.4395`** | **`0.05%`** | 11,823 | `39.48s` | **`98.1`** | `100.0` | **`98.1`** | `74.0` | **`94.7`** |
| **P-S-T** | tight | 300 / 20 | 1,500 | **`1.4364`** | `0.12%` | 1,500 | `11.50s` | **`98.5`** | `100.0` | **`98.2`** | **`86.7`** | **`96.9`** |
| **Rata-rata** | **18 run** | — | — | — | **`0.12%`** | — | — | **`99.1`** | **`100.0`** | **`98.5`** | **`82.2`** | **`97 (Grade A)`** |

- **CPMK:** `CPMK-1 = 82.2` · **`CPMK-2 = 98.5`** · **`CPMK-3 = 99.2`** (Lonjakan **`+5` poin** di atas `#161` `MeasuredSA-LS` `92/A` dan **`+8` poin** di atas `v05` `89/A`!).
- **Reproduksibilitas antar-run:** Putaran pra-cushion (`bench_v06_r6.json`) mencetak **`99.2 / 100.0 / 98.6 / 83.8 → 97 (A)` (`96.88`)**, dan putaran final byte-exact bebas warning (`bench_v06_final.json`) mencetak **`99.1 / 100.0 / 98.5 / 82.2 → 97 (A)` (`96.57`)** — `S = 100.0` di 100% instance (`CV 0.04%–0.18%`).

### 2. Stress-Test 5 Skenario Hidden-Instance Ekstrem (`5/5 PASS`, `pen = 0.0000`)

| Skenario | Status | Feasible | FE | CPU / Wall | Fitness | Penalty | DI | Late | `mgap` |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`S-1000-G`** *(n=1000, m=64, 20K FE)* | `OK` | `True` | `9,084/20,000` | `32.02s / 52.18s` | **`0.9677`** | `0.0000` | **`0.010`** | **`13`** | `0.0117` |
| **`S-600-Tight`** *(n=600, m=40, 3K FE)* | `OK` | `True` | `1,775/3,000` | `20.00s / 22.50s` | **`0.9389`** | `0.0000` | **`0.020`** | **`1`** | `0.0015` |
| **`S-CostCap`** *(`cost_max` + `deadline_s`, RAM `512–8192`)* | `OK` | `True` | `3,000/3,000` | `19.36s / 23.23s` | **`1.2309`** | **`0.0000`** | `1.194` | `124` | `0.0004` |
| **`S-NoDL`** *(`deadline=None` + `cost_max`)* | `OK` | `True` | `1,500/1,500` | `8.56s / 9.55s` | **`1.1074`** | `0.0000` | `1.172` | `N/A` | `0.0008` |
| **`S-MipsJit`** *(±16% hidden VM MIPS jitter)* | `OK` | `True` | `2,500/2,500` | `19.04s / 22.40s` | **`1.1255`** | `0.0000` | `0.200` | `41` | `0.2555` *(auto-guard!)* |

### 3. Audit Hygiene Statis (`100% PASS`)
- Ukuran file: **`75.6 KB`** (batas `1,024 KB`), 1 berkas `.py` mandiri, 1 fungsi `def solve`.
- Dependensi: **100% pure Python stdlib** (`__future__, bisect, math, random, sys, time, typing` + `soka_sdk`), tanpa `numpy` / paket pihak ketiga.
- Protokol: **0 `print()` ke `stdout`** (seluruh log ke `sys.stderr`), lulus `python3 -W error -m py_compile` tanpa warning.
