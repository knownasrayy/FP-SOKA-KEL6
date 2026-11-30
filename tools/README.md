# Tools — Skrip Benchmark Lokal Kelompok C-6

Folder ini berisi perkakas standar tim untuk menguji dan membandingkan algoritma secara konsisten sebelum di-upload ke SOKA Judge.

## `benchmark.py`

Menjalankan solver pada **6 public instance** (`P-G-N`, `P-G-T`, `P-R-N`, `P-R-T`, `P-S-N`, `P-S-T`) × **3 random seed** (`1, 2, 3` = 18 run) dan menghitung skor resmi memakai [`soka-kit/soka/scoring.py`](../soka-kit/soka/scoring.py):
- **Quality (`Q` — 60%)**
- **Consistency (`S` — 10%)**
- **Efficiency (`E` — 15% @ checkpoint 10%, 25%, 50% FE)**
- **Compliance (`K` — 15%)**
- **Nilai Akhir (`1–100`), Huruf Mutu (`A` s.d. `E`), dan Skor CPMK (`CPMK-1`, `CPMK-2`, `CPMK-3`)**

### Cara Menjalankan (dari root repositori)

```bash
# Menjalankan 1 solver pada semua 6 public instance x 3 seed
python3 tools/benchmark.py soka-kit/examples/edd_mct.py

# Membandingkan beberapa solver sekaligus dan menyimpan hasil ke JSON
python3 tools/benchmark.py soka-kit/examples/edd_mct.py soka-kit/examples/local_search.py --json tools/baseline_results.json

# Uji cepat pada instance atau seed tertentu
python3 tools/benchmark.py experiments/member1_track_a/solver.py --instances P-G-T P-S-T --seeds 1
```
