# Laporan Progres Kerja Anggota 1 — Final Project SOKA (Hari 1–4)

- **Nama / NRP:** Rayhan Agnan Kusuma (`5027241102`)
- **Kelompok:** `C-6` (Mata Kuliah Strategi Optimasi Komputasi Awan — Departemen TI ITS)
- **Peran:** **Anggota 1 — Track A (*Constructive Heuristics & Warm-Start*) + Repo & Benchmark Lead**
- **Periode Laporan:** 30 November 2026 – 3 Desember 2026 (Pra-Pembukaan Graded Run `04 Des 00:00 WIB`)
- **Repositori GitHub:** `https://github.com/knownasrayy/FP-SOKA-KEL6.git` (branch `main` & `exp/m1-rayhan`)

---

## 1. Ringkasan Eksekutif

Dalam 4 hari pertama pengerjaan Final Project **Hybrid Task Scheduling 2026**, seluruh infrastruktur tim, dokumentasi acuan resmi, dataset terverifikasi, skrip benchmark standar 18 run, hingga kandidat solver **Early Graded Lock-In (`MHS-CalHybrid-C6`)** yang menembus **Nilai 86 (Grade A)** dengan konsistensi sempurna **`S = 100.0`** di seluruh 6 public instance telah selesai dibangun, diuji, dan di-merge ke `main`.

### Lonjakan Skor dari Hari 1 ke Hari 4 (`6 Public Instances × 3 Seeds = 18 Run`)

| Tahap / Versi | Tanggal | Berkas | `Q` (60%) | `S` (10%) | `E` (15%) | `K` (15%) | **Nilai Akhir** | CPMK (`1 / 2 / 3`) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `base-01` | 30 Nov | `soka-kit/examples/edd_mct.py` | `45.0` | `100.0` | `45.0` | `82.8` | **56 (Grade C)** | `82.8 / 45.0 / 52.9` |
| `base-02` | 30 Nov | `soka-kit/examples/local_search.py` | `61.6` | `90.2` | `59.9` | `71.2` | **66 (Grade B)** | `71.2 / 59.9 / 65.7` |
| `tA-v1` | 01 Des | `experiments/member1_track_a/track_a_v1.py` | `81.2` | `100.0` | `76.7` | `73.6` | **81 (Grade AB)** | `73.6 / 76.7 / 83.9` |
| `tA-v2` | 02 Des | `experiments/member1_track_a/track_a_v2.py` | `86.6` | `100.0` | `84.3` | `78.7` | **86 (Grade A)** | `78.7 / 84.3 / 88.5` |
| **`v01` *(Lock-In)*** | **03 Des** | [`submissions/v01_mhs_cal_hybrid_c6.py`](../../submissions/v01_mhs_cal_hybrid_c6.py) | **`86.6`** | **`100.0`** | **`84.3`** | **`78.8`** | **86 (Grade A)** | **`78.8 / 84.3 / 88.5`** |

- **Peningkatan total:** **+30 poin** dibanding baseline `edd_mct.py` (`56 → 86`) dan **+20 poin** dibanding `local_search.py` (`66 → 86`).
- **Konsistensi sempurna:** **`S = 100.0`** (`CV%` antara `0.05%` hingga `0.40%`) di seluruh 6 public instance.
- **100% Budget FE Terpakai:** seluruh 6 instance menuntaskan 100% FE (`12.000`, `1.500`, `16.000`, `2.500`, `12.000`, `1.500`) tanpa pernah terkena TLE.

---

## 2. Rekap Pekerjaan Kronologis (Hari 1 s.d. Hari 4)

### Hari 1 — 30 November 2026: Fondasi Repositori, Dataset & Benchmark Baseline
1. **Ekstraksi Dokumentasi Resmi SOKA Judge:**
   - Mengambil seluruh konten soal (`https://soka.it-its.id/c/hybrid-2026`), panduan (`https://soka.it-its.id/#panduan`), dan seluruh halaman menu (`Submit`, `Submissions`, `Queue`, `Leaderboard`, `Compare`) ke [`soal/README.md`](../../soal/README.md) dan [`panduan/README.md`](../../panduan/README.md).
   - Memeriksa repositori dosen (`fuaddary/soka`) dan mengonfirmasi isinya berupa slide deck materi Minggu 12 & Minggu 15.
