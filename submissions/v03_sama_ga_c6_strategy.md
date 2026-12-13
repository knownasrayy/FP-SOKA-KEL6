# Strategy Card — `SAMA-GA-C6` (`v03`)

> **Kelompok:** `C-6`  
> **PIC Penyusun:** Anggota 1 — Rayhan Agnan Kusuma (`5027241102`) *(Backup Track C — Metaheuristic)*  
> **Berkas Solver:** [`submissions/v03_sama_ga_c6.py`](./v03_sama_ga_c6.py)  
> **Nama Algoritma (Form Submit):** `SAMA-GA-C6`  
> **Kategori (Form Submit):** `Metaheuristic`  
> **Tujuan Submission:** Slot #2 menu `Compare` (kategori **Metaheuristic murni** berbasis *Surrogate-Assisted Memetic Genetic Algorithm*) untuk perbandingan ilmiah lintas 3 kategori (*Heuristic vs Metaheuristic vs Hybrid*) pada laporan Minggu 15.

---

## Teks Strategy Card Siap Salin (Ke Form Graded Run SOKA Judge)

### 1. Ide Utama Algoritma
**`SAMA-GA-C6`** (*Surrogate-Assisted Memetic Genetic Algorithm*) adalah algoritma metaheuristik evolusioner berbasis populasi (`(μ + λ)` elitist) yang menggabungkan evolusi genetik dengan saringan surrogate inkremental $O(n/m)$ dan *Lamarckian memetic repair* ringan:
- **Inisialisasi Populasi Beragam (`pop_size = 20–26`):** Membangkitkan kromosom awal melalui *Randomized Multi-Objective Greedy* (variasi urutan `EDD`/`LPT`/`RAM-First`, bobot biaya/SLA, noise acak, jangkar `min_cost_ram`, dan prior koreksi estimasi dua-arah) + pengurutan *Deadline-Anchored Moore-Hodgson*, lalu mengevaluasi populasi awal dalam 1 batch.
- **3 Operator Crossover Domain-Specific (100% RAM-Feasible by Construction):**
  1. *Uniform Task-Wise Crossover* (mewariskan gen `(assign[i], prio[i])` acak dari induk 1 atau 2),
  2. *VM-Cluster Crossover* (mempertahankan himpunan blok VM beserta klaster tugasnya dari induk 1 untuk menjaga keseimbangan beban),
  3. *Deadline/Cost-Guided Crossover* (task dengan deadline lebih ketat dari median mengambil VM lebih cepat; task longgar mengambil VM lebih murah per MI).
- **3 Operator Mutasi Adaptif & Hyper-Mutation:** *Multi-Gene Relocate*, *Cross-VM Swap*, dan *Intra-VM Priority Eject/Promote*, dengan skala mutasi meningkat otomatis saat stagnasi serta *hyper-mutation restart* pada separuh bawah populasi bila stagnan ≥ 8 generasi.

### 2. Strategi Pemakaian Evaluation Budget (FE) & Surrogate
- **Surrogate Pre-Selection (`SAEA`):** Setiap generasi membangkitkan `2x–3x` kandidat keturunan, menyaringnya gratis via `FastSurrogate` ($O(1)$ top-3 extrema cache), lalu mengirim **75% top-surrogate + 25% direct diversity offspring** ke `evaluate()` agar tidak terbutakan oleh selisih estimasi vs durasi aktual.
- **Lamarckian Memetic Repair (0 FE):** Top-4 individu awal dan top-2 keturunan setiap 4 generasi menjalani 1-pass perbaikan lokal inkremental via `FastSurrogate` tanpa menambah FE.
- **Efisiensi Wire IPC & Guard Waktu:** Menggunakan kompresi rank `prio` per-VM (`0..k-1`), cache deduplikasi `seen`, adaptasi ukuran offspring terhadap sisa wall-time, serta guard `0.80 * cpu_limit_s`, `0.93 * time_limit_s`, dan `BudgetExhausted`.

### 3. Penanganan Deadline (SLA), Cost Cap, & Constraint RAM
- **Constraint RAM:** Seluruh konstruksi awal, crossover (mewarisi VM valid dari induk), mutasi, dan repair hanya menggunakan `problem.eligible_vms(i)` sehingga 100% RAM-feasible.
- **Deadline / SLA:** Menggabungkan *Deadline-Anchored Moore-Hodgson*, *Deadline-Guided Crossover*, mutasi prioritas intra-VM, dan `sla_mult = 1.45` pada `FastSurrogate`.
- **Cost Cap (`cost_max`) & Global Deadline (`deadline_s`):** Populasi awal menyertakan jangkar `min_cost_ram`, sedangkan fungsi evaluasi konstruktif dan `FastSurrogate` menyertakan penalti eksplisit `λ·(cost - cost_max)/cost_max` dan `λ·(M - deadline_s)/deadline_s`.

### 4. Deklarasi Penggunaan AI
- **Tingkat Penggunaan:** **Konsep, Debug, dan Menulis Sebagian Kode** *(asisten AI dipakai sebagai partner perancangan operator crossover domain-specific, surrogate pre-selection, dan pengujian benchmark)*.
- **Verifikasi & Pemahaman Tim:** Seluruh alur evolusi GA, operator crossover/mutasi, mekanisme `FastSurrogate`, dan hasil uji 18 run lokal telah diverifikasi dan dipahami tim Kelompok C-6 untuk ujian lisan.

---

## Ringkasan Verifikasi Lokal (`v03_sama_ga_c6.py`)

- **Benchmark 6 Public Instances × 3 Seeds (18 Run):** `Q = 86.9 / S = 98.6 / E = 83.1 / K = 76.5 → Nilai = 86 (Grade A)` (`CPMK-1 = 76.5`, `CPMK-2 = 83.1`, `CPMK-3 = 88.6`)!
  - `P-G-N`: `82.8` (`Q=82.3, S=100.0`) · `P-G-T`: `82.6` (`Q=85.1`) · `P-R-N`: `85.6` (`Q=85.5`) · `P-R-T`: `84.4` (`Q=85.2, S=100.0`) · `P-S-N`: `89.0` (`Q=91.1, S=100.0`) · `P-S-T`: `91.2` (`Q=92.0, S=100.0`).
- **Ukuran Berkas:** `31.0 KB` (<< `1 MB`), pure Python standard library, log hanya ke `sys.stderr`.
- **Stress-Test 5 Skenario Hidden-Instance Ekstrem (`5/5 OK`, `feasible=True`, `penalty=0.0000` di semua skenario):**
  - `S-1000-G` (`n=1000, m=64, 20K FE`): `OK`, `14,306/20,000 FE`, `cpu=32.0s / wall=63.1s`, `fit=1.0534`, `pen=0.0000`, `DI=0.344`, `late=31`.
  - `S-600-Tight`: `OK`, `3,000/3,000 FE`, `wall=12.6s`, `fit=0.9739`, `pen=0.0000`, `DI=0.165`, `late=3`.
  - `S-CostCap`: `OK`, `3,000/3,000 FE`, `wall=13.8s`, `fit=1.3024`, `pen=0.0000`, `late=175`.
  - `S-NoDL`: `OK`, `1,500/1,500 FE`, `wall=3.0s`, `fit=1.1324`, `pen=0.0000`.
  - `S-MipsJit` (±16% VM MIPS jitter): `OK`, `2,500/2,500 FE`, `wall=9.9s`, `fit=1.1624`, `pen=0.0000`, `DI=0.411`, `late=27`.
