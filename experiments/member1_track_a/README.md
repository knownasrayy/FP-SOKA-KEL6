# Track A — Constructive Heuristics & Warm-Start Portfolio (Anggota 1)

- **PIC:** Rayhan Agnan Kusuma (`5027241102`) — *Track A & Repo/Benchmark Lead*
- **Branch Kerja:** `exp/m1-rayhan`
- **Checklist Pribadi:** [`CHECKLIST.md`](./CHECKLIST.md)
- **Solver Saat Ini:** [`track_a_v1.py`](./track_a_v1.py) *(belum di-upload ke website; benchmark lokal 18 run)*

## Komponen Reusable untuk Track B, C, dan D

[`track_a_v1.py`](./track_a_v1.py) menyediakan dua modul pure-stdlib yang bisa langsung disalin ke solver Track B, C, dan D:
1. **`FastSurrogate(problem, eff_length, prio, assign, sla_mult=1.0)`** — evaluator surrogate inkremental $O(n/m)$ per `relocate`/`swap` yang jauh lebih cepat dari `problem.surrogate()` penuh $O(n \log n)$ sehingga 100% FE tier *normal* dapat dimanfaatkan tanpa terkena CPU limit.
2. **`build_initial_pool(problem, rng)`** — portofolio konstruktif deterministik (0 FE saat dibangun) yang menggabungkan baseline klasik (`EDD-MCT`, `Max-Min+EDD`, `Min-Min+EDD`, `LST-MCT`, `RAM-First`), *Objective-Aware Composite Greedy*, serta 4 prior koreksi estimasi durasi (`raw`, `mild_shrink`, `strong_shrink`, `u07`).

## Cara Menjalankan Benchmark Lokal

Dari root repositori:
```bash
python3 tools/benchmark.py experiments/member1_track_a/track_a_v1.py --jobs 4
```

## Hasil Benchmark Lokal `tA-v1` (`6 Public Instances × 3 Seeds = 18 Run`)

| Instance | Family | Tier | `N` | `M` | Budget | Median Fitness | `CV%` | `FE Avg` | `Q` | `S` | `E` | `K` | Total |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | GoCJ | normal | 600 | 40 | 12,000 | `1.1714` | `0.32%` | `12,000` | `79.2` | `100.0` | `76.7` | `76.4` | `80.5` |
| **P-G-T** | GoCJ | tight | 300 | 20 | 1,500 | `1.1479` | `0.40%` | `1,500` | `82.5` | `100.0` | `78.8` | `71.9` | `82.1` |
| **P-R-N** | Synthetic | normal | 800 | 52 | 16,000 | `0.9482` | `0.36%` | `15,877` | `83.3` | `100.0` | `77.4` | `87.9` | `84.8` |
| **P-R-T** | Synthetic | tight | 500 | 32 | 2,500 | `1.4534` | `0.18%` | `2,500` | `68.5` | `100.0` | `62.4` | `59.5` | `69.4` |
| **P-S-N** | SDSC | normal | 600 | 40 | 12,000 | `1.5125` | `0.34%` | `12,000` | `81.6` | `100.0` | `77.0` | `68.4` | `80.8` |
| **P-S-T** | SDSC | tight | 300 | 20 | 1,500 | `1.4683` | `0.23%` | `1,500` | `91.7` | `100.0` | `87.8` | `77.6` | `89.8` |
| **Rata-rata** | — | — | — | — | — | — | **`0.31%`** | **`7,563`** | **`81.2`** | **`100.0`** | **`76.7`** | **`73.6`** | **`81 (Grade AB)`** |

- **CPMK:** `CPMK-1 = 73.6` · `CPMK-2 = 76.7` · `CPMK-3 = 83.9`
- **Peningkatan terhadap baseline:** `+25` poin vs `edd_mct.py` (`56 / C`), `+15` poin vs `local_search.py` (`66 / B`), dengan **Consistency `S = 100.0`** di semua 6 instance.
- **Catatan Iterasi Berikutnya (`tA-v2`):** Perbaiki skor `P-R-T` (*heavy-tail tight*: `Q=68.5, K=59.5`) dan naikkan `K` rata-rata dari `73.6` → `≥ 85` agar tembus **Grade A (≥ 86)**.
