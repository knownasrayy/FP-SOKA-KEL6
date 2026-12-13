# Strategy Card — `OP-CalHybrid-C6` (`v02`)

> **Kelompok:** `C-6`  
> **PIC Penyusun:** Anggota 1 — Rayhan Agnan Kusuma (`5027241102`) *(Backup Track B + Track D Champion Hybrid)*  
> **Berkas Solver:** [`submissions/v02_oracle_probe_hybrid_c6.py`](./v02_oracle_probe_hybrid_c6.py) *(97.1 KB, pure stdlib)*  
> **Nama Algoritma (Form Submit):** `OP-CalHybrid-C6`  
> **Kategori (Form Submit):** `Hybrid`  
> **Tujuan Submission:** Kandidat **Champion Hybrid (`final ★`)** yang mengatasi seluruh 4 bottleneck empiris dari Graded Lock-In #1 (`Submission #61`, `83/100 · AB`) pada 9 hidden instance (`H-G1..H-S3`).

---

## Teks Strategy Card Siap Salin (Ke Form Graded Run SOKA Judge)

### 1. Ide Utama Algoritma
**`OP-CalHybrid-C6`** (*Oracle-Tomography, Memetic-Crossover & Wire-Compressed Calibrated Hybrid*) adalah algoritma hybrid 3-tahap pure Python stdlib yang menggabungkan portofolio konstruktif *Moore-Hodgson*, `FastSurrogate` inkremental $O(n/m)$ dengan cache top-3 extrema $O(1)$, **Exact-Slack Batched Oracle Tomography + Simultaneous Multi-VM Ceiling Shave**, *Diverse-Elite VM-Cluster Crossover + Lamarckian Memetic Repair*, dan pencarian adaptif *Surrogate-Screened + Direct-Oracle*:
- **Tahap 1 — Portofolio Konstruktif Lengkap + Prior Dua-Arah & Kalibrasi Konservatif 0-FE (`build_initial_pool`):** Membangkitkan kandidat deterministik (0 FE) dari baseline klasik (`min_cost_ram`, `EDD-MCT`, `Max-Min`, `Min-Min`, `LST-MCT`, `RAM-First`) serta *Objective-Aware Composite Greedy* lintas 6 profil bobot (`bal`, `cost`, `cost_hi`, `sla_cost`, `sla`, `mk_bal`) dan prior koreksi estimasi baik *shrinkage* (`mild`, `moderate`, `strong`, `heavy_tail`, `u050`, `u035`) maupun dua-arah (`over_tail`, `under_tail`), masing-masing dipasangkan dengan urutan intra-VM EDD maupun **Deadline-Anchored Moore-Hodgson ($1 \mid\mid \sum U_j$)**. Setelah batch awal (~34 FE), kalibrasi 0-FE berbasis korelasi peringkat *Spearman* + MAE secara konservatif memilih prior terakurat tanpa hardcode ID instance.
- **Tahap 2 — Fast 3-Pass Incremental Polish + Diverse-Elite Crossover (< 8% FE):** Menjalankan *coordinate descent* inkremental via `FastSurrogate` ($O(1)$ top-3 extrema cache + single-source scan `best_relocate_for_task`) plus 2 kandidat *VM-Cluster Crossover + Lamarckian Memetic Repair* dari 2 elite berbeda, sehingga kualitas sudah tinggi sebelum checkpoint **10% FE (`Efficiency E`)**.
- **Tahap 3 — 67% Surrogate-Screened + 33% Direct-Oracle + Exact-Slack Batched Oracle Tomography:**
  - **Exact-Slack Batched Oracle Tomography + Simultaneous Multi-VM Ceiling Shave:** Untuk memecah jebakan *flat minimax ceiling* (ketika 3–25 VM terikat di plafon makespan riil sehingga setiap 1-task move ditolak greedy, bahkan saat MIPS/durasi aktual ber-noise), solver secara berkala mengirim **1 batch IPC *Tail-Add-Probe* (`m - 1` FE)** — menyisipkan 1 task donor ber-deadline longgar ke **ekor** setiap VM (`prio = +inf`, nol kerusakan SLA kolateral) — untuk mengkalibrasi skala durasi donor dan merekonstruksi *slack* riil tiap VM pada skala detik yang seragam untuk VM 1-PE maupun 2-PE. Daftar VM plafon terpanas dan VM dingin riil langsung dipakai dalam **1 batch IPC *Simultaneous Multi-VM Ceiling Shave*** (memindahkan 1 task serentak dari `k` VM plafon ke VM dingin dengan repair Moore-Hodgson 0-FE pada VM tujuan) dan disalurkan ke iterasi pencarian berikutnya.
  - **Surrogate-Screened Pool (67%) & Direct-Oracle (33%):** `FastSurrogate` menyaring `hot→cold`, `di_hot→di_cold` (penyeimbang DI gratis 0-FE), `late→fast`, `exp→cheap`, dan `cross-VM swap`. Fase *Direct-Oracle* menjalankan `Tier-Shift`, `Intra-VM Priority Rescue + Per-VM Moore-Hodgson`, `Cross-VM Swap`, `Cost Downgrade`, dan `Blocker Rescue` disertai *Multi-Tier Combo Acceptance* (hingga 12 move non-konflik). Saat stall, *ILS Ruin-and-Recreate* dipadukan dengan *Diverse-Elite VM-Cluster Crossover + Lamarckian Memetic Repair* (arsip 5 elite berjarak Hamming $\ge n/25$).

