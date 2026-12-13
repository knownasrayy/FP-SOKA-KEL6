# Strategy Card — `MHS-Portfolio-Heur-C6` (`v04`)

> **Kelompok:** `C-6`  
> **PIC Penyusun:** Anggota 1 — Rayhan Agnan Kusuma (`5027241102`)  
> **Berkas Solver:** [`submissions/v04_mhs_portfolio_heur_c6.py`](./v04_mhs_portfolio_heur_c6.py)  
> **Nama Algoritma (Form Submit):** `MHS-Portfolio-Heur-C6`  
> **Kategori (Form Submit):** `Heuristic`  
> **Tujuan Submission:** Slot #1 menu `Compare` (baseline kategori **Heuristic murni**, 100% deterministik, ultra-hemat `< 55 FE`) untuk perbandingan ilmiah lintas 3 kategori (*Heuristic vs Metaheuristic vs Hybrid*) pada laporan Minggu 15.

---

## Teks Strategy Card Siap Salin (Ke Form Graded Run SOKA Judge)

### 1. Ide Utama Algoritma
**`MHS-Portfolio-Heur-C6`** (*Pure Deterministic Multi-Heuristic & Moore-Hodgson Portfolio*) adalah algoritma **heuristik deterministik murni** (tanpa pencarian metaheuristik stokastik) yang hanya memakai `< 55 FE` (`< 4%` budget *tight* dan `< 0.5%` budget *normal*) untuk menghasilkan jadwal berkualitas tinggi dalam `< 2–5` detik dengan konsistensi sempurna **`S = 100.0` (`CV = 0.00%`)**:
- **Tahap 1 — Portofolio Konstruktif Multi-Objektif + Moore-Hodgson:** Membangkitkan kandidat deterministik (0 FE) dari baseline klasik (`EDD-MCT`, `Max-Min`, `Min-Min`, `LST-MCT`, `RAM-First`, dan `Min-Cost-RAM`) serta *Objective-Aware Composite Greedy* (memperhitungkan biaya per MI, makespan, load balance `DI`, `SLA`, `cost_max`, dan `deadline_s`) lintas 4 profil bobot dan 4 prior koreksi estimasi dua-arah (`raw`, `over_tail`, `under_tail`, `moderate`). Setiap jadwal dipasangkan dengan urutan prioritas **Deadline-Anchored Moore-Hodgson ($1 \mid\mid \sum U_j$)** di dalam tiap VM.
- **Tahap 2 — Polish Deterministik Inkremental $O(n/m)$ Terkalibrasi:** Mengevaluasi top-26 jadwal konstruktif pada 1 batch awal, mengkalibrasi prior 0-FE dari arsip hasil tersebut, lalu menjalankan maksimal 3 pass *deterministic greedy relocate* melalui `FastSurrogate` ($O(1)$ top-3 extrema cache) dengan beragam bias `sla_mult` & `di_mult` serta penyegaran Moore-Hodgson, kemudian memilih solusi terbaik dalam 1 batch final (~26–32 FE).

### 2. Strategi Pemakaian Evaluation Budget (FE) & Surrogate
- **Ultra-Hemat FE & Super Cepat:** Seluruh proses hanya memakai ~50–55 FE total (2 panggilan `evaluate()` batch), sehingga seluruh checkpoint **10%, 25%, dan 50% FE** langsung mencatat kualitas terbaik (`E = Q`).
- **Surrogate $O(n/m)$ + Kompresi Rank `prio`:** `FastSurrogate` menyaring seluruh portofolio konstruktif dan menjalankan polish deterministik secara gratis (0 FE). Saat mengirim kandidat ke `evaluate()`, prioritas `prio` dikompresi menjadi rank integer per-VM (`0..k-1`) yang terbukti 100% identik di Oracle/CloudSim sekaligus memangkas payload JSON ~40%.
- **Deduplikasi & Guard CPU:** Cache `seen` mencegah evaluasi duplikat, dan seluruh loop dilindungi guard `0.72 * problem.cpu_limit_s` serta `BudgetExhausted`.

### 3. Penanganan Deadline (SLA), Cost Cap, & Constraint RAM
- **Constraint RAM (100% Feasible):** Seluruh penugasan konstruktif maupun polish hanya memilih dari `problem.eligible_vms(i)` dan menyertakan urutan *RAM-First* (`len(elig[i])` naik).
- **Penanganan SLA (`Compliance K`):** Menggabungkan profil *Composite Greedy* sadar-SLA, *Deadline-Anchored Moore-Hodgson* (menggeser task panjang pemicu keterlambatan ke ekor antrean dan mereset `prio[i] = dl[i]` saat task berpindah VM), serta `sla_mult` hingga `1.55` saat polish deterministik.
- **Penanganan Cost Cap (`cost_max`) & Global Deadline (`deadline_s`):** Menyertakan jangkar `min_cost_ram` zero-penalty serta suku penalti eksplisit `λ·(cost - cost_max)/cost_max` dan `λ·(M - deadline_s)/deadline_s` di konstruksi maupun `FastSurrogate`.

### 4. Deklarasi Penggunaan AI
- **Tingkat Penggunaan:** **Konsep, Debug, dan Menulis Sebagian Kode** *(asisten AI dipakai membantu merancang optimasi `FastSurrogate` top-3 extrema cache dan validasi struktur kompresi rank `prio`)*.
- **Verifikasi & Pemahaman Tim:** Seluruh logika konstruktif, rumus fitness/CPMK, dan pengujian lokal 18 run (`tools/benchmark.py`) telah diverifikasi dan dipahami sepenuhnya oleh tim Kelompok C-6 untuk ujian lisan.

---

## Ringkasan Verifikasi Lokal (`v04_mhs_portfolio_heur_c6.py`)

- **Benchmark 6 Public Instances × 3 Seeds (18 Run):** `Q = 72.9 / S = 100.0 (CV 0.00%) / E = 72.9 / K = 74.5 → Nilai = 76 (Grade AB)` hanya dalam **~52 FE** (`0.8s–4.8s`), melampaui `edd_mct.py` (`56 / C`) sebesar **+20 poin** dan `local_search.py` (`66 / B`) sebesar **+10 poin**!
- **Ukuran Berkas:** `31.7 KB` (<< `1 MB`), pure Python standard library, log hanya ke `sys.stderr`.
- **Stress-Test 5 Skenario Hidden-Instance Ekstrem (`5/5 OK`, `feasible=True`, `31–53 FE`, `0.4s–7.9s`):**
  - `S-1000-G` (`n=1000, m=64`): `OK`, `53 FE`, `wall=7.9s`, `fit=1.1024`, `pen=0.0000`, `DI=0.479`, `late=41`.
  - `S-600-Tight`: `OK`, `53 FE`, `wall=3.6s`, `fit=1.1102`, `pen=0.0000`, `DI=0.585`, `late=26`.
  - `S-CostCap`: `OK`, `52 FE`, `wall=3.0s`, `fit=1.5632`, `pen=0.0680`, `late=157`.
  - `S-NoDL`: `OK`, `31 FE`, `wall=0.4s`, `fit=1.1663`, `pen=0.0000`.
  - `S-MipsJit`: `OK`, `53 FE`, `wall=2.1s`, `fit=1.2316`, `pen=0.0000`, `DI=0.492`, `late=33`.
