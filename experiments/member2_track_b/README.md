# Track B — Surrogate-Assisted Local Search (Anggota 2)

- **Fokus:** Pencarian lokal terarah (VNS / ILS / LNS / Tabu), operator `relocate` & `swap`, repair pelanggaran `cost_max` & deadline (`SLA`), **FE deduplication cache**, dan kalibrasi bias `surrogate` vs `oracle`.
- **Branch kerja:** `exp/m2-local-search`
- **Solver terbaru (Graded):** [`track_b_v2.py`](./track_b_v2.py) — `CalSA-LS-C6` (*Surrogate-Assisted Simulated Annealing + Local Search*), mengikuti [`strategy_card_baru.md`](./strategy_card_baru.md). Raw: [`benchmark_track_b_v2.json`](./benchmark_track_b_v2.json).
- **Solver sebelumnya:** [`track_b_v1.py`](./track_b_v1.py) — `MomentLS-C6`, satu berkas, stdlib + numpy, ±37 KB.
- **Analisis surrogate vs aktual:** [`analysis_surrogate_vs_actual.py`](./analysis_surrogate_vs_actual.py)
- **Hasil benchmark mentah:** [`benchmark_track_b_v1.json`](./benchmark_track_b_v1.json)
- **Cara uji:** `python3 tools/benchmark.py experiments/member2_track_b/track_b_v1.py --jobs 2`

## Ringkasan Hasil (`6 public × 3 seed = 18 run`, `--jobs 2`, mesin yang sama)