### 2. Strategi Pemakaian Evaluation Budget (FE) & Surrogate
- **Kompresi Rank `prio` Per-VM untuk Efisiensi IPC gVisor:** Secara internal prioritas tetap *deadline-anchored* (`dl[i]` untuk task *on-time*, offset untuk *ejected*), namun pada antarmuka `evaluate()` dikompres secara inkremental $O(n/m)$ menjadi rank integer rapat per-VM (`0..k-1`). Kompresi ini terbukti bit-for-bit identik (`diff = 0.0`) di Oracle & CloudSim Plus, memangkas payload JSON sebesar **36%–43%**, serta menghapus `round()` pada cache deduplikasi `seen`.
- **Adaptive Wall-Time Pacing & Batched Tomography:** Memakai `batch_k` rapat (`8` pada *tight*, `16–20` pada *normal*) dan hanya memperbesar `batch_k` (`1.4x → 2.0x → 2.8x`) bila proyeksi wall-time riil `FE/s` melampaui `wall_safe` (mencegah pemotongan dini di sandbox gVisor pada `n=600..1000`). Setiap ronde Tomography hanya memerlukan **2 panggilan IPC batch** (`~m + 24` FE).
- **Guard Waktu & Budget:** Dilindungi `try ... except BudgetExhausted:`, guard CPU `0.82 * problem.cpu_limit_s`, dan guard wall-time `0.94 * problem.time_limit_s`.

### 3. Penanganan Deadline (SLA), Cost Cap, & Constraint RAM
- **Constraint RAM (100% Feasible):** Seluruh konstruksi, relocate, swap, tomography ceiling-shave, ILS, dan crossover hanya memilih VM dari `problem.eligible_vms(i)` (termasuk urutan *RAM-First*).
- **Penanganan Deadline / SLA (`Compliance K`):**
  1. Urutan intra-VM **Deadline-Anchored Moore-Hodgson** (reset otomatis `prio[i] = dl[i]` saat pindah VM, plus repair 0-FE per-VM pada VM tujuan *ceiling-shave*).
  2. **Intra-VM Priority Rescue + Per-VM Moore-Hodgson** + pelacakan `confirmed_blockers` + **Sapuan MH Akhir (5 FE @ 95% FE)** + **Final 6% FE Parallel Priority Polish**.
  3. **Anti-Quicksand 4-Sig-Digit Violation Tie-Breaking:** Pada kondisi seri 4 angka penting (`r.fitness == best_f`), tie-break penurunan `SLA + λ·penalty` hanya diterima pada move intra-VM 1-PE (di mana `M`, `C`, `DI` 100% invarian) atau relocate yang juga menurunkan surrogate fitness, sehingga `Compliance K` meningkat tanpa drift ke puncak rounding bucket.
- **Penanganan Cost Cap (`cost_max`) & Global Deadline (`deadline_s`):** Jangkar `min_cost_ram` zero-penalty di portofolio awal, suku penalti eksplisit `λ·(cost - cost_max)/cost_max` & `λ·(M - deadline_s)/deadline_s` di konstruksi & `FastSurrogate`, serta prioritas pemindahan task berbiaya tinggi saat `tot_cost > cost_max`.