2. **Penyiapan Kit, Public Instances & Dataset Mentah Terverifikasi:**
   - Memasang `soka-kit/` dan salinan `Public Instance Untuk Latihan/`.
   - Mengunduh 2 dataset sumber resmi yang dirujuk `soka-kit/calibration.json` ke [`datasets/`](../../datasets/README.md) dengan verifikasi **SHA-256 cocok 100%**:
     - `GoCJ_Dataset_1000.txt` (`7,413 B`)
     - `SDSC-SP2-1998-4.2-cln.swf.gz` (`1,205,570 B`)
3. **Penyusunan SSOT & Pembagian Kerja 4 Anggota:**
   - Membuat [`SSOT.md`](../../SSOT.md) dengan model kerja *Hybrid Parallel-Competition + Coordinated Merge*, pembagian 4 track parsial + 4 peran koordinasi tim, protokol kuota 10 Graded/hari, template Strategy Card, dan 7 poin checklist Ujian Lisan.
   - Membangun struktur folder kerja anti-konflik (`experiments/member1..4/`, `tools/`, `submissions/`) dan `.gitignore`.
4. **Benchmark Runner Paralel & Baseline 18 Run:**
   - Membangun [`tools/benchmark.py`](../../tools/benchmark.py) (evaluasi paralel 6 public instance × 3 seed memakai rumus resmi `soka-kit/soka/scoring.py`, kompatibel pure stdlib).
   - Mengukur baseline `edd_mct.py` (**56 / C**) dan `local_search.py` (**66 / B**), serta mengidentifikasi 3 bottleneck utama (bottleneck CPU `problem.surrogate()`, rusaknya urutan EDD akibat random prio swap, dan warm-start yang lemah).

---

### Hari 2 — 1 Desember 2026: Checklist Pribadi & Solver Track A `tA-v1` (Nilai 81 / AB)
1. Membuka branch khusus Anggota 1 (`exp/m1-rayhan`) dan menyusun checklist pribadi [`CHECKLIST.md`](./CHECKLIST.md).
2. Membangun [`track_a_v1.py`](./track_a_v1.py) (pure Python stdlib, single self-contained file) berisi:
   - **`FastSurrogate`:** evaluator inkremental $O(n/m)$ per `relocate`/`swap` (50× lebih cepat dari `problem.surrogate()` $O(n \log n)$).
   - **`build_initial_pool(problem, rng)`:** portofolio konstruktif multi-heuristik (baseline klasik + *Objective-Aware Composite Greedy* + 4 prior koreksi overestimasi walltime).
   - **FE Deduplication Cache**, *Direct-Oracle Probing*, *Combo Acceptance*, serta *4-sig-digit SLA tie-breaking*.
3. Hasil benchmark 18 run: melonjak ke **Nilai 81 (Grade AB)** (`Q=81.2 / S=100.0 / E=76.7 / K=73.6`), melampaui anchor GA (`80.0`) di hari pertama coding, sambil memetakan titik lemah tersisa di `P-R-T` (*heavy-tail tight*: `69.4`) dan `Compliance K` (`73.6`).

---

### Hari 3 — 2 Desember 2026: Terobosan `tA-v2` (Tembus Grade A / 86) & Panduan Handoff Tim
1. Mendiagnosis penyebab rendahnya `P-R-T` dan `K`: pada beban heavy-tail (rasio max/median `71x–245x`), urutan EDD murni membiarkan 1 task raksasa memblokir puluhan task pendek, dan rank prio lokal yang tidak *deadline-anchored* bisa mengacaukan urutan saat task berpindah VM.
2. Membangun [`track_a_v2.py`](./track_a_v2.py) dengan 3 inovasi utama:
   - **Deadline-Anchored Moore-Hodgson SLA Ordering (`build_moore_hodgson_prio`):** task *on-time* memakai `dl[i]` asli, task panjang pemicu keterlambatan di-offset ke ekor antrean, dan otomatis reset ke `dl[i]` saat pindah VM.
   - **Online 4-Bin Surrogate Calibration (0 FE):** memilih kurva koreksi overestimasi terbaik (`raw`, `mild`, `moderate`, `strong`, `heavy_tail`, `sharp_short`, `u080`, `u065`, `u050`, `u035`) otomatis dari korelasi peringkat arsip `evaluate()`.
   - **Calibrated Ruin-and-Recreate ILS Bursts + Direct-Oracle Tier-Shift & Intra-VM Priority Rescue.**
