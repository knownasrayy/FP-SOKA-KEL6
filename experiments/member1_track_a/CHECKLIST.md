# Checklist Pribadi Anggota 1 — Rayhan Agnan Kusuma (`5027241102`)

- **Kelompok:** `C-6`
- **Track Parsial:** **Track A — *Constructive Heuristics & Warm-Start***
- **Peran Koordinasi Tim:** **Repo & Benchmark Lead**
- **Branch Kerja:** `exp/m1-rayhan`
- **Acuan Utama:** [`SSOT.md`](../../SSOT.md) · [`soal/README.md`](../../soal/README.md) · [`panduan/README.md`](../../panduan/README.md)

---

## Hari 1 — 30 Nov 2026 (Setup & Baseline) ✅

- [x] Ekstrak seluruh dokumentasi Soal & Panduan dari SOKA Judge ke `soal/README.md` dan `panduan/README.md`
- [x] Unduh `soka-kit/` dan salinan `Public Instance Untuk Latihan/`
- [x] Unduh & verifikasi SHA-256 dataset mentah resmi (`datasets/GoCJ_Dataset_1000.txt` & `datasets/SDSC-SP2-1998-4.2-cln.swf.gz`)
- [x] Susun dokumen koordinasi 4 anggota [`SSOT.md`](../../SSOT.md) dan `.gitignore`
- [x] Buat struktur kerja parsial (`experiments/member1..4/`, `tools/`, `submissions/`)
- [x] Bangun skrip benchmark paralel 18 run (`tools/benchmark.py`: 6 public instance × 3 seed)
- [x] Jalankan & catat baseline `base-01` (`edd_mct.py` → **Nilai 56 / Grade C**) dan `base-02` (`local_search.py` → **Nilai 66 / Grade B**) di `SSOT.md` §8
- [x] Push seluruh hasil Hari 1 ke branch `main` (`c4303f5`)

---

## Hari 2 — 01 Des 2026 (Eksplorasi Parsial Track A `tA-v1` — Lokal) ✅

- [x] Buat branch khusus Anggota 1: `exp/m1-rayhan`
- [x] Implementasikan [`track_a_v1.py`](./track_a_v1.py) (1 berkas `.py` mandiri, pure stdlib, tanpa ketergantungan eksternal):
  - [x] `FastSurrogate`: evaluator inkremental $O(n/m)$ (mengatasi bottleneck CPU `problem.surrogate()`)
  - [x] `build_initial_pool(problem, rng)`: portofolio multi-heuristik konstruktif (Max-Min + EDD, Min-Min + EDD, EDD-MCT, LST-MCT, RAM-First, Objective-Aware Composite Greedy + profil koreksi estimasi durasi) siap dipakai ulang Track B, C, D
  - [x] FE Deduplication Cache (`seen`) agar 0 FE terbuang ke duplikat
  - [x] Guard CPU (`time.process_time() < 0.78 * problem.cpu_limit_s`) & wall-time (`0.93 * time_limit_s`), handling `BudgetExhausted`, log hanya ke `sys.stderr`
  - [x] Pertahankan urutan `prio` berbasis **EDD** + *SLA tie-breaking* pada pembulatan 4 angka penting
- [x] Jalankan benchmark lokal penuh 18 run (`6 public instance × 3 seed`) via `tools/benchmark.py`
  - **Hasil `tA-v1`:** `Q=81.2 / S=100.0 / E=76.7 / K=73.6 → Nilai 81 (Grade AB)` (`CPMK-1=73.6, CPMK-2=76.7, CPMK-3=83.9`) — mengalahkan `base-01` (56 / C) dan `base-02` (66 / B) serta melampaui anchor GA (`Q=80.0`) dengan konsistensi sempurna (`S=100.0`) di seluruh 6 instance!
- [x] Catat hasil `tA-v1` ke `SSOT.md` §8 dan `experiments/member1_track_a/README.md`
- [x] Push seluruh progress Hari 2 ke branch `exp/m1-rayhan`
- [ ] *(Ditunda sesuai rencana — belum upload ke website)* Uji 1× **Test run** di SOKA Judge setelah siap upload