### 4. Deklarasi Penggunaan AI
- **Tingkat Penggunaan:** **Konsep, Debug, dan Menulis Sebagian Kode** *(asisten AI dipakai membantu analisis diagnostik 9 hidden instance Submission #61, perancangan matematis Exact-Slack Oracle Tomography, kompresi rank `prio` per-VM, optimasi cache top-3 extrema `FastSurrogate`, serta skrip benchmark & stress-test sintetis)*.
- **Verifikasi & Pemahaman Tim:** Seluruh persamaan slack tomografi, eksperimen ablasi A/B terhadap v01, verifikasi 18 run lokal (`tools/benchmark.py`), dan stress-test 5 skenario ekstrem telah diverifikasi serta dipahami tim Kelompok C-6 untuk ujian lisan.

---

## Ringkasan Verifikasi Lokal (`v02_oracle_probe_hybrid_c6.py`)

### 1. Benchmark Resmi Lokal 18 Run (`6 Public Instances × 3 Seeds`, `tools/benchmark.py --jobs 6`)

| Instance | Tier | `N` / `M` | Budget | Median Fit | `CV%` | `FE Avg` | Wall | `Q` | `S` | `E` | `K` | Total | Δ vs `v01` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | normal | 600 / 40 | 12,000 | `1.1454` | `0.39%` | 12,000 | `26.22s` | `86.2` | `100.0` | `83.1` | `80.1` | **`86.2`** | `+2.3` |
| **P-G-T** | tight | 300 / 20 | 1,500 | `1.1075` | `0.38%` | 1,500 | `2.04s` | `91.5` | `100.0` | `82.5` | `76.2` | **`88.7`** | `+5.1` |
| **P-R-N** | normal | 800 / 52 | 16,000 | `0.9147` | `0.42%` | 16,000 | `46.53s` | `91.6` | `100.0` | `87.1` | `87.9` | **`91.2`** | `+4.0` |
| **P-R-T** | tight | 500 / 32 | 2,500 | `1.4334` | `0.12%` | 2,500 | `5.86s` | `84.7` | `100.0` | `81.5` | `71.7` | **`83.8`** | `+0.8` |
| **P-S-N** | normal | 600 / 40 | 12,000 | `1.4745` | `0.08%` | 12,000 | `24.43s` | `90.2` | `100.0` | `88.6` | `71.7` | **`88.2`** | `+0.6` |
| **P-S-T** | tight | 300 / 20 | 1,500 | `1.4600` | `0.25%` | 1,500 | `2.09s` | `93.5` | `100.0` | `92.2` | `84.8` | **`92.6`** | `+5.6` |
| **Rata-rata** | **18 run** | — | — | — | **`0.27%`** | **100%** | — | **`89.6`** | **`100.0`** | **`85.8`** | **`78.7`** | **`88 (Grade A)`** | **`+2.4 (+3.0 Q)`** |

- **CPMK:** `CPMK-1 = 78.7` · `CPMK-2 = 85.8` · **`CPMK-3 = 91.1`** (`S = 100.0` sempurna di **6/6 instance**!).
- **Kecepatan vs `v01`:** Wall time turun **25%–51%** di seluruh instance (`P-R-N`: `65.0s → 46.5s`, `P-S-N`: `36.3s → 24.4s`, `P-G-T`/`P-S-T`: `~4s → ~2s`), ukuran JSON IPC turun **36%–43%**.

### 2. Stress-Test 5 Skenario Hidden-Instance Ekstrem

| Skenario | Kondisi Ekstrem | Status | Feasible | FE | CPU / Wall | Fitness | Penalty | DI | Late |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`S-1000-G`** | `n=1000, m=64, 20K FE`, heavy-tail | `OK` | `True` | `20,000/20,000` | `20.84s / 64.84s` | `1.0134` | `0.0000` | `0.187` | `22` |
| **`S-600-Tight`** | `n=600, m=40, 3K FE`, heavy-tail | `OK` | `True` | `3,000/3,000` | `3.27s / 8.37s` | `1.0064` | `0.0000` | `0.295` | `18` |
| **`S-CostCap`** | `cost_max` ketat + `deadline_s` + RAM | `OK` | `True` | `3,000/3,000` | `3.39s / 9.01s` | `1.2765` | `0.0000` | `1.231` | `149` |
| **`S-NoDL`** | `deadline = None` + `cost_max` | `OK` | `True` | `1,500/1,500` | `0.72s / 2.28s` | `1.1374` | `0.0000` | `1.142` | `N/A` |
| **`S-MipsJit`** | ±16% hidden VM MIPS jitter! | `OK` | `True` | `2,500/2,500` | `2.54s / 6.75s` | **`1.0922`** | `0.0000` | **`0.140`** | `18` |