3. Hasil benchmark 18 run: **`P-R-T` melesat +12.9 poin** (`69.4 → 82.3`), `K` naik `73.6 → 78.7`, `E` naik `76.7 → 84.3`, dan agregat resmi menembus **Nilai 86 (Grade A)** dengan **`S = 100.0` di semua 6 instance**!
4. Menyusun [`WARM_START_HANDOFF.md`](./WARM_START_HANDOFF.md) agar Anggota 2, 3, dan 4 bisa langsung menyalin `FastSurrogate`, `build_moore_hodgson_prio`, dan `build_initial_pool` ke Track B, C, dan D.

---

### Hari 4 — 3 Desember 2026: Audit Tim, Stress-Test Hidden Instance, Paket Lock-In & Merge ke `main`
1. **Audit Branch Remote (`git fetch origin --prune`):**
   - Memeriksa branch di GitHub: saat ini hanya ada `main` dan `exp/m1-rayhan` (Anggota 2, 3, dan 4 belum push branch masing-masing).
2. **Stress-Test Skenario Hidden Instance (Skala Besar, Cost Cap, RAM Ketat, & Tanpa Deadline):**
   Menguji ketahanan solver di luar 6 public instance pada 3 skenario sintetis ekstrem:

| Skenario Stress-Test | Konfigurasi | Wall Time / CPU | Feasible | Penalty (`cost_max`/`D`) | SLA Violations | Fitness |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **`S-1000-N`** *(simulasi `H-G3`/`H-S3`)* | `n=1000, m=64, 20.000 FE`, heavy-tail, RAM `512–8192 MB` | `74.65s` / `29.44s (40s limit)` | `True` | **`0.0`** | `14 / 1000` (`1.4%`) | `0.6885` |
| **`S-CostCap`** *(constraint biaya + deadline global)* | `n=600, m=40, 3.000 FE`, `cost_max=1.55×C_LB`, `D=1.8×M_LB`, RAM `512–8192 MB` | `9.44s` / `4.10s (25s limit)` | `True` | **`0.0`** | **`0 / 600` (`0%`)** | `0.5943` |
| **`S-NoDL`** *(tanpa deadline per-task)* | `n=300, m=20, 1.500 FE`, `deadline=None`, `cost_max=1.55×C_LB` | `1.80s` / `0.68s (15s limit)` | `True` | **`0.0`** | `N/A` | `0.5794` |

3. **Menyiapkan Paket Resmi Early Graded Lock-In (`submissions/`):**
   - [`submissions/v01_mhs_cal_hybrid_c6.py`](../../submissions/v01_mhs_cal_hybrid_c6.py) (`68,926 B` / ~67 KB << 1 MB, pure Python stdlib) — berbasis `track_a_v2.py` ditambah 3 pengaman defensif untuk hidden instance:
     1. Upgrade tie-breaking 4-sig-digit dari `SLA` saja menjadi **`SLA + λ·penalty`** (identik dengan `scoring.violation_measure` agar sekaligus melindungi `cost_max` & `deadline_s`),
     2. Tambahan jangkar zero-penalty `min_cost_ram` di `build_initial_pool` untuk instance dengan `cost_max` sangat ketat,
     3. Adaptasi `pool_size`/`batch_k` untuk instance besar `n ≥ 900` (`H-G3`, `H-R3`, `H-S3`) agar 20.000 FE tuntas jauh lebih cepat dari `cpu_limit_s = 40s`.
   - [`submissions/v01_mhs_cal_hybrid_c6_strategy.md`](../../submissions/v01_mhs_cal_hybrid_c6_strategy.md) — **Strategy Card** lengkap & jujur siap salin ke form Graded SOKA Judge.
4. **Verifikasi 18 Run Final Paket Lock-In (`v01_mhs_cal_hybrid_c6.py`):**

| Instance | Family | Tier | Budget | Median Fitness | `CV%` | `FE Avg` | `Q` | `S` | `E` | `K` | **Total** |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | GoCJ | normal | 12,000 | `1.1575` | `0.40%` | `12,000` | `82.9` | `100.0` | `80.7` | `76.9` | **83.4** |
| **P-G-T** | GoCJ | tight | 1,500 | `1.1333` | `0.19%` | `1,500` | `85.8` | `100.0` | `80.4` | `79.0` | **85.4** |
| **P-R-N** | Synthetic | normal | 16,000 | `0.9252` | `0.40%` | `16,000` | `89.0` | `100.0` | `87.3` | `88.0` | **89.7** |
| **P-R-T** | Synthetic | tight | 2,500 | `1.4384` | `0.09%` | `2,500` | `82.2` | `100.0` | `81.3` | `71.8` | **82.3** |
| **P-S-N** | SDSC | normal | 12,000 | `1.4855` | `0.14%` | `12,000` | `87.7` | `100.0` | `86.8` | `73.6` | **86.7** |
| **P-S-T** | SDSC | tight | 1,500 | `1.4682` | `0.05%` | `1,500` | `91.7` | `100.0` | `89.2` | `83.3` | **90.9** |
| **Rata-rata** | — | — | — | — | **`0.21%`** | **`7,583`** | **`86.6`** | **`100.0`** | **`84.3`** | **`78.8`** | **86 (Grade A)** |

