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
| **Anggota 1** | `[Isi Nama / NRP]` | **Track A:** *Constructive Heuristics & Warm-Start* | **Repo & Benchmark Lead** | Portofolio heuristik 0/low-FE (`Q ≥ 55`, `E @ 10% ≥ 70`, `K ≥ 85`) + skrip benchmark lokal standar (`6×3`). |
| **Anggota 2** | `[Isi Nama / NRP]` | **Track B:** *Surrogate-Assisted Local Search* (ILS / VNS / LNS / Tabu) | **Surrogate & Performance Lead** | Operator neighborhood + repair SLA/cost + kalibrasi estimasi vs aktual + optimasi CPU `< 80% cpu_limit_s`. |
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

Jalankan dari dalam folder `soka-kit/`:

```bash
# Uji cepat 1 instance (contoh P-G-T tight, seed 1)
python judge.py run ../experiments/member1_track_a/solver.py --instance instances/P-G-T.json --seed 1

# Uji dengan output JSON terstruktur (untuk skrip benchmark agregat di tools/)
python judge.py run ../experiments/member1_track_a/solver.py --instance instances/P-G-T.json --seed 1 --json
```

**Standar Benchmark Lokal Wajib Sebelum Klaim Skor:**
Jalankan pada seluruh **6 public instance** (`P-G-N`, `P-G-T`, `P-R-N`, `P-R-T`, `P-S-N`, `P-S-T`) × **3 seed** (`seed 1, 2, 3` = **18 run**), lalu hitung rata-rata `Q`, `S`, `E`, `K`, dan perkiraan `Nilai` dengan `scoring.py`.

> **Catatan Penting (`Public Instance Untuk Latihan/` vs `soka-kit/instances/`):**  
> Berkas di `Public Instance Untuk Latihan/P-*.json` isinya identik dengan `soka-kit/instances/P-*.json` (hanya data publik tanpa `.oracle.json`). Saat menjalankan `judge.py` secara lokal, **selalu arahkan `--instance` ke `soka-kit/instances/P-*.json`** karena `judge.py` membutuhkan berkas pasangan `P-*.oracle.json` di folder yang sama.

---

## 6. Alur Pengerjaan & Timeline (30 Nov – 11 Des 2026)

| Tanggal | Fase | Fokus Utama | PIC | Target Keluaran |
| :--- | :--- | :--- | :--- | :--- |
| **30 Nov** *(Hari 1)* | **Setup & Baseline** | `soka-kit/`, `Public Instance Untuk Latihan/`, dan `datasets/` (`GoCJ` + `SDSC`) **sudah tersedia di repo**. Langkah selanjutnya: buat struktur `experiments/`, `tools/`, `submissions/`; jalankan baseline `edd_mct.py` & `local_search.py` di 6 public instance; isi nama anggota di SSOT. | Semua (Lead: M1) | Struktur kerja siap & baseline skor lokal tercatat di §8. |
| **01–02 Des** *(Hari 2–3)* | **Eksplorasi Parsial** | Masing-masing anggota kembangkan solver parsial di `experiments/memberX/`. Uji `Test run` untuk validasi kompatibilitas server (stdlib/numpy/scipy & CPU limit). | M1, M2, M3, M4 | 4 prototype solver berjalan bersih di local judge & Test run. |
| **03 Des** *(Hari 4)* | **Benchmark & Seleksi Awal** | Jalankan benchmark penuh `6×3` untuk semua track; pilih 1–2 kandidat paling stabil + siap dikirim duluan saat Graded dibuka. | Semua (Lead: M1 & M3) | Kandidat lock-in + draf Strategy Card siap. |
| **04 Des 00:00 WIB** *(Hari 5)* | **Graded Dibuka (Lock-In)** | Kirim graded submission pertama dari kandidat terbaik untuk mengamankan **Aturan Top 10** & mendapatkan baseline skor di hidden instance. | M3 & M4 | Submission Graded #1 tercatat; analisis gap per hidden instance. |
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
| `base-01` | 30 Nov | M1 | `examples/edd_mct.py` | Heuristic | `—` | *N/A (Test only)* | — | Baseline 0 FE |
| `base-02` | 30 Nov | M2 | `examples/local_search.py` | Hybrid | `—` | *N/A (Test only)* | — | Baseline surrogate local search |
| `tA-v1` | — | M1 | `[Track A]` | Heuristic | `—` | `—` | — | — |
| `tB-v1` | — | M2 | `[Track B]` | Hybrid | `—` | `—` | — | — |
| `tC-v1` | — | M3 | `[Track C]` | Metaheuristic | `—` | `—` | — | — |
| `tD-v1` | — | M4 | `[Champion Hybrid]` | Hybrid | `—` | `—` | — | — |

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
