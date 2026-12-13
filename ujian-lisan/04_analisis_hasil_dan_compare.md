# 04 — Analisis Hasil Resmi Server, Evolusi `Compare`, & Stress-Test

> Dokumen ini merangkum seluruh bukti kuantitatif Kelompok C-6 dari baseline Hari 1 hingga **Champion Submission `#203` (`96/100 · Grade A`)** untuk mendukung penjelasan **Menu `Compare` (Minggu 15)** dan pertanyaan berbasis data run saat ujian lisan.

---

## 1. Perjalanan Progresif & Portofolio `Compare` Lintas 3 Kategori

| Tahap / Submission | Algoritma | Kategori | Skor Lokal 18 Run (`Q / S / E / K → Nilai`) | Skor Server 27 Run (`Q / S / E / K → Nilai`) | Kontribusi Ilmiah Utama |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Baseline 1 (`base-01`) | `edd_mct.py` (`0 FE`) | Heuristic | `45.0 / 100.0 / 45.0 / 82.8 → 56 (C)` | — | Patokan 0-FE paling dasar |
| Baseline 2 (`base-02`) | `local_search.py` | Hybrid | `61.6 / 90.2 / 59.9 / 71.2 → 66 (B)` | — | Contoh SDK: lambat di normal (24–28% FE) & merusak EDD (`K=71.2`) |
| `v04` *(Compare #1)* | `MHS-Portfolio-Heur-C6` | **Heuristic** | `72.9 / 100.0 / 72.9 / 74.5 → 76 (AB)` | *Siap Compare* | Heuristik deterministik murni ultra-cepat (`52 FE`, `CV=0.00%`) |
| `v03` *(Compare #2)* | `SAMA-GA-C6` | **Metaheuristic** | `86.9 / 98.6 / 83.1 / 76.5 → 86 (A)` | *Siap Compare* | Memetic GA populasi `(μ+λ)` + surrogate pre-screening |
| **`#61`** *(Lock-In)* | `MHS-CalHybrid-C6` (`v01`) | Hybrid | `86.6 / 100.0 / 84.3 / 78.8 → 86 (A)` | **`83.0 / 95.9 / 80.1 / 75.2 → 83 (AB)`** | Lock-In awal (27/27 CloudSim `✓ match`); mengungkap wall-guard gVisor |
| **`#66`** *(Compare #3)* | `OP-CalHybrid-C6` (`v02`) | Hybrid | `89.6 / 100.0 / 85.8 / 78.7 → 88 (A)` | **`86.1 / 95.2 / 82.9 / 75.7 → 85 (AB)`** | Rank compression + Oracle Tomography (`+9.3 Q` di `H-G3`, `92.0 Q` di `H-R2`) |
| **`#156`** *(Track B)* | `track_b_v2` | Hybrid | — | **`87.5 / 98.2 / 85.2 / 79.2 → 87 (A)`** | Grade A pertama di server (Track B) |
| **`#161`** *(Compare #4)* | `MeasuredSA-LS` (`tB-v3`) | Hybrid | `94.3 / 99.5 / 89.2 / 78.2 → 92 (A)` | **`94.15 / 99.10 / 90.62 / 78.59 → 92 (A)`** | Terobosan ballast measurement 1-PE + Soft-Makespan SA |
| **`#203` (`★` Final)** | **`MultiTierID-MHSA-C6` (`v06`)** | **Hybrid** | **`99.1 / 100.0 / 98.5 / 82.2 → 97 (A)`** | **`98.13 / 100.00 / 97.63 / 82.60 → 96 (A)`** | **Champion Fusion M1+M2:** 2-Wave 3-Tier Cascade + Empty-Anchor VM (`min_B≡0`), Two-Phase High-SLA SA, Hot↔Cold 2-Opt, Exact Moore-Hodgson, & hidden-jitter guard! |

---

## 2. Rincian Resmi Server: 9 Hidden Instance (`#203` vs `#161`)

**Submission `#203` mengalahkan `#161` pada 9 dari 9 hidden instance (`100%` sweep!) dengan lonjakan `+4,13` poin mentah (`91,78 → 95,91`) dan `Consistency S = 100,00` sempurna di seluruh 27 run!**

| Hidden Instance | Family · `N` / `M` · Budget | Median Fit (`#161 → #203`) | `Q` (`#161 → #203`) | Δ`Q` | Total (`#161 → #203`) | ΔTotal | Interpretasi Lisan |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **H-G1** | GoCJ · 300/20 · 1.5K *(tight)* | `1.0435 → 1.0144` | `93.31 →` **`99.17`** | `+5.86` | `91.08 →` **`98.55`** | **`+7.47`** | Rekor tertinggi! 2-Wave + Empty-Anchor + Two-Phase SA dorong `K ≈ 95+` |
| **H-G2** | GoCJ · 600/40 · 12K *(normal)* | `1.0905 → 1.0803` | `95.80 →` **`98.67`** | `+2.87` | `93.54 →` **`97.00`** | `+3.46` | 100% task terukur `< 5% FE` → `Q` & `E` nyaris sempurna |
| **H-G3** | GoCJ · 1000/64 · 20K *(normal)* | `1.1094 → 1.0932` | `94.83 →` **`98.92`** | `+4.09` | `92.89 →` **`96.01`** | `+3.12` | Skala besar `n=1000` tetap tajam berkat Rank Compression & FastSchedule |
| **H-R1** | SYN · 500/32 · 2.5K *(tight)* | `1.4115 → 1.4017` | `92.38 → 96.69` | `+4.31` | `88.74 → 93.81` | **`+5.07`** | Instance terketat; masih ada task mini `< 3.5×quantum` |
| **H-R2** | SYN · 800/52 · 16K *(normal)* | `0.9530 → 0.9317` | `93.28 →` **`99.44`** | **`+6.16`** | `91.40 →` **`97.48`** | **`+6.08`** | Task `>2GB` (`LARGE/XLARGE`) kini terukur penuh via 3-Tier Cascade! |
| **H-R3** | SYN · 1000/64 · 5K *(tight)* | `1.4585 → 1.4518` | `92.91 → 96.22` | `+3.31` | `90.57 → 94.74` | `+4.17` | Tight + `n=1000`: 2-Wave sukses angkat `E`, CPU terbagi ke reinversi |
| **H-S1** | SDSC · 300/20 · 6K *(normal)* | `1.4419 → 1.4369` | `94.34 → 96.50` | `+2.16` | `92.47 → 94.56` | `+2.09` | Distribusi SDSC *heavy-tailed*: banyak task mini di bawah kuantum |
| **H-S2** | SDSC · 600/40 · 3K *(tight)* | `1.4844 → 1.4720` | `97.13 →` **`99.10`** | `+1.97` | `93.30 → 94.94` | `+1.64` | `Q=99.10` nyaris sempurna, namun `K ≈ 71` karena konflik deadline SDSC |
| **H-S3** | SDSC · 1000/64 · 20K *(normal)* | `1.4110 → 1.3945` | `93.34 →` **`98.50`** | `+5.16` | `92.05 →` **`96.12`** | `+4.07` | Lompatan besar `+5.16 Q` pada log superkomputer skala `n=1000` |
| **Rata-rata** | **27 Run Resmi Server** | — | **`98.13`** | **`+3.98`** | **`95.91 → 96 (A)`** | **`+4.13`** | **`S=100.0 · E=97.63 (+7.01) · K=82.60 (+4.01) · CPMK-3=98.40`** |

---

## 3. Rincian Benchmark Lokal 18 Run (`6 Public × 3 Seeds`) & Ablasi Pengembangan `v06`

### A. Hasil Final Lokal (`v06_multitier_id_mhsa_c6.py`)

| Public Instance | Tier | `N / M` | Median Fit | `CV%` | Wall Avg | `Q` | `S` | `E` | `K` | Total |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | normal | 600 / 40 | `1.0972` | `0.16%` | `34.01s` | `99.4` | `100.0` | `99.5` | `84.2` | **`97.2`** |
| **P-G-T** | tight | 300 / 20 | `1.0722` | `0.18%` | `12.58s` | `99.3` | `100.0` | `97.2` | `91.0` | **`97.8`** |
| **P-R-N** | normal | 800 / 52 | `0.8838` | `0.04%` | `54.26s` | `99.3` | `100.0` | `99.2` | `84.8` | **`97.2`** |
| **P-R-T** | tight | 500 / 32 | `1.4010` | `0.17%` | `22.96s` | `100.0` | `100.0` | `98.9` | `72.9` | **`95.8`** |
| **P-S-N** | normal | 600 / 40 | `1.4395` | `0.05%` | `39.48s` | `98.1` | `100.0` | `98.1` | `74.0` | **`94.7`** |
| **P-S-T** | tight | 300 / 20 | `1.4364` | `0.12%` | `11.50s` | `98.5` | `100.0` | `98.2` | `86.7` | **`96.9`** |
| **Rata-rata** | **18 run** | — | — | **`0.12%`** | — | **`99.1`** | **`100.0`** | **`98.5`** | **`82.2`** | **`97 (A)`** |

### B. Bukti Ablasi Empiris (Mengapa Setiap Fitur Ada di `v06`)

| Putaran Eksperimen | Perubahan yang Diuji | Lokal (`Q / S / E / K → Nilai`) | Bukti Dampak Empiris |
| :--- | :--- | :---: | :--- |
| Baseline M2 `#161` | 1-PE `MEDIUM` ballast + SA (1 gelombang) | `94.3 / 99.5 / 89.2 / 78.2 → 92` | `E` tertinggal di tight; task `>2GB` tak terukur; bias `min_B` |
| `v06` Putaran 1 | 2-Wave + 3-Tier Cascade + Moore-Hodgson + Rank Compression | `98.0 / 100.0 / 96.6 / 81.7 → 96` | `+4` poin langsung! `E` melonjak `+7.4`, `S` jadi `100.0` |
| `v06` Putaran 2 | + **Empty-Anchor VM (`min_B ≡ 0`)** + 2× Reinversi 0-FE + Hot↔Cold 2-Opt Swap + fix *stale-tie* | `99.4 / 100.0 / 98.7 / 80.7 → 97` | Galat `p90` jatuh **`6.62%→1.44%`** (`P-G-N`) & **`15.69%→2.41%`** (`P-R-N`); `Q` tembus **`99.4`**! |
| `v06` Putaran 6 | + **Two-Phase High-SLA SA (`2.8/4.5`) → Rubric-Φ Polish (`1.75`)** | `99.2 / 100.0 / 98.6 / 83.8 → 97` | `K` melonjak `+3.1` (`P-G-T K=93.1`, `P-G-N K=90.2`) tanpa merusak `S=100.0` |
| `v06` Final (`#203`) | + Cushion `0.997·Cmax` + Auto-Guard `model_gap > 2.5%` | `99.1 / 100.0 / 98.5 / 82.2 → 97` | Stress-test naik ke **`5/5 PASS (0 PENALTY)`** & tembus **`96/A` di Server!** |

---

## 4. Bukti Ketahanan: Stress-Test 5 Skenario Hidden Ekstrem (`5/5 PASS`)

| Skenario Uji Ekstrem | Tantangan Spesifik | Status & Feasible | CPU / Wall | Fitness | Penalty | DI | Late | Bukti Mekanisme Pertahanan |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`S-1000-G`** | Skala besar (`n=1000, m=64, 20K FE`) | `OK` / `True` | `32.0s / 52.2s` | `0.9677` | `0.0000` | `0.010` | `13` | `992/1000` terukur `<5% FE`, berhenti aman sebelum wall `80s` |
| **`S-600-Tight`** | Budget sangat ketat (`n=600, 3K FE`) | `OK` / `True` | `20.0s / 22.5s` | `0.9389` | `0.0000` | `0.020` | `1` | 2-Wave bekerja rapi; hanya 1 task terlambat dari 600 |
| **`S-CostCap`** | `cost_max` + `deadline_s` + RAM `512–8192` | `OK` / `True` | `19.4s / 23.2s` | `1.2309` | **`0.0000`** | `1.194` | `124` | Cushion `0.997·Cmax` (`L340`) menghapus penalti `0.0001 → 0.0000` |
| **`S-NoDL`** | Tanpa deadline (`deadline=None`) + `cost_max` | `OK` / `True` | `8.6s / 9.6s` | `1.1074` | `0.0000` | `1.172` | `N/A` | Semua cabang `dl is None` aman, 0 exception |
| **`S-MipsJit`** | ±16% *hidden VM MIPS jitter* | `OK` / `True` | `19.0s / 22.4s` | `1.1255` | `0.0000` | `0.200` | `41` | `model_gap=0.2555` terdeteksi otomatis → 45% oracle explore & bypass Pareto |
