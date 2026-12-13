# SSOT — Alur, Strategi & Pembagian Kerja Final Project SOKA (Kelompok C-6)

> **Single Source of Truth (SSOT)** untuk koordinasi tim **Kelompok C-6** (4 anggota) dalam mengerjakan **Final Project: Hybrid Task Scheduling 2026**.  
> Seluruh spesifikasi teknis, target skor, aturan submission, dan pembagian kerja parsial mengacu ke dokumen ini.

- **Contest:** `Hybrid Task Scheduling 2026` ([SOKA Judge](https://soka.it-its.id/c/hybrid-2026))
- **Dokumen & Sumber Data Referensi:**
  - Soal lengkap: [`soal/README.md`](./soal/README.md)
  - Panduan & aturan platform: [`panduan/README.md`](./panduan/README.md)
  - Kit lokal & simulator: [`soka-kit/README.md`](./soka-kit/README.md)
  - Dataset mentah terverifikasi (`GoCJ` & `SDSC`): [`datasets/README.md`](./datasets/README.md)
  - Salinan JSON public instance latihan: [`Public Instance Untuk Latihan/`](./Public%20Instance%20Untuk%20Latihan/)

---

## 1. Identitas Proyek & Target Nilai Resmi

Berdasarkan implementasi resmi pada [`soka-kit/soka/scoring.py`](./soka-kit/soka/scoring.py):

```text
Nilai = clamp(round(0.60·Q + 0.10·S + 0.15·E + 0.15·K), 1, 100)
```

| Komponen | Bobot | Rumus / Patokan di `scoring.py` | Target Kelompok C-6 |
| :--- | :---: | :--- | :---: |
| **Quality (`Q`)** | **60%** | Median fitness dari 3 random seed, interpolasi linear antar-jangkar (`A3→100`, `A2/GA→80`, `A1/Heuristic→50`, `A0/Random→10`, `2·A0→0`) — **CPMK-3** | **≥ 85** *(melampaui GA di semua family)* |
| **Consistency (`S`)** | **10%** | Koefisien variasi (CV) fitness antar-seed (`CV ≤ 0.5% → 100`, `CV ≥ 5% → 0`) — **CPMK-3** | **≥ 95** |
| **Efficiency (`E`)** | **15%** | Rata-rata skor `quality()` best-so-far pada checkpoint **10%, 25%, dan 50% budget FE** — **CPMK-2** | **≥ 85** |
| **Compliance (`K`)** | **15%** | `violation = SLA + λ·penalty` (`Rbest→100`, `R1/Heuristic→50`, `R0/Random→0`; infeasible → `0`) — **CPMK-1** | **≥ 90** |

**Batas Huruf Mutu (`letter()` di `scoring.py`):**
- **`A` ≥ 86** · `AB` ≥ 76 · `B` ≥ 66 · `BC` ≥ 61 · `C` ≥ 56 · `D` ≥ 41 · `E` < 41
- **Target Final Kelompok C-6:** **Nilai ≥ 86 (Grade A)** dengan zero infeasible run di 9 hidden instance × 3 seed.

---

## 2. Model Kerja 4 Orang: *Hybrid Parallel-Competition + Coordinated Merge*

Karena sistem SOKA bersifat **submission berbasis kelompok** (kuota bersama, leaderboard bersama, 1 nilai final ★), namun tiap anggota juga ingin mencoba pendekatan masing-masing secara parsial, kita memakai pola **3 Fase**:

1. **Fase 1 — Eksplorasi Parsial Terstandar (30 Nov – 03 Des):**
   - Keempat anggota bekerja **independen (parsial)** pada 4 track algoritma yang **berbeda** di folder dan branch masing-masing.
   - Semua track wajib diuji memakai **1 standar benchmark lokal yang sama** (`6 public instances × 3 seeds`) agar skor `Q, S, E, K, Nilai` bisa dibandingkan secara objektif.
   - **Keuntungan strategis:** Menu [**Compare**](https://soka.it-its.id/c/hybrid-2026/compare) di SOKA Judge membutuhkan hingga **5 submission graded** untuk dokumen Final Project Minggu 15. Eksplorasi 4 pendekatan berbeda dari 4 anggota otomatis menyediakan variasi algoritma yang sah untuk dibandingkan di laporan!

2. **Fase 2 — Early Graded Lock-In & Hybridisasi (04 – 07 Des):**
   - Begitu **Graded run** dibuka (`04 Des 00:00 WIB`), track yang paling siap langsung dikirim ke server untuk **mengunci hak pakai algoritma** terhadap **Aturan Top 10** (tim yang mengirim graded lebih awal tetap boleh memakai pendekatan tersebut meski ada tim lain di Top 10 dengan kemiripan kode ≥ 60%).
   - Setelah melihat rincian nilai per hidden instance (`H-G1`..`H-S3`), kita menggabungkan komponen terbaik dari masing-masing track (mis. *warm-start* Track A + *local repair* Track B + *metaheuristic search* Track C + *budget adaptation* Track D) menjadi **Champion Hybrid Solver**.

3. **Fase 3 — Fine-Tuning, Compare & Siap Ujian Lisan (08 – 11 Des):**
   - Optimalkan Champion Hybrid untuk menaikkan titik lemah pada hidden instance tertentu (terutama tier *tight* vs *normal* dan family *SDSC*).
   - Tandai submission terbaik sebagai **final (`★`)**, susun **Compare** (hingga 5 submission graded), lengkapi **Strategy Card**, dan lakukan simulasi **Ujian Lisan** bersama agar ke-4 anggota memahami setiap baris kode final.

---

## 3. Pembagian Kerja 4 Anggota (*Dual-Hat*: Track Parsial + Peran Koordinasi)

Setiap anggota memegang **1 Track Algoritma Parsial** (boleh bereksperimen bebas di folder sendiri) sekaligus **1 Peran Koordinasi Tim** (menjaga agar kelompok tetap sinkron).

| Anggota | Nama / NRP | Track Algoritma Parsial | Peran Koordinasi Tim | Target Output Utama |
| :--- | :--- | :--- | :--- | :--- |
| **Anggota 1** | **Rayhan Agnan Kusuma** (`5027241102`) | **Track A:** *Constructive Heuristics & Warm-Start* | **Repo & Benchmark Lead** | Portofolio heuristik 0/low-FE (`Q ≥ 55`, `E @ 10% ≥ 70`, `K ≥ 85`) + skrip benchmark lokal standar (`6×3`). |
| **Anggota 2** | **Ahmad Idza Anafin** (`5027241017`)   | **Track B:** *Surrogate-Assisted Local Search* (ILS / VNS / LNS / Tabu) | **Surrogate & Performance Lead** | Operator neighborhood + repair SLA/cost + kalibrasi estimasi vs aktual + optimasi CPU `< 80% cpu_limit_s`. |
| **Anggota 3** | `[Isi Nama / NRP]` | **Track C:** *Surrogate-Assisted Metaheuristic* (GA / DE / PSO / Memetic) | **Submission, Quota & Leaderboard Coordinator** | Populasi hemat FE + kontrol varians (`S ≥ 95`) + manajemen antrean `Queue`, kuota `10/hari`, & pantau Top 10. |
| **Anggota 4** | `[Isi Nama / NRP]` | **Track D:** *Hybrid / Adaptive Budget-Aware Solver* | **Strategy Card, Compare & Oral-Exam Lead** | Arsitektur **Champion Hybrid** (adaptif *tight* vs *normal*) + **Strategy Card** + materi `Compare` & Ujian Lisan. |

### Rincian Tugas Per Anggota

- **Anggota 1 — Track A (*Constructive Heuristics & Warm-Start*) & Repo/Benchmark Lead**
  - Mengembangkan beberapa konstruksi awal cepat (0 FE atau 1–10 FE): variasi **Max-Min + EDD**, **MCT + Slack**, **Cost-Efficiency Ratio**, dan **RAM-constrained greedy** agar cocok untuk semua family (`GoCJ`, `Synthetic`, `SDSC`).
  - Menyediakan fungsi `build_initial_pool(problem, rng)` yang dapat langsung diimpor atau disalin ke solver lain sebagai **warm-start** (kunci skor **Efficiency E** pada checkpoint 10% FE).
  - Menjaga kerapian branch `main`, `SSOT.md`, dan membuat skrip benchmark otomatis di `tools/` yang memanggil `judge.py --json` untuk 6 public instance × 3 seed.

- **Anggota 2 — Track B (*Surrogate-Assisted Local Search*) & Surrogate/Performance Lead**
  - Merancang operator lokal cerdas: pindah VM (`relocate`), tukar urutan (`swap` prio di VM yang sama), pemindahan task kritis penyebab makespan/tardiness tinggi, dan **repair operator** untuk pelanggaran `cost_max` & deadline.
  - Membangun **FE Deduplication Cache** agar kombinasi `(tuple(assign), tuple(prio))` yang pernah dikirim ke `evaluate()` tidak pernah membuang 1 FE lagi.
  - Menganalisis perbedaan hasil `problem.surrogate()` vs `evaluate()` serta distribusi durasi & bias estimasi vs aktual menggunakan dataset mentah di [`datasets/`](./datasets/README.md) (`GoCJ_Dataset_1000.txt`, `SDSC-SP2-1998-4.2-cln.swf.gz`) + [`soka-kit/calibration.json`](./soka-kit/calibration.json) tanpa overfitting ke 6 public instance, serta menjaga runtime tetap aman di bawah `0.80 * problem.cpu_limit_s` (memakai `time.process_time()`).

- **Anggota 3 — Track C (*Surrogate-Assisted Metaheuristic*) & Submission/Quota/Leaderboard Coordinator**
  - Mengeksplorasi algoritma berbasis populasi/evolusi (mis. Memetic GA, Differential Evolution diskrit, atau Hybrid PSO) dengan **surrogate pre-screening**: bangkitkan puluhan kandidat, saring dengan `problem.surrogate()`, lalu kirim hanya top-$k$ ke `evaluate()`.
  - Menekan varians antar-seed agar **Consistency `S` ≥ 95** (kombinasi seed awal deterministik dari Track A + penggunaan `rng` SDK secara terkendali).
  - Menjadi **gatekeeper tunggal** untuk pengiriman ke server (`Test run` & `Graded`), mencatat semua hasil di Papan Skor Eksperimen (§8), memastikan tidak ada tabrakan antrean (`1 job graded aktif/kelompok`), serta rutin mengecek [Leaderboard Gabungan](https://soka.it-its.id/c/hybrid-2026/leaderboard) demi **Aturan Top 10**.

- **Anggota 4 — Track D (*Hybrid / Adaptive Budget-Aware Solver*) & Strategy Card/Compare/Oral-Exam Lead**
  - Merancang solver **Hybrid adaptif** yang membedakan strategi berdasarkan `problem.budget` dan `problem.n` (tier **tight** `1.500–5.000 FE` vs tier **normal** `6.000–20.000 FE`) serta menggabungkan ide terbaik dari Track A, B, dan C menjadi **Champion Hybrid**.
  - Mengisi dan mengarsipkan **Strategy Card** wajib setiap Graded run (ide algoritma, strategi budget & surrogate, penanganan deadline/cost cap/RAM, serta **deklarasi AI yang jujur**).
  - Menyiapkan 5 submission graded terbaik untuk menu **Compare** (kebutuhan dokumen Minggu 15) serta memimpin sesi bedah kode menjelang **Ujian Lisan**.

---

## 4. Strategi Teknis Optimasi (Berdasarkan Bedah `soka_sdk.py` & `scoring.py`)

### A. Pemetaan 4 Komponen Skor ke Desain Solver

1. **Efficiency `E` (15%) — Menang di 10%, 25%, dan 50% Budget FE:**
   - `scoring.py` mengevaluasi `quality(best_so_far)` saat FE terpakai tepat **10%**, **25%**, dan **50%**.
   - **Aturan Wajib:** Jangan pernah memulai dari solusi acak! Gunakan **0-FE surrogate screening** atas berbagai heuristik konstruktif (Track A), pilih top 1–5 terbaik versi surrogate, lalu langsung evaluasi di awal agar checkpoint **10% FE** sudah berada di atas skor Heuristic (≥ 50–70).

2. **Compliance `K` (15%) — Nol Pelanggaran Keras:**
   - Pastikan 100% assignment hanya memilih `j in problem.eligible_vms(i)` (constraint RAM). Jika tidak, solusi **infeasible** (`K = 0`).
   - Prioritas dalam VM (`prio`): urutkan berdasarkan `deadline` (**EDD**) atau **slack** (`deadline[i] - est_exec_time`) agar porsi task terlambat (`> deadline + 0.05 s`) dan rata-rata tardiness minimal.
   - Cek `problem.constraints.get("cost_max")` dan `problem.constraints.get("deadline_s")`: karena bobot penalty sangat besar (`lambda = 3.0`), sediakan **cost-cap repair** yang memindahkan task berbiaya tinggi dari `XLARGE`/`LARGE` ke `MEDIUM`/`SMALL` bila estimasi biaya mendekati atau melewati `cost_max`.

3. **Quality `Q` (60%) — Kalahkan GA (80) dan Kejar BKS (100):**
   - **Jangan percaya buta pada `problem.surrogate()`:** Surrogate memakai `est_length`, sedangkan `evaluate()` memakai durasi aktual (bisa 4–5× lebih cepat untuk job pendek atau 1.3–1.5× lebih lambat untuk job tertentu).
   - Gunakan surrogate hanya sebagai **penyaring kasar (*pre-filter*)**, lalu manfaatkan feedback dari `evaluate()` untuk mempertahankan populasi/solusi terbaik berdasarkan **fitness aktual**.
   - **Strategi berbeda per Budget Tier:**
     - **Tier Tight (`1.500 – 5.000 FE`, contoh `P-G-T`, `P-R-T`, `P-S-T`, `H-G1`, `H-R1`, `H-R3`, `H-S2`):** Hindari metaheuristik berpopulasi besar yang boros FE. Gunakan warm-start kuat + *Surrogate-Assisted Local Search* (bangkitkan 40–100 tetangga gratis via `surrogate`, evaluasi hanya top 1–4 kandidat unik per iterasi).
     - **Tier Normal (`6.000 – 20.000 FE`, contoh `P-G-N`, `P-R-N`, `P-S-N`, `H-G2`, `H-G3`, `H-R2`, `H-S1`, `H-S3`):** Gunakan fase eksplorasi global (memetic/ILS/ALNS dengan batching surrogate) pada 60% budget pertama, lalu alihkan ke *focused local refinement* & *repair* pada sisa budget.

4. **Consistency `S` (10%) — Tekan CV Antar-Seed ≤ 0.5%:**
   - Mulai dengan **portofolio heuristik deterministik** sebelum fase stokastik.
   - Selalu gunakan objek `rng` yang diberikan `solve(problem, evaluate, rng)` (jangan membuat `random.Random()` baru dengan seed tetap atau acak sistem).

### B. Guardrails Teknis Wajib (`soka_sdk.py`)

- **Satu berkas `.py` mandiri** (maks. `1 MB`): saat diupload ke SOKA Judge, semua helper (heuristik, operator, cache) harus berada **di dalam satu file `.py`** yang sama dan hanya mengimpor `soka_sdk`, Python stdlib, `numpy`, atau `scipy` (tanpa akses internet).
- **FE Deduplication Cache:** Setiap panggilan `evaluate()` memotong 1 FE **meskipun schedule identik dikirim dua kali**. Simpan `seen = set()` berisi key hashable (mis. `(tuple(assign), tuple(effective_order))`) sebelum memanggil `evaluate()`.
- **CPU Time Limit (`time.process_time()`):** Selalu hentikan loop secara aman ketika `time.process_time() >= 0.80 * problem.cpu_limit_s` (menggunakan CPU time, bukan `time.time()`), agar SDK masih punya waktu mengirim solusi final.
- **Exception Handling:** Bungkus loop pencarian dengan `try ... except BudgetExhausted:` dan selalu `return best_assign, best_prio` yang berasal dari evaluasi resmi terbaik.
- **Stdout vs Stderr:** Jangan pernah memanggil `print(...)` ke `stdout` (dipakai protokol JSON judge). Selalu gunakan `print(..., file=sys.stderr)`.
- **Anti-Overfitting:** Jangan hardcode parameter berdasarkan `problem.id` public instance (`P-*`); validasi bahwa logika adaptif hanya membaca properti umum (`problem.n`, `problem.m`, `problem.budget`, `problem.cpu_limit_s`, `problem.constraints`, `problem.weights`).

---

## 5. Struktur Folder, Konvensi Git & Perintah Uji Lokal

### A. Struktur Folder Kerja yang Disepakati

```text
2. FP SOKA/
├── README.md                          # Index repositori
├── SSOT.md                            # Dokumen ini (Single Source of Truth)
├── .gitignore                         # Ignore cache Python, venv, OS artifacts
├── panduan/README.md                  # Dokumentasi panduan SOKA Judge
├── soal/README.md                     # Dokumentasi soal Hybrid Task Scheduling 2026
├── datasets/                          # Dataset mentah resmi (GoCJ_Dataset_1000.txt, SDSC-SP2-1998-4.2-cln.swf.gz)
├── Public Instance Untuk Latihan/     # 6 JSON public instance (P-G-N..P-S-T)
├── soka-kit/                          # Kit resmi (JANGAN ubah isi judge/oracle/instances)
├── tools/                             # Skrip benchmark lokal bersama (6 public × 3 seed)
├── experiments/                       # Area kerja PARSIAL tiap anggota (anti-konflik)
│   ├── member1_track_a/
│   ├── member2_track_b/
│   ├── member3_track_c/
│   └── member4_track_d/
└── submissions/                       # Kandidat final .py siap upload + Strategy Card .md
```

### B. Alur Git Anti-Konflik (4 Orang)

- **`main`:** Selalu dalam kondisi stabil & teruji. Hanya berisi dokumentasi (`SSOT.md`, `panduan/`, `soal/`), `tools/`, dan folder `submissions/` yang sudah lulus uji lokal.
- **Branch kerja parsial:** Setiap anggota bekerja di branch sendiri, misal:
  - `exp/m1-heuristics` (hanya menyentuh `experiments/member1_track_a/`)
  - `exp/m2-local-search` (hanya menyentuh `experiments/member2_track_b/`)
  - `exp/m3-metaheuristic` (hanya menyentuh `experiments/member3_track_c/`)
  - `exp/m4-hybrid` (hanya menyentuh `experiments/member4_track_d/`)
- **Aturan Merge:** Karena tiap anggota mengedit sub-folder `experiments/` masing-masing, merge ke `main` via Pull Request tidak akan menimbulkan merge conflict.

### C. Perintah Uji Lokal Standar

```bash
# 1. Benchmark otomatis 18 run (6 public instances × 3 seeds) dari root repo (Paralel & Cepat)
python3 tools/benchmark.py soka-kit/examples/edd_mct.py
python3 tools/benchmark.py experiments/member1_track_a/solver.py --jobs 6

# 2. Uji cepat 1 instance langsung dengan local judge dari folder soka-kit/
cd soka-kit
python3 judge.py run ../experiments/member1_track_a/solver.py --instance instances/P-G-T.json --seed 1
```

**Standar Benchmark Lokal Wajib Sebelum Klaim Skor:**
Jalankan pada seluruh **6 public instance** (`P-G-N`, `P-G-T`, `P-R-N`, `P-R-T`, `P-S-N`, `P-S-T`) × **3 seed** (`seed 1, 2, 3` = **18 run**), lalu hitung rata-rata `Q`, `S`, `E`, `K`, dan perkiraan `Nilai` dengan `scoring.py`.

> **Catatan Penting (`Public Instance Untuk Latihan/` vs `soka-kit/instances/`):**  
> Berkas di `Public Instance Untuk Latihan/P-*.json` isinya identik dengan `soka-kit/instances/P-*.json` (hanya data publik tanpa `.oracle.json`). Saat menjalankan `judge.py` secara lokal, **selalu arahkan `--instance` ke `soka-kit/instances/P-*.json`** karena `judge.py` membutuhkan berkas pasangan `P-*.oracle.json` di folder yang sama.

---

## 6. Alur Pengerjaan & Timeline (30 Nov – 11 Des 2026)

| Tanggal | Fase | Fokus Utama | PIC | Target Keluaran |
| :--- | :--- | :--- | :--- | :--- |
| **30 Nov** *(Hari 1)* | **Setup & Baseline (`✅ SELESAI`)** | Struktur `experiments/member1..4/`, `tools/benchmark.py`, `submissions/`, `soka-kit/`, `Public Instance Untuk Latihan/`, dan `datasets/` (`GoCJ` + `SDSC`) sudah siap. Baseline 18 run (`6 public × 3 seed`) untuk `edd_mct.py` (**Nilai 56 / C**) & `local_search.py` (**Nilai 66 / B**) selesai dijalankan dan dicatat di §8. | Semua (Lead: M1) | Struktur kerja siap & baseline skor lokal tercatat lengkap di §8 (`✅`). |
| **01–02 Des** *(Hari 2–3)* | **Eksplorasi Parsial (`✅ M1 Selesai; M2–M4 Pending`)** | M1 menyelesaikan `track_a_v1.py` (**81 / AB**) → `track_a_v2.py` (**86 / Grade A**, `S=100.0`) + panduan [`WARM_START_HANDOFF.md`](./experiments/member1_track_a/WARM_START_HANDOFF.md) untuk M2/M3/M4. | M1, M2, M3, M4 | Track A tembus **Grade A (86)** (`✅`); menunggu PR M2–M4. |
| **03 Des** *(Hari 4)* | **Audit, Stress-Test & Paket Lock-In (`✅ Siap Lock-In`)** | Audit branch remote, stress-test skenario hidden-instance (`n=1000`, `cost_max`, `deadline_s`, RAM), siapkan paket Lock-In `submissions/v01_mhs_cal_hybrid_c6.py` (**Nilai 86 / Grade A**) + Strategy Card, merge ke `main`, dan susun `LAPORAN_ANGGOTA_1.md`. | Semua (Lead: M1 & M3) | Paket Lock-In `MHS-CalHybrid-C6` + Strategy Card siap submit **04 Des 00:00 WIB** (`✅`). |
| **04 Des 00:00 WIB** *(Hari 5)* | **Graded Dibuka — Lock-In (`#61: 83/AB`) & Paket Backup Penuh (`v02/v03/v04` Lokal Selesai ✅)** | Lock-In #1 (`MHS-CalHybrid-C6`, **Submission #61**, `00:50 WIB`) lulus **27/27 `OK` & CloudSim `✓ match`** (`83 / 100 · AB`). Berdasarkan diagnosis 9 hidden instance, M1 membangun & memverifikasi (18 run + 5 stress-test) paket lengkap lokal lintas 3 kategori: **`v02` Champion Hybrid (`88/A`, `Q=89.6, S=100.0`)**, **`v03` Metaheuristic `SAMA-GA-C6` (`86/A`)**, dan **`v04` Pure Heuristic (`76/AB`, `52 FE`)** — seluruhnya disimpan **lokal** menunggu review/upload. | M1 *(Lead Lock-In + Backup B/C/D)* | Lock-In #61 aman (`✅`) + 3 solver baru terverifikasi (18 run + 5 stress-test) siap upload `Compare` & Champion `★` (`✅` lokal). |
| **05–07 Des** *(Hari 6–8)* | **Hybridisasi & Iterasi** | Gabungkan komponen unggulan Track A/B/C/D menjadi **Champion Hybrid**. Fokus perbaikan di family/tier yang nilainya paling rendah (mis. SDSC / tight budget). | Semua (Lead: M2 & M4) | Champion Hybrid v1–v3 menembus target Nilai ≥ 80–86+. |
| **08–09 Des** *(Hari 9–10)* | **Stabilitas & Compare Pool** | Tekan CV antar-seed (`S ≥ 95`), optimalkan `E @ 10% FE`, serta pastikan ada hingga **5 submission graded** berbeda/progresif untuk menu `Compare`. | M3 & M4 | Target Nilai ≥ 86 tercapai stabil; 5 kandidat `Compare` siap. |
| **10 Des** *(Hari 11)* | **Code Freeze & Strategy Card** | Tandai submission terbaik sebagai **final (`★`)**, verifikasi tampilan `Compare` (dokumen Minggu 15), finalisasi Strategy Card & deklarasi AI. | M4 & M3 | Submission `★` terkunci; seluruh dokumen rapi di repo. |
| **11 Des** *(Hari 12)* | **Buffer & Simulasi Ujian Lisan** | Buffer perbaikan darurat sebelum **23:59 WIB** + sesi bedah kode 4 anggota (simulasi tanya-jawab baris kode, FE, & Strategy Card). | Semua (Lead: M4) | 4/4 anggota lolos checklist Ujian Lisan (§8). |

---

## 7. Protokol Gatekeeping & Pembagian Kuota Submission

### A. Aturan Kuota Server
- **Test run:** maksimal **1 per 2 menit** per kelompok (pilih 1 public instance, log `stderr` ditampilkan, tidak dinilai).
- **Graded run:** maksimal **10 per hari** per kelompok (reset **00:00 WIB**), maksimal **1 job graded aktif** di queue pada satu waktu.

### B. Alokasi Kuota 10 Graded / Hari (Mulai 04 Des)
- **Fase Lock-In & Eksplorasi Track (04–05 Des):** Maksimal **2 graded/track** (total 8) + **2 cadangan** untuk perbaikan cepat, agar tiap anggota tetap punya kesempatan menguji pendekatan parsialnya di hidden instance.
- **Fase Hybridisasi & Tuning (06–10 Des):** Seluruh kuota harian difokuskan pada iterasi **Champion Hybrid** dan variasi pembanding untuk `Compare` (wajib persetujuan minimal 2 anggota sebelum upload).

### C. Checklist Wajib Sebelum Upload Graded
1. Sudah lulus **18 run lokal** (`6 public × 3 seed`) tanpa error/infeasible dan runtime aman (`< 80% cpu_limit_s`).
2. Sudah lulus minimal **1× Test run** di server untuk memastikan tidak ada masalah import, memory, atau `stdout` kotor.
3. Sudah mengecek [Leaderboard Gabungan](https://soka.it-its.id/c/hybrid-2026/leaderboard): nama algoritma unik & kode orisinal (hindari pelanggaran **Aturan Top 10** kemiripan ≥ 60%).
4. **Strategy Card** sudah ditulis lengkap dan sesuai isi kode aktual (termasuk deklarasi AI).
5. File disalin ke `submissions/` dengan penamaan jelas (mis. `v01_hybrid_c6.py` + `v01_strategy.md`), dan antrean `Queue` kelompok sedang kosong.

---

## 8. Papan Skor Eksperimen, Template Strategy Card & Checklist Ujian Lisan

### A. Log Eksperimen Bersama

| ID / Versi | Tanggal | PIC | Algoritma & Track | Kategori | Local Avg (`Q / S / E / K → Nilai`) | Server Graded (`Q / S / E / K → Nilai`) | Final `★` | Catatan / Hipotesis |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| `base-01` | 30 Nov | M1 | `soka-kit/examples/edd_mct.py` | Heuristic | `45.0 / 100.0 / 45.0 / 82.8 → 56 (C)` | *N/A (Baseline)* | — | Baseline 0 FE (`CPMK-1=82.8, CPMK-2=45.0, CPMK-3=52.9`) |
| `base-02` | 30 Nov | M1 | `soka-kit/examples/local_search.py` | Hybrid | `61.6 / 90.2 / 59.9 / 71.2 → 66 (B)` | *N/A (Baseline)* | — | Baseline surrogate local search (`CPMK-1=71.2, CPMK-2=59.9, CPMK-3=65.7`) |
| `tA-v1` | 01 Des | M1 | `experiments/member1_track_a/track_a_v1.py` | Heuristic/Hybrid | `81.2 / 100.0 / 76.7 / 73.6 → 81 (AB)` | *Belum upload* | — | Branch `exp/m1-rayhan`; `FastSurrogate` + `build_initial_pool` + combo-batch (`CPMK-1=73.6, CPMK-2=76.7, CPMK-3=83.9`) |
| `tA-v2` | 02 Des | M1 | `experiments/member1_track_a/track_a_v2.py` | Hybrid | `86.6 / 100.0 / 84.3 / 78.7 → 86 (A)` | *Belum upload* | — | Branch `exp/m1-rayhan`; tembus **Grade A**! Deadline-anchored Moore-Hodgson + 0-FE 4-bin calibration + ILS + Direct-Oracle Tier/Priority Rescue (`CPMK-1=78.7, CPMK-2=84.3, CPMK-3=88.5`; `P-R-T` naik +12.9 ke `82.3`) |
| `v01` *(Lock-In #61)* | 04 Des | M1 | `submissions/v01_mhs_cal_hybrid_c6.py` (`MHS-CalHybrid-C6`) | Hybrid | `86.6 / 100.0 / 84.3 / 78.8 → 86 (A)` | **`83.0 / 95.9 / 80.1 / 75.2 → 83 (AB)`** | — | **Submission #61** (`00:50 WIB`, `sha256 e08cce01b5cc`): 27/27 `OK` + CloudSim `✓ match` (`CPMK-1=75.2, CPMK-2=80.1, CPMK-3=84.9`); bottleneck utama: wall-guard gVisor di `H-G2/G3/R2/R3/S3` (17%–36% FE) & `K=57.3` di `H-S2` |
| `v02` *(Sub #66)* | 04 Des | M1 *(Backup B+D)* | `submissions/v02_oracle_probe_hybrid_c6.py` (`OP-CalHybrid-C6`) | Hybrid | `89.6 / 100.0 / 85.8 / 78.7 → 88 (A)` | **`86.1 / 95.2 / 82.9 / 75.7 → 85 (AB)`** | — | **Submission #66** (`03:26 WIB`): **27/27 `OK` & CloudSim `✓ match`** (`CPMK-1=75.7, CPMK-2=82.9, CPMK-3=87.4`); melesat di `H-G3` (`+9.3 Q`), `H-R2` (`92.0 Q, 100 S`), `H-G2` (`+5.6 Q`). |
| `v03` *(Backup Track C)* | 04 Des | M1 *(Backup C)* | `submissions/v03_sama_ga_c6.py` (`SAMA-GA-C6`) | Metaheuristic | **`86.9 / 98.6 / 83.1 / 76.5 → 86 (A)`** | *Siap Upload (`Compare` Slot #2)* | — | Surrogate-Assisted Memetic Genetic Algorithm (`(μ+λ)` elitist, 3 RAM-feasible crossovers, adaptive mutation + hyper-mutation, Lamarckian repair; `CPMK-1=76.5, CPMK-2=83.1, CPMK-3=88.6`; 5/5 stress-test `OK` & `pen=0.0`) |
| `v04` *(Baseline Heur)* | 04 Des | M1 *(Track A)* | `submissions/v04_mhs_portfolio_heur_c6.py` (`MHS-Portfolio-Heur-C6`) | Heuristic | **`72.9 / 100.0 / 72.9 / 74.5 → 76 (AB)`** | *Siap Upload (`Compare` Slot #1)* | — | Pure deterministic multi-heuristic + Moore-Hodgson portfolio (`~52 FE`, `CV=0.00%`, `0.8s–4.8s`; +20 poin di atas `edd_mct`, +10 poin di atas `local_search`; 5/5 stress-test `OK`) |
| `v05` *(Iterasi Pasca-#66)* | 04 Des | M1 *(Track A)* | `submissions/v05_tomo_sla_hybrid_c6.py` (`TomoSLA-Hybrid-C6`) | Hybrid | **`89.8 / 99.7 / 86.4 / 78.2 → 89 (A)`** | *Arsip lokal (disalip `v06`)* | — | Memperbaiki 4 bottleneck PDF `#66` (`eff_prog`, Pure Phase-3 pacing, deterministic `xover_p2`, un-shrunk final SLA rescue; `5/5` stress-test `OK`, `pen=0.0`) |
| `tB-v2` *(Sub #156)* | 04 Des | M2 | `origin/exp/m2-local-search` (`track_b_v2`) | Hybrid | `—` | **`87.5 / 98.2 / 85.2 / 79.2 → 87 (A)`** | — | **Submission #156** (M2 Track B): menembus **Grade A** pertama di server! |
| `tB-v3` *(Sub #161)* | 04 Des | M2 | `origin/exp/m2-local-search` (`MeasuredSA-LS` / `track_b_v3.py`) | Hybrid | `94.3 / 99.5 / 89.2 / 78.2 → 92 (A)` | **`94.2 / 99.1 / 90.6 / 78.6 → 92 (A)`** | — | **Submission #161** (`MeasuredSA-LS`, `1eebfdc`): terobosan Empirical-Bayes + 1-PE Ballast Measurement + Soft-Makespan SA (`92/A` server!). |
| **`v06`** *(Sub #203 — Final `★` 🏆)* | **05 Des** | **M1 + M2** | `submissions/v06_multitier_id_mhsa_c6.py` (**`MultiTierID-MHSA-C6`**) | **Hybrid** | `99.1 / 100.0 / 98.5 / 82.2 → 97 (A)` | **`98.13 / 100.0 / 97.63 / 82.60 → 96 (A)`** *(`95.91` raw)* | ★ | **Submission #203** (`05 Des`): **9/9 hidden menang atas `#161` (`+4.13` raw, `S=100.0` di 27/27 run, `H-G1=98.55`, `H-R2=97.48`, `H-G2=97.00`)!** Naik ke `#2` Leaderboard Gabungan (hanya `0.66` poin dari `#1` `C-8`). Gabungan Track A + Track B: 2-Wave 3-Tier Cascade + Empty-Anchor VM (`min_B≡0`) + 0-FE Reinversi, Two-Phase High-SLA SA → Rubric-Φ Polish, Exact Moore-Hodgson, Rank Compression, Combo Acceptance, `0.997·Cmax` cushion, & `model_gap` hidden-jitter guard (`5/5 PASS, pen=0.0000`, `75.6 KB` pure stdlib). |
| `tC-v1` | — | M3 | `[Track C — Menunggu PR]` | Metaheuristic | `—` | `—` | — | — |
| `tD-v1` | — | M4 | `[Champion Hybrid — Menunggu PR]` | Hybrid | `—` | `—` | — | — |

#### Rincian Baseline Hari 1 per Instance (`6 Public Instances × 3 Seeds = 18 Run`)

**1. `base-01` — `soka-kit/examples/edd_mct.py` (`0 FE`, Deterministic Heuristic)**

| Instance | Family | Tier | `N` | `M` | Budget | Median Fitness | `CV%` | `FE Avg` | `Q` | `S` | `E` | `K` | Total |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | GoCJ | normal | 600 | 40 | 12,000 | `1.3964` | `0.00%` | `0` | `47.6` | `100.0` | `47.6` | `86.4` | `58.7` |
| **P-G-T** | GoCJ | tight | 300 | 20 | 1,500 | `1.3169` | `0.00%` | `0` | `48.4` | `100.0` | `48.4` | `81.8` | `58.5` |
| **P-R-N** | Synthetic | normal | 800 | 52 | 16,000 | `1.2084` | `0.00%` | `0` | `42.6` | `100.0` | `42.6` | `85.7` | `54.8` |
| **P-R-T** | Synthetic | tight | 500 | 32 | 2,500 | `2.0037` | `0.00%` | `0` | `42.2` | `100.0` | `42.2` | `80.2` | `53.7` |
| **P-S-N** | SDSC | normal | 600 | 40 | 12,000 | `2.0069` | `0.00%` | `0` | `44.3` | `100.0` | `44.3` | `76.5` | `54.7` |
| **P-S-T** | SDSC | tight | 300 | 20 | 1,500 | `1.8047` | `0.00%` | `0` | `45.1` | `100.0` | `45.1` | `86.2` | `56.8` |
| **Rata-rata** | — | — | — | — | — | — | **`0.00%`** | **`0`** | **`45.0`** | **`100.0`** | **`45.0`** | **`82.8`** | **`56 (Grade C)`** |

**2. `base-02` — `soka-kit/examples/local_search.py` (Surrogate-Assisted Local Search)**

| Instance | Family | Tier | `N` | `M` | Budget | Median Fitness | `CV%` | `FE Avg` | `Q` | `S` | `E` | `K` | Total |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | GoCJ | normal | 600 | 40 | 12,000 | `1.2204` | `0.61%` | `3,444` | `68.0` | `97.5` | `68.5` | `82.1` | `73.1` |
| **P-G-T** | GoCJ | tight | 300 | 20 | 1,500 | `1.2204` | `1.17%` | `1,500` | `61.4` | `85.1` | `58.6` | `75.2` | `65.4` |
| **P-R-N** | Synthetic | normal | 800 | 52 | 16,000 | `0.9812` | `1.45%` | `3,840` | `75.3` | `78.9` | `72.0` | `86.7` | `76.9` |
| **P-R-T** | Synthetic | tight | 500 | 32 | 2,500 | `1.5995` | `0.26%` | `2,500` | `48.1` | `100.0` | `47.7` | `55.7` | `54.4` |
| **P-S-N** | SDSC | normal | 600 | 40 | 12,000 | `1.6104` | `0.56%` | `3,150` | `54.2` | `98.7` | `55.1` | `52.8` | `58.6` |
| **P-S-T** | SDSC | tight | 300 | 20 | 1,500 | `1.5384` | `1.36%` | `1,500` | `62.4` | `80.9` | `57.5` | `74.4` | `65.3` |
| **Rata-rata** | — | — | — | — | — | — | **`0.90%`** | **`2,656`** | **`61.6`** | **`90.2`** | **`59.9`** | **`71.2`** | **`66 (Grade B)`** |

#### Temuan & Diagnosis Penting dari Baseline Hari 1 (Target Aksi untuk 4 Track)

1. **Bottleneck CPU pada `problem.surrogate()` di Tier Normal (`P-G-N`, `P-R-N`, `P-S-N`):**
   - Pada tier *normal*, `local_search.py` hanya sempat memakai **24%–28% dari budget FE** (`3.444/12.000` di `P-G-N`, `3.840/16.000` di `P-R-N`, `3.150/12.000` di `P-S-N`) karena waktu CPU habis untuk memanggil `problem.surrogate()` penuh (`O(n log n)`) sebanyak 60× tiap 4 FE.
   - **Aksi Track B & C:** Gunakan **incremental / fast delta-surrogate** (hanya hitung ulang 1–2 VM yang berubah saat `relocate`/`swap`) atau vektorisasi `numpy` agar bisa menghabiskan 100% budget FE di tier *normal*.
2. **Penurunan Compliance `K` dari `82.8` (`edd_mct`) ke `71.2` (`local_search`), terutama di `P-R-T` (`55.7`) dan `P-S-N` (`52.8`):**
   - Mutasi `swap` acak pada `prio` di `local_search.py` merusak urutan **EDD (Earliest Due Date)** sehingga meningkatkan jumlah task yang terlambat (`SLA`).
   - **Aksi Track A & B:** Pertahankan urutan `prio` berbasis **EDD / Slack** di dalam tiap VM dan tambahkan operator repair khusus untuk task terlambat & `cost_max`.
3. **Kesenjangan Warm-Start (`Q = 45.0` vs Anchor Best Heuristic `50.0`):**
   - Anchor `Best Heuristic (50)` dosen menggunakan **Max-Min + urutan EDD**, sedangkan `edd_mct.py` hanya memakai **EDD-MCT** (`Q = 45.0`).
   - **Aksi Track A:** Bangun portofolio multi-heuristik di awal (`Max-Min + EDD`, `Min-Min + EDD`, `EDD-MCT`, `Cost-Aware Greedy`) lalu evaluasi 4–6 kandidat terbaik di FE pertama agar `E @ 10%` dan `Q` langsung melompat.

#### Rincian Hasil Resmi Server — Submission #61 (`MHS-CalHybrid-C6`, `04 Des 2026 00:50 WIB`)

- **Ringkasan:** **Nilai `83 / 100 (AB)`** · `Q = 83.0` · `S = 95.9` · `E = 80.1` · `K = 75.2` · `CPMK-1 = 75.2` · `CPMK-2 = 80.1` · `CPMK-3 = 84.9` · **27/27 `OK` & CloudSim `✓ match`** · `sha256 e08cce01b5cc`.

| Instance | Family | `N` / Budget | FE Terpakai (3 seed) | Wall Time | Median Fit | `Q` | `S` | `E` | `K` | DI | SLA Viol. | Diagnosis Bottleneck |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **H-G1** | GoCJ | 300 / 1,500 | 1,500 / 1,500 / 1,500 (`100%`) | 9.1–9.2s | `1.0955` | 82.8 | 91.3 | 75.5 | 78.7 | 0.23–0.27 | 10–16 | Seed #1 tembus `1.0765` (MS 1423), #2/#3 tertahan `1.095–1.098` |
| **H-G2** | GoCJ | 600 / 12,000 | **4,365 / 4,396 / 4,298 (`36%`)** | **46.8–46.9s** | `1.1425` | 81.2 | 100.0 | 79.8 | 73.9 | 0.24–0.30 | 31–34 | **Wall-guard gVisor (64% FE terbuang!)** + DI cukup tinggi |
| **H-G3** | GoCJ | 1000 / 20,000 | **3,806 / 3,815 / 3,641 (`19%`)** | **74.8–75.1s** | `1.1864` | **74.7** | 95.0 | **72.5** | 74.7 | **0.34–0.49** | 61–65 | **Wall-guard (81% FE terbuang!) + DI sangat tinggi (0.34–0.49)** |
| **H-R1** | SYN | 500 / 2,500 | 2,500 / 2,500 / 2,500 (`100%`) | 25.3–25.8s | `1.4325` | 83.1 | 100.0 | 77.9 | **70.3** | 0.14–0.17 | 25–26 | `K` rendah (`70.3`) & konvergensi awal lambat (`E=77.9`) |
| **H-R2** | SYN | 800 / 16,000 | **4,641 / 4,682 / 4,706 (`29%`)** | **74.8–74.9s** | `0.9848` | 84.1 | **77.3** | 81.2 | 86.0 | 0.20–0.28 | 46–55 | **Wall-guard (71% FE terbuang!)** + Seed #2 terjebak (`1.0114` vs `0.9759`) |
| **H-R3** | SYN | 1000 / 5,000 | **3,497 / 3,620 / 3,487 (`71%`)** | **74.8–75.1s** | `1.4755` | 84.5 | 100.0 | 82.8 | 76.9 | 0.16–0.17 | 91–96 | **Wall-guard (29% FE terbuang!)** meski tier tight |
| **H-S1** | SDSC | 300 / 6,000 | **5,268 / 5,953 / 6,000 (`96%`)** | **28.1–28.3s** | `1.4654` | 84.2 | 100.0 | 82.1 | 78.5 | 0.12 | 19–21 | Menyentuh wall-guard `28.3s / 30s` pada 2 dari 3 seed |
| **H-S2** | SDSC | 600 / 3,000 | 3,000 / 3,000 / 3,000 (`100%`) | 32.1–34.4s | `1.5465` | **87.3** | 99.2 | 85.2 | **57.3** | 0.15–0.19 | 54–57 | **`K` terendah (`57.3`) padahal `Q=87.3`** — trade-off SLA demi hemat cost tipis |
| **H-S3** | SDSC | 1000 / 20,000 | **3,477 / 3,386 / 3,522 (`17%`)** | **74.9–75.0s** | `1.4365` | 85.4 | 100.0 | 84.4 | 80.2 | 0.16–0.19 | 74–75 | **Wall-guard (83% FE terbuang!)** — potensi tembus `Q=92+` bila FE tuntas |
| **Rata-rata** | — | **27 run** | — | — | — | **83.0** | **95.9** | **80.1** | **75.2** | — | — | **Dipecahkan oleh `v02` (`#66`: `85/AB`) & dilanjutkan ke `v05` (target solid Grade A `88–90+`)** |

#### Rincian Hasil Resmi Server — Submission #66 (`OP-CalHybrid-C6` / `v02`, `04 Des 2026 03:26 WIB`)

- **Ringkasan:** **Nilai `85 / 100 (AB)`** *(tepat `84.97`, hanya `0.53` poin dari Grade A `86`!)* · `Q = 86.1 (+3.1)` · `S = 95.2` · `E = 82.9 (+2.8)` · `K = 75.7 (+0.5)` · `CPMK-1 = 75.7` · `CPMK-2 = 82.9` · `CPMK-3 = 87.4 (+2.5)` · **27/27 `OK` & CloudSim `✓ match`**.

| Instance | Family | `N` / Budget | FE Terpakai (`v01 → v02`) | Wall Time | Median Fit (`v01 → v02`) | `Q` (Δ) | `S` | `E` | `K` | DI | SLA Viol. | Diagnosis untuk `v05` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **H-G1** | GoCJ | 300 / 1,500 | 1,500 (`100%`) | `6.3–6.6s` | `1.0955 → 1.0784` | **86.3** (`+3.5`) | 88.7 | 77.3 | 81.3 | 0.15–0.25 | 9–13 | Seed #3 tembus `1.0658` (`DI 0.154`), #2 tertahan `1.0925` (`S=88.7`) |
| **H-G2** | GoCJ | 600 / 12,000 | `4.3K → 6.8K (57%)` | `47.4s` | `1.1425 → 1.1223` | **86.8** (`+5.6`) | 83.6 | 83.9 | 77.1 | 0.16–0.22 | 25–35 | Seed #1 `1.1134`, #3 `1.1465` (`S=83.6`); `final_sla` tak sempat jalan (57% FE) |
| **H-G3** | GoCJ | 1000 / 20,000 | `3.8K → 6.4K (32%)` | `75.6–75.9s` | `1.1864 → 1.1524` | **84.0** (`+9.3`) | 84.3 | 80.4 | 75.3 | 0.20–0.41 | 56–71 | Lompatan **+9.3 Q**! `_dynamic_batch_k` baru aktif di `2.400 FE` & `final_sla` tak jalan |
| **H-R1** | SYN | 500 / 2,500 | 2,500 (`100%`) | `17.8–18.2s` | `1.4325 → 1.4263` | **85.8** (`+2.7`) | 100.0 | 81.1 | **66.7** | 0.13–0.14 | 27–30 | `K` masih `66.7` — butuh final compliance polish lebih sistematis |
| **H-R2** | SYN | 800 / 16,000 | `4.7K → 8.0K (50%)` | `75.5–75.7s` | `0.9848 → 0.9574` | **92.0** (`+7.9`) | **100.0** | **90.5** | **86.5** | **0.12–0.15** | 43–49 | **Sempurna (`92.0 Q, 100 S, 90.5 E`)!** Naik dari `S=77.3 → 100.0` |
| **H-R3** | SYN | 1000 / 5,000 | `3.5K → 5.0K (100%!)` | `59.3–60.9s` | `1.4755 → 1.4745` | **85.0** (`+0.5`) | 100.0 | 83.6 | 75.9 | 0.12–0.15 | 91–94 | 100% FE tuntas 15s lebih cepat dari limit |
| **H-S1** | SDSC | 300 / 6,000 | `5.7K → 6.0K (100%!)` | `19.5–20.0s` | `1.4654 → 1.4704` | 82.1 (`-2.1`) | 100.0 | 80.3 | 78.3 | 0.14–0.16 | 19–20 | Terlalu banyak ronde Tomografi (14×) di instance SDSC yang DI-nya sudah rata |
| **H-S2** | SDSC | 600 / 3,000 | 3,000 (`100%`) | `22.9–23.5s` | `1.5465 → 1.5312` | **89.7** (`+2.4`) | 100.0 | 85.4 | **59.4** | 0.14–0.18 | 48–54 | `Q=89.7` tinggi, tapi `K=59.4` paling rendah (48–54 SLA violation) |
| **H-S3** | SDSC | 1000 / 20,000 | `3.5K → 6.3K (31%)` | `75.5–76.0s` | `1.4365 → 1.4434` | 83.3 (`-2.1`) | 100.0 | 83.4 | 80.5 | 0.11–0.18 | 71–77 | Seed #1 `1.4344` (unggul vs `#61`), tapi #2/#3 terjebak awal dari `xover_p2` stokastik |
| **Rata-rata** | — | **27 run** | — | — | — | **86.1** | **95.2** | **82.9** | **75.7** | — | — | **4 perbaikan presisi di `v05` diproyeksikan tembus `88–90+ (Grade A)`!** |

#### Rencana Portofolio 5-Slot `Compare` (Dokumen Minggu 15 — Lintas 3 Kategori)

| Slot `Compare` | Versi & Berkas | Nama Algoritma (Form) | Kategori | Skor Lokal 18 Run | Peran Ilmiah dalam Laporan |
| :---: | :--- | :--- | :--- | :---: | :--- |
| **#1** | `v04` ([`v04_mhs_portfolio_heur_c6.py`](./submissions/v04_mhs_portfolio_heur_c6.py)) | `MHS-Portfolio-Heur-C6` | `Heuristic` | **`76 (AB)`** (`52 FE`, `S=100.0`) | Baseline heuristik deterministik murni ultra-cepat (bukti batas kualitas tanpa search stokastik) |
| **#2** | `v03` ([`v03_sama_ga_c6.py`](./submissions/v03_sama_ga_c6.py)) | `SAMA-GA-C6` | `Metaheuristic` | **`86 (A)`** (`Q=86.9, S=98.6`) | Metaheuristik evolusioner murni berbasis populasi (`(μ+λ)` Memetic GA + surrogate pre-selection) |
| **#3** | `v01` ([`v01_mhs_cal_hybrid_c6.py`](./submissions/v01_mhs_cal_hybrid_c6.py)) | `MHS-CalHybrid-C6` *(Sub #61)* | `Hybrid` | `86 (A)` · Server: **`83 (AB)`** | Lock-In Hybrid generasi 1 — titik acuan diagnosis 4 bottleneck gVisor & flat minimax ceiling |
| **#4** | `tB-v3` *(Sub #161 — `★` saat ini)* | `MeasuredSA-LS` *(M2 Track B)* | `Hybrid` | `92 (A)` · Server: **`92 (A)`** | Terobosan identifikasi durasi ballast 1-PE + Soft-Makespan SA (`Q=94.2, E=90.6`) |
| **#5** | **`v06`** ([`v06_multitier_id_mhsa_c6.py`](./submissions/v06_multitier_id_mhsa_c6.py)) | **`MultiTierID-MHSA-C6`** *(Fusion M1+M2)* | **`Hybrid`** | **`97 (A)`** (`Q=99.1, S=100.0, E=98.5, K=82.2`) | **Kandidat Champion Final `★` 🏆** — 2-Wave 3-Tier Cascade + Empty-Anchor VM (`min_B≡0`), Two-Phase High-SLA SA → Rubric-Φ Polish, Exact Moore-Hodgson, & hidden-jitter guard (`5/5 PASS, pen=0.0`) |

### B. Template Strategy Card Wajib (Salin Saat Graded Submit)

```markdown
## Strategy Card — [Nama Algoritma] ([Versi])

1. **Ide Utama Algoritma:**
   - [Jelaskan arsitektur konstruksi awal + pencarian global/lokal + mekanisme hybrid]
2. **Strategi Pemakaian Evaluation Budget (FE) & Surrogate:**
   - [Bagaimana warm-start untuk checkpoint 10% FE, mekanisme saringan surrogate, deduplikasi cache, dan adaptasi tier tight vs normal]
3. **Penanganan Deadline (SLA), Cost Cap, & Constraint RAM:**
   - [Penggunaan problem.eligible_vms(i), ordering prio (EDD/slack), dan operator repair cost_max / late tasks]
4. **Deklarasi Penggunaan AI:**
   - [Pilih jujur: Tidak memakai / Konsep / Debug / Menulis sebagian kode — jelaskan bagian mana dan pastikan seluruh anggota memahami]
```

### C. Checklist Kesiapan Ujian Lisan (Wajib 4/4 Anggota Paham)

Sebelum menandai submission `★`, seluruh 4 anggota harus bisa menjawab pertanyaan dosen terkait kode final:
- [ ] **Alur `solve()`:** Bisa menjelaskan fungsi tiap blok dari awal hingga `return assign, prio` serta lokasi pemanggilan `evaluate()`.
- [ ] **Penghematan FE:** Bisa menjelaskan berapa kandidat yang disaring `problem.surrogate()` per 1 FE `evaluate()` dan bagaimana deduplikasi cache bekerja.
- [ ] **Perbedaan Surrogate vs Aktual:** Bisa menjelaskan mengapa hasil surrogate bisa meleset dibanding evaluator (estimasi vs durasi aktual) dan bagaimana algoritma meresponsnya.
- [ ] **Constraint & Fitness:** Bisa menjelaskan rumus `fitness` (`0.35 M + 0.25 C + 0.10 DI + 0.30 SLA + 3.0 penalty`), `eligible_vms(i)`, dan penanganan `cost_max`.
- [ ] **Budget & CPU Guard:** Bisa menjelaskan perbedaan perilaku kode di tier *tight* vs *normal*, serta alasan guard `time.process_time() < 0.80 * problem.cpu_limit_s`.
- [ ] **Analisis Instance Lemah:** Bisa menjelaskan performa per family (`GoCJ`, `Synthetic`, `SDSC`) dan alasan jika ada satu instance yang skornya lebih rendah.
- [ ] **Konsistensi Strategy Card:** Seluruh penjelasan lisan konsisten 100% dengan isi Strategy Card dan deklarasi AI.
