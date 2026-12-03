# Strategy Card — `MHS-CalHybrid-C6` (`v01`)

> **Kelompok:** `C-6`  
> **PIC Penyusun:** Anggota 1 — Rayhan Agnan Kusuma (`5027241102`)  
> **Berkas Solver:** [`submissions/v01_mhs_cal_hybrid_c6.py`](./v01_mhs_cal_hybrid_c6.py)  
> **Nama Algoritma (Form Submit):** `MHS-CalHybrid-C6`  
> **Kategori (Form Submit):** `Hybrid`  
> **Tujuan Submission:** *Early Graded Lock-In* saat Graded dibuka (**04 Des 2026 00:00 WIB**) untuk mengamankan hak pakai algoritma terhadap **Aturan Top 10** sekaligus memperoleh baseline skor resmi di 9 hidden instance.

---

## Teks Strategy Card Siap Salin (Ke Form Graded Run SOKA Judge)

### 1. Ide Utama Algoritma
**`MHS-CalHybrid-C6`** (*Moore-Hodgson & Online-Calibrated Surrogate Hybrid*) adalah algoritma hybrid 3-tahap berbasis Python standard library yang dirancang khusus untuk penjadwalan task heterogen (`SMALL`, `MEDIUM`, `LARGE`, `XLARGE`) di bawah ketidakpastian estimasi durasi:
- **Tahap 1 — Portofolio Konstruktif Multi-Objektif + Moore-Hodgson (`build_initial_pool`):** Membangkitkan kandidat deterministik (0 FE) dari baseline klasik (`EDD-MCT`, `Max-Min+EDD`, `Min-Min+EDD`, `LST-MCT`, `RAM-First`, dan `Min-Cost-RAM`) serta *Objective-Aware Composite Greedy* yang mempertimbangkan trade-off biaya per MI (`SMALL`/`MEDIUM` jauh lebih hemat daripada `LARGE`/`XLARGE`), makespan, load balance (`DI`), dan `SLA`. Untuk pengurutan intra-VM (`prio`), kami menerapkan algoritma **Moore-Hodgson ($1 \mid\mid \sum U_j$) berbasis *deadline-anchored*** agar task heavy-tail raksasa tidak memblokir puluhan task pendek melewati deadline.
- **Tahap 2 — Fast Incremental Polish & Online 4-Bin Calibration:** Menjalankan *coordinate descent* inkremental $O(n/m)$ via `FastSurrogate` (menghitung ulang hanya 2 VM terdampak saat `relocate`/`swap`, jauh lebih cepat dari `problem.surrogate()` penuh $O(n \log n)$) sebelum checkpoint **10% FE**, lalu memilih kurva koreksi overestimasi panjang task (`4-bin` berbasis kuantil `est_length`) secara otomatis (**0 FE**) berdasarkan korelasi peringkat (*Spearman*) dan MAE terhadap arsip evaluasi aktual `evaluate()`.
- **Tahap 3 — Adaptive Surrogate-Guided + Direct-Oracle Tier/Priority Search & Combo Acceptance:** Mengombinasikan saringan cepat `FastSurrogate` terkalibrasi, *Ruin-and-Recreate ILS bursts* (1 FE per solusi hasil perturbasi + polish), *Direct-Oracle Tier-Shift* (pindah antar tier VM), *Intra-VM Priority Rescue* langsung di evaluator aktual (menangani task yang durasi aktualnya sangat berbeda dari estimasi), serta **Combo Acceptance** (menggabungkan beberapa move non-konflik yang sama-sama membaik dalam satu batch secara simultan).

