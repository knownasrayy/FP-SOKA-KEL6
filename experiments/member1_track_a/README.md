# Track A — Constructive Heuristics & Warm-Start Portfolio (Anggota 1)

- **PIC:** Rayhan Agnan Kusuma (`5027241102`) — *Track A & Repo/Benchmark Lead*
- **Branch Kerja:** `exp/m1-rayhan`
- **Checklist Pribadi:** [`CHECKLIST.md`](./CHECKLIST.md)
- **Laporan Progres Anggota 1 (Hari 1–4):** [`LAPORAN_ANGGOTA_1.md`](./LAPORAN_ANGGOTA_1.md)
- **Panduan Handoff untuk Track B, C, D:** [`WARM_START_HANDOFF.md`](./WARM_START_HANDOFF.md)
- **Solver Terbaru:** [`track_a_v2.py`](./track_a_v2.py) (**Nilai Lokal 86 / Grade A** · belum upload ke website)
- **Versi Sebelumnya:** [`track_a_v1.py`](./track_a_v1.py) (`Nilai 81 / Grade AB`)

## Ringkasan Progres Track A (`6 Public Instances × 3 Seeds = 18 Run`)

| Versi | Tanggal | `Q` (60%) | `S` (10%) | `E` (15%) | `K` (15%) | **Nilai Akhir** | CPMK (`1 / 2 / 3`) | Peningkatan Kunci |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `base-01` (`edd_mct.py`) | 30 Nov | `45.0` | `100.0` | `45.0` | `82.8` | **56 (C)** | `82.8 / 45.0 / 52.9` | Baseline 0 FE |
| `base-02` (`local_search.py`) | 30 Nov | `61.6` | `90.2` | `59.9` | `71.2` | **66 (B)** | `71.2 / 59.9 / 65.7` | Baseline surrogate local search |
| `tA-v1` ([`track_a_v1.py`](./track_a_v1.py)) | 01 Des | `81.2` | `100.0` | `76.7` | `73.6` | **81 (AB)** | `73.6 / 76.7 / 83.9` | `FastSurrogate` + `build_initial_pool` + combo-batch |
| **`tA-v2` ([`track_a_v2.py`](./track_a_v2.py))** | **02 Des** | **`86.6`** | **`100.0`** | **`84.3`** | **`78.7`** | **86 (Grade A)** | **`78.7 / 84.3 / 88.5`** | **Deadline-anchored Moore-Hodgson + 0-FE calibration + ILS + Direct-Oracle Tier/Priority Rescue** |

## Cara Menjalankan Benchmark Lokal

Dari root repositori:
```bash
python3 tools/benchmark.py experiments/member1_track_a/track_a_v2.py --jobs 4
```

## Rincian Benchmark Lokal `tA-v2` per Instance (`18 Run`)

| Instance | Family | Tier | `N` | `M` | Budget | Median Fitness | `CV%` | `FE Avg` | `Q` | `S` | `E` | `K` | **Total** | Δ vs `tA-v1` |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **P-G-N** | GoCJ | normal | 600 | 40 | 12,000 | `1.1575` | `0.40%` | `12,000` | `82.9` | `100.0` | `80.7` | `76.9` | **83.4** | `+2.9` |
| **P-G-T** | GoCJ | tight | 300 | 20 | 1,500 | `1.1333` | `0.19%` | `1,500` | `85.8` | `100.0` | `80.4` | `79.0` | **85.4** | `+3.3` |
| **P-R-N** | Synthetic | normal | 800 | 52 | 16,000 | `0.9251` | `0.34%` | `15,541` | `89.1` | `100.0` | `87.3` | `88.0` | **89.7** | `+4.9` |
| **P-R-T** | Synthetic | tight | 500 | 32 | 2,500 | `1.4384` | `0.09%` | `2,500` | `82.2` | `100.0` | `81.3` | `71.8` | **82.3** | **`+12.9`** |
| **P-S-N** | SDSC | normal | 600 | 40 | 12,000 | `1.4855` | `0.14%` | `11,836` | `87.7` | `100.0` | `86.8` | `73.6` | **86.7** | `+5.9` |
| **P-S-T** | SDSC | tight | 300 | 20 | 1,500 | `1.4682` | `0.05%` | `1,500` | `91.7` | `100.0` | `89.2` | `83.3` | **90.9** | `+1.1` |
| **Rata-rata** | — | — | — | — | — | — | **`0.20%`** | **`7,480`** | **`86.6`** | **`100.0`** | **`84.3`** | **`78.7`** | **86 (Grade A)** | **`+5`** |