---

## Hari 3 — 02 Des 2026 (Iterasi `tA-v2` Grade A & Handoff Warm-Start) ✅ *(Lokal Selesai)*

- [x] Analisis & perbaiki titik lemah `tA-v1` pada [`track_a_v2.py`](./track_a_v2.py) hingga menembus **Grade A (≥ 86)**:
  - [x] Implementasi **Deadline-Anchored Moore-Hodgson SLA Ordering** (`build_moore_hodgson_prio`) + reset `prio[i] = dl[i]` saat pindah VM
  - [x] Implementasi **Online 4-Bin Surrogate Calibration (0 FE)** (`calibrate_prior_from_archive`) + prior koreksi lebih dalam (`u050`, `u035`, `sharp_short`)
  - [x] Implementasi **Calibrated Ruin-and-Recreate ILS Bursts** + **Direct-Oracle Tier-Shift & Intra-VM Priority Rescue** + fast $O(n/m)$ SLA tie-breaking
  - [x] Perbaiki `P-R-T` (*Synthetic heavy-tail tight*): melonjak **+12.9 poin** (`69.4 → 82.3`, `Q: 68.5 → 82.2`, `E: 62.4 → 81.3`, `K: 59.5 → 71.8`)
  - [x] Benchmark lokal 18 run (`6 public × 3 seed`): **`Q=86.6 / S=100.0 / E=84.3 / K=78.7 → Nilai 86 (Grade A)`** (`CPMK-1=78.7, CPMK-2=84.3, CPMK-3=88.5`, `S=100.0` di semua 6 instance!)
- [x] Siapkan panduan handoff modul warm-start & `FastSurrogate` untuk Anggota 2, 3, dan 4 di [`WARM_START_HANDOFF.md`](./WARM_START_HANDOFF.md)
- [x] Catat hasil `tA-v2` ke `SSOT.md` §8 dan `experiments/member1_track_a/README.md`, lalu push ke branch `exp/m1-rayhan`
- [ ] *(Koordinasi tim)* Lengkapi nama & NRP Anggota 2, 3, dan 4 di `SSOT.md` §3 dan bagikan tautan [`WARM_START_HANDOFF.md`](./WARM_START_HANDOFF.md) ke grup
- [ ] *(Ditunda sampai siap upload)* Jalankan 1× **Test run** di SOKA Judge untuk memastikan nol error di lingkungan server

---

## Hari 4 — 03 Des 2026 (Benchmark 4 Track & Seleksi Lock-In)

- [ ] Review Pull Request dari branch Anggota 2, 3, dan 4 ke `main` (termasuk merge `exp/m1-rayhan`)
- [ ] Jalankan benchmark standar `tools/benchmark.py` (`6×3`) pada seluruh kandidat dari 4 track secara *apple-to-apple*
- [ ] Bersama Anggota 3 & 4, pilih 1–2 kandidat terkuat untuk **Early Graded Lock-In** saat Graded dibuka (`04 Des 00:00 WIB`)

---

## Hari 5–12 — 04–11 Des 2026 (Graded, Hybridisasi, Compare & Ujian Lisan)

- [ ] Pantau kebersihan branch `main` dan arsip `submissions/vXX_*.py` + `*_strategy.md`
- [ ] Bantu integrasi modul warm-start Track A ke dalam **Champion Hybrid** (Track D)
- [ ] Validasi ulang benchmark lokal setiap iterasi Champion Hybrid sebelum upload Graded
- [ ] Pastikan seluruh 7 poin **Checklist Kesiapan Ujian Lisan** di `SSOT.md` §8 dikuasai penuh oleh Anggota 1 (alur `solve()`, penghematan FE, estimasi vs aktual, rumus fitness & constraint, guard CPU/budget, analisis instance lemah, konsistensi Strategy Card)