### 2. Strategi Pemakaian Evaluation Budget (FE) & Surrogate
- **Warm-Start Cepat untuk Efficiency (`E` @ 10%, 25%, 50% FE):** Sekitar 30 kandidat unik dari `build_initial_pool` dievaluasi pada batch pertama (~1–2% FE), diikuti polish deterministik & sweep prioritas (< 8% FE), sehingga kualitas solusi sudah melampaui anchor *Best Heuristic* bahkan sebelum checkpoint 10% FE tercapai.
- **FE Deduplication Cache (`seen`):** Setiap kombinasi `(assign, prio)` dicatat dalam hash set `seen` sebelum dikirim ke `evaluate()`, sehingga **0 FE terbuang** untuk jadwal duplikat.
- **Surrogate Terkalibrasi + Anti Blind-Spot:** `FastSurrogate` dipakai untuk menyaring 32–64 tetangga secara gratis ($O(n/m)$) sebelum memilih top-$k$ kandidat ke `evaluate()`. Untuk mengatasi selisih estimasi vs durasi aktual, kami melakukan kalibrasi 0-FE atas beberapa kurva shrinkage overestimasi job pendek, merotasi prior saat stall, dan menyisipkan *Direct-Oracle Probing* (adaptif terhadap rasio `budget/n`: lebih hemat di tier *tight* `5n`, lebih agresif di tier *normal* `20n`, serta mengecilkan `pool_size` saat `n ≥ 900` agar 100% FE selesai jauh di bawah `cpu_limit_s`).
- **Guard Waktu & Budget:** Seluruh loop dilindungi `try ... except BudgetExhausted:`, guard `time.process_time() < 0.78 * problem.cpu_limit_s`, serta guard wall-time `0.93 * problem.time_limit_s`.

### 3. Penanganan Deadline (SLA), Cost Cap, & Constraint RAM
- **Constraint RAM (100% Feasible):** Seluruh operasi konstruksi, relocate, swap, dan ILS hanya memilih VM dari daftar `problem.eligible_vms(i)` (termasuk pengurutan `RAM-First` bagi task dengan pilihan VM paling sedikit).
- **Penanganan Deadline / SLA (`Compliance K`):**
  1. Urutan `prio` dalam tiap VM dijaga dengan **Deadline-Anchored Moore-Hodgson** (task *on-time* memakai `deadline` asli `dl[i]`, task panjang pemicu keterlambatan di-offset ke ekor antrean, dan setiap task yang berpindah VM otomatis di-reset `prio[i] = dl[i]` agar tepat di posisi EDD di VM barunya).
  2. Operator khusus *late-task rescue* memindahkan task terlambat ke VM lebih cepat/ringan, ditambah *Intra-VM Priority Rescue* langsung di oracle.
  3. **4-Significant-Digit Violation Tie-Breaking:** Karena evaluator membulatkan fitness ke 4 angka penting, bila `res.fitness == best_f`, solver tetap menerima kandidat yang menurunkan estimasi `violation = SLA + λ·penalty` (`Compliance K` naik tanpa mengorbankan `Q`).
- **Penanganan Cost Cap (`cost_max`) & Global Deadline (`deadline_s`):**
  - Portofolio awal menyertakan kandidat `min_cost_ram` (biaya terendah per MI yang RAM-eligible) sebagai jangkar zero-penalty.
  - *Composite Greedy* dan `FastSurrogate` menyertakan penalti eksplisit `λ·(cost - cost_max)/cost_max` dan `λ·(M - deadline_s)/deadline_s`, dan saat `tot_cost > cost_max`, `_deterministic_polish` otomatis memprioritaskan pemindahan task berbiaya tertinggi ke VM lebih murah (`SMALL`/`MEDIUM`).

### 4. Deklarasi Penggunaan AI
- **Tingkat Penggunaan:** **Konsep, Debug, dan Menulis Sebagian Kode** *(menggunakan asisten AI sebagai partner diskusi perancangan algoritma, pemecahan bottleneck CPU pada surrogate inkremental, dan debugging penanganan prioritas Moore-Hodgson)*.
- **Verifikasi & Pemahaman Tim:** Seluruh ide, rumus fitness/CPMK, eksperimen benchmark lokal 18 run (`tools/benchmark.py`), hasil diagnosis per instance, dan mekanisme setiap blok fungsi dalam `v01_mhs_cal_hybrid_c6.py` telah diuji, dianalisis, dan dipahami oleh tim Kelompok C-6 serta siap dijelaskan pada ujian lisan.

---

## Ringkasan Verifikasi Lokal (`v01_mhs_cal_hybrid_c6.py`)

- **Benchmark 6 Public Instances × 3 Seeds (18 Run):** tervalidasi mencapai **Grade A (≥ 86)** dengan **Consistency `S = 100.0`** di semua 6 instance.
- **Hidden-Instance Stress Test:** lulus `S-1000-N` (`n=1000, m=64, 20.000 FE`), `S-CostCap` (`cost_max` + `deadline_s` + RAM `512–8192 MB`, `penalty = 0.0`, `sla_violations = 0`), dan `S-NoDL` (`deadline=None`, `penalty = 0.0`).
- **Ukuran Berkas:** `< 45 KB` (batas maksimum `1 MB`), pure Python standard library, log hanya ke `sys.stderr`.