| Versi | `Q` (60%) | `S` (10%) | `E` (15%) | `K` (15%) | **Nilai** | CPMK (`1 / 2 / 3`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`tB-v3`** ([`track_b_v3.py`](./track_b_v3.py), + ukur durasi) | **`94.3`** | `99.5` | **`89.2`** | `78.2` | **92 (A)** | `78.2 / 89.2 / 95.1` |
| **`tB-v2`** ([`track_b_v2.py`](./track_b_v2.py)) | `88.1` | `95.7` | `85.2` | **`80.4`** | **87 (A)** | `80.4 / 85.2 / 89.2` |
| `tB-v1` ([`track_b_v1.py`](./track_b_v1.py)) | `83.9` | `99.4` | `80.1` | **`80.0`** | **84 (AB)** | `80.0 / 80.1 / 86.1` |
| `v01` Lock-In (Track A, diukur ulang di mesin ini) | `86.3` | `100.0` | `84.3` | `78.3` | 86 (A) | `78.3 / 84.3 / 88.3` |

| Instance | Family | Tier | Median Fitness | `CV%` | `FE Avg` | `Q` | `S` | `E` | `K` | **Total** | `v01` Total |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | GoCJ | normal | `1.1350` | `0.60` | `6,812` | `89.1` | `97.9` | `85.8` | `80.2` | **88.1** | `82.6` |
| **P-G-T** | GoCJ | tight | `1.1117` | `0.53` | `1,500` | `90.6` | `99.4` | `87.8` | `80.7` | **89.6** | `85.4` |
| **P-R-N** | Synthetic | normal | `0.9236` | `0.23` | `8,276` | `89.4` | `100.0` | `85.9` | `88.8` | **89.9** | `89.5` |
| **P-R-T** | Synthetic | tight | `1.4535` | `0.53` | `2,500` | `68.5` | `99.3` | `58.1` | `73.5` | **70.8** | `82.3` |
| **P-S-N** | SDSC | normal | `1.5311` | `0.28` | `7,242` | `76.7` | `100.0` | `75.9` | `73.9` | **78.5** | `86.3` |
| **P-S-T** | SDSC | tight | `1.4804` | `0.28` | `1,500` | `89.1` | `100.0` | `87.4` | `83.0` | **89.0** | `90.9` |

**Catatan:**
- Track B **unggul di GoCJ** (`P-G-N` +5.5, `P-G-T` +4.2) dan memiliki **Compliance `K` tertinggi** di tim (`80.0`). Titik lemah: instance *heavy-tail* `P-R-T` dan `P-S-N`; target `tB-v2`.
- Di mesin ini (4 core, WSL), tier *normal* hanya sempat memakai ±55–60% FE karena **batas wall-clock** (`time_limit_s = 2 × cpu_limit_s`), dan ini juga berlaku untuk solver Track A. Penyebabnya: harness membaca pipe stdout solver tanpa buffer (`bufsize=0` di `soka/harness.py`), sehingga biaya tiap FE sebanding dengan ukuran JSON jadwal. Di server (gVisor) kemungkinan sama atau lebih lambat, jadi **guard wall-clock wajib** dan kualitas tahap 0-FE sangat menentukan.

## `tB-v3` (`MeasuredSA-LS-C6`): SA sederhana + tahap ukur durasi

- Kode ditulis ulang agar mudah dibaca; komentar `[SC-1]`/`[SC-2]`/`[SC-3]` menunjuk ke pertanyaan Strategy Card.
- **Tahap ukur durasi (baru):** satu VM 1-PE dijadikan "VM pengukur" yang pasti selesai paling akhir (diberi beban tambahan). Task besar ditaruh di ujung antreannya (atau dikeluarkan bila sudah di sana) → selisih fitness ≈ durasi/MIPS; dibalik menjadi durasi dengan surrogate (Newton, 4 iterasi). Dipakai hanya bila sinyal ≥ 5 langkah pembulatan. 1 FE per task, maksimal 20% budget (tight) / 10% (normal). Galat durasi 1/3 task terbesar turun dari 0.08–0.37 menjadi 0.01–0.06 (|log|).
- Lalu 4 run SA pada durasi hasil ukur → 4 FE warm start → local search (6/12 FE per iterasi).
- Per instance: P-G-N 93.0 · P-G-T 91.6 · P-R-N 91.3 · P-R-T 89.2 · P-S-N 91.7 · P-S-T 93.1. Raw: [`benchmark_track_b_v3.json`](./benchmark_track_b_v3.json).
- Uji yang tidak dipakai (oracle lokal): belajar durasi dari residual local search (galat tidak turun), SA multi-skenario (−1–6% di tahap 0-FE), Tabu Search (±0.5% di bawah SA), SA + Tabu (87), v3 tanpa ukur (87), ukur dengan selisih biaya (sinyal ≈ 1 langkah pembulatan, terlalu kecil).

## Perubahan `tB-v2` (`CalSA-LS-C6`) dari `tB-v1`

- **Heuristik awal ganda:** EDD+MCT, SPT+MCT (gaya Min-Min), LPT+MCT (gaya Max-Min), dipilih dengan surrogate. Dua run SA mulai dari heuristik terbaik (hampir selalu LPT+MCT), dua run dari EDD+MCT → kandidat beragam, evaluator memilih. Efek terbesar: `P-R-T` 70.8 → 80–84, `P-S-N` 78.5 → 88–89.
- **Operator SLA:** task yang diperkirakan terlambat kini bisa **didahulukan** di antreannya sendiri, selain dipindah ke VM lain.
- **Dibuang** (tidak berkontribusi): Thompson kick (0/5 berhasil di semua run), kode Ruin & Recreate.
- Per instance (`tB-v2`): P-G-N 89.4 · P-G-T 86.6 · P-R-N 86.8 · P-R-T 80.2 · P-S-N 89.4 · P-S-T 91.3. Variasi antar-benchmark ±3 per instance (wall-clock).

## Desain `MomentLS-C6`

1. **Kalibrasi surrogate 0 FE (model galat resmi).**
   `soka-kit/calibration.json → estimate_error.conditional_table` memuat kuantil rasio `r = est/length` per 20 bin. Hasil analisis: bin ditentukan oleh **peringkat panjang aktual di dalam instance**, bukan nilai absolut. Generator itu disimulasikan pada `est_length` instance sendiri, lalu regresi non-parametrik `log(length/est)` terhadap `log(est)` menghasilkan **posterior mean & variance per task**. Model hanya memakai `est_length` + tabel publik kit, sehingga tidak overfit ke public instance dan berlaku di hidden instance.
2. **Moment surrogate.** Tiap task = `(mean, variance)`. Variance dipropagasikan sepanjang antrean VM (1-PE & 2-PE), sehingga SLA dihitung sebagai **P[terlambat]** dan **E[tardiness]** (bukan 0/1 kaku). Completion VM = `mean + κ·sd` untuk makespan robust (`E[max] > max E`). Evaluasi delta **O(n/m)**: hanya VM yang berubah dihitung ulang.
3. **Adaptive Simulated Annealing (0 FE).** Suhu disetel otomatis mengejar target rasio penerimaan (`0.3 → 0.002`), bebas skala fitness. Task besar lebih sering dipilih (sampling ∝ panjang). Ditambah **continuation "makespan halus"**: di awal ada penalti untuk VM yang mendekati maksimum, lalu bobotnya diturunkan ke 0. Ini mengatasi *plateau max*: pada instance heavy-tail, puluhan VM bisa berimpit tepat di makespan sehingga single move tidak pernah menurunkannya. Dengan panjang aktual, optimizer ini mencapai `Q 96–99` di semua 6 instance, jadi sisa gap sepenuhnya berasal dari ketidakpastian estimasi.
4. **Local search pada evaluator (pemakai FE).**
   - Warm start: 4 run SA (varian model `sd/κ/smoothing`) + EDD-MCT dievaluasi resmi (5 FE) → checkpoint 10% FE langsung kuat.
   - Tiap batch: bangkitkan `10·k` tetangga (relocate, swap antar VM, geser urutan dalam VM, ditambah operator terarah: **task kritis** di VM makespan, **rescue task terlambat**, **repair `cost_max`**), saring dengan moment surrogate, lalu kirim top-k + ±30% kandidat acak (menembus titik buta model) ke `evaluate()`. `k = 6` (tight) / `12` (normal).
   - **FE dedup cache** (`hash(assign, prio)`): 0 FE terbuang untuk duplikat.
   - **Tie-break pembulatan 4 angka penting:** bila fitness resmi sama, pilih yang lebih baik menurut surrogate.
   - **Combo:** move membaik yang menyentuh VM berbeda digabung (1 FE).
   - **Thompson kick** saat macet: sampel panjang dari posterior → optimasi ulang singkat dari incumbent → 1 FE (otomatis dimatikan setelah 5 kali gagal berturut-turut).
5. **Guard:** CPU `0.75·cpu_limit_s`, wall-clock `0.80·time_limit_s`, `BudgetExhausted`, log hanya ke `stderr`, `rng` dari judge.

## Analisis Surrogate vs Aktual (`analysis_surrogate_vs_actual.py`)

| Instance | Family | `\|log err\|` est | `\|log err\|` posterior | `ΣL / Σest` aktual | model | Galat fitness `surrogate(est)` | Galat fitness `surrogate(posterior)` |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| P-G-N | GoCJ | `0.310` | `0.245` | `1.095` | `1.102` | `−16.2%` | `+0.4%` |
| P-G-T | GoCJ | `0.331` | `0.264` | `1.073` | `1.109` | `−12.9%` | `+0.2%` |
| P-R-N | Synthetic | `0.302` | `0.241` | `1.113` | `1.158` | `−24.6%` | `+0.6%` |
| P-R-T | Synthetic | `0.309` | `0.223` | `1.421` | `1.437` | `−31.0%` | `+0.4%` |
| P-S-N | SDSC | `0.284` | `0.200` | `1.435` | `1.468` | `−28.4%` | `+2.7%` |
| P-S-T | SDSC | `0.298` | `0.188` | `1.428` | `1.431` | `−31.5%` | `+0.4%` |

- `problem.surrogate()` bawaan **meremehkan fitness 13–31%**: estimasi rata-rata terlalu pendek, terutama task panjang di SDSC/Synthetic (aktual ±1.4× estimasi pada kuartil atas).
- Surrogate terkalibrasi meleset hanya **0.2–2.7%** pada jadwal yang sama, tanpa memakai FE maupun data aktual.
- Data aktual (`.oracle.json`) hanya dipakai skrip analisis untuk **mengukur**, tidak pernah oleh solver.

## Rencana `tB-v2`

- **Heavy-tail (`P-R-T`, `P-S-N`):** makespan model-optimum meleset +5–9% di evaluator (efek `E[max]`). Kandidat perbaikan: operator *tier-shift* langsung di evaluator untuk task raksasa, dan koreksi beban per VM dari umpan balik `evaluate()`.
- **Efisiensi FE tier normal:** perkecil biaya per FE (lebih sedikit kandidat per batch yang dibangun ulang) agar lebih banyak FE terpakai sebelum batas wall-clock.

## Panduan Test Run (SOKA Judge)

- **File:** `track_b_v1.py` (satu berkas, cukup `soka_sdk` + numpy).
- **Nama algoritma:** `MomentLS-C6`
- **Kategori:** `Hybrid` (surrogate terkalibrasi + SA + local search pada evaluator).
- Log `stderr` yang diharapkan: `[MomentLS-C6] warm=(5, …) final=(…/… FE, best=…, …)`.