5. **Merge & Sinkronisasi Git:**
   - Seluruh hasil kerja `exp/m1-rayhan` (Hari 2–4) di-merge bersih ke `main` dan di-push ke `origin/main` serta `origin/exp/m1-rayhan`.
   - *Catatan Test run server:* saat eksekusi otomatis hari ini, Chrome remote debugging sedang tidak aktif sehingga belum dilakukan upload Test run ke website (tidak ada submission terkirim).

---

## 3. Daftar Lengkap Aset & Berkas yang Dihasilkan Anggota 1

| Kategori | Berkas | Keterangan |
| :--- | :--- | :--- |
| **Acuan & Koordinasi** | [`README.md`](../../README.md), [`SSOT.md`](../../SSOT.md), [`soal/README.md`](../../soal/README.md), [`panduan/README.md`](../../panduan/README.md) | Dokumentasi resmi & SSOT 4 anggota |
| **Dataset & Kit** | [`datasets/README.md`](../../datasets/README.md), `datasets/GoCJ_Dataset_1000.txt`, `datasets/SDSC-SP2-1998-4.2-cln.swf.gz`, `.gitignore` | Dataset mentah SHA-256 terverifikasi + repo hygiene |
| **Perkakas Benchmark** | [`tools/benchmark.py`](../../tools/benchmark.py), [`tools/README.md`](../../tools/README.md) | Runner paralel 18 run (`Q, S, E, K, Nilai, CPMK`) |
| **Eksperimen Track A** | [`CHECKLIST.md`](./CHECKLIST.md), [`README.md`](./README.md), [`WARM_START_HANDOFF.md`](./WARM_START_HANDOFF.md), [`track_a_v1.py`](./track_a_v1.py), [`track_a_v2.py`](./track_a_v2.py), [`LAPORAN_ANGGOTA_1.md`](./LAPORAN_ANGGOTA_1.md) | Progres `56 → 66 → 81 → 86 (A)` + modul reusable |
| **Paket Lock-In Resmi** | [`submissions/v01_mhs_cal_hybrid_c6.py`](../../submissions/v01_mhs_cal_hybrid_c6.py), [`submissions/v01_mhs_cal_hybrid_c6_strategy.md`](../../submissions/v01_mhs_cal_hybrid_c6_strategy.md), [`submissions/README.md`](../../submissions/README.md) | Solver Lock-In **Grade A (86)** + Strategy Card siap salin |

---

## 4. Langkah Praktis Selanjutnya (Malam Ini / `04 Des 00:00 WIB`)

1. **Uji 1× `Test run` (hari ini sebelum 00:00 WIB):** buka [Submit](https://soka.it-its.id/c/hybrid-2026/submit), upload `submissions/v01_mhs_cal_hybrid_c6.py` dengan nama `MHS-CalHybrid-C6`, kategori `Hybrid`, mode **Test run**, instance `P-G-T` untuk memastikan log `[MHS-CalHybrid-C6]` keluar bersih di server.
2. **Submit Early Graded Lock-In (`04 Des 00:00 WIB`):** upload file yang sama pada mode **Graded** dan salin teks Strategy Card dari [`submissions/v01_mhs_cal_hybrid_c6_strategy.md`](../../submissions/v01_mhs_cal_hybrid_c6_strategy.md) untuk mengunci hak pakai algoritma terhadap **Aturan Top 10** dan melihat rincian skor resmi pada 9 hidden instance.
3. **Koordinasi Anggota 2, 3, & 4:** ingatkan rekan tim untuk pull `main`, melengkapi nama/NRP di `SSOT.md`, memanfaatkan `WARM_START_HANDOFF.md`, dan mulai integrasi menuju **Champion Hybrid** (`05–07 Des`) untuk menargetkan **Nilai 90+**.
