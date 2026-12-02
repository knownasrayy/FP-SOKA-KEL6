# Panduan Handoff Warm-Start & FastSurrogate (Track A → Track B, C, D)

> Disusun oleh **Anggota 1 — Rayhan Agnan Kusuma (`5027241102`)** pada **02 Des 2026** dari [`track_a_v2.py`](./track_a_v2.py) (**Nilai Lokal 86 / Grade A**, `Q=86.6 / S=100.0 / E=84.3 / K=78.7`).

Karena SOKA Judge mewajibkan **1 berkas `.py` mandiri** saat upload, Anggota 2 (Track B), Anggota 3 (Track C), dan Anggota 4 (Track D) cukup menyalin 3 blok fungsi pure-stdlib dari [`track_a_v2.py`](./track_a_v2.py) ke solver masing-masing.

---

## 1. Tiga Komponen Reusable di `track_a_v2.py`

| Komponen | Lokasi di `track_a_v2.py` | Fungsi & Manfaat Utama |
| :--- | :--- | :--- |
| **`FastSurrogate`** | Baris 48–375 | Evaluator surrogate inkremental $O(n/m)$ per `relocate`/`swap` (50× lebih cepat dari `problem.surrogate()`). Dilengkapi `eval_relocate(i, v)`, `eval_swap(i1, i2)`, `eval_relocate_sla(i, v)`, `apply_relocate(i, v)`, dan `late_tasks()`. Membuat 100% budget FE tier *normal* (12k–20k FE) tuntas jauh di bawah `cpu_limit_s`. |
| **`build_moore_hodgson_prio`** | Baris 381–471 | Mengurutkan `prio` per VM memakai teorema **Moore-Hodgson ($1 \mid\mid \sum U_j$)** secara **deadline-anchored**: task on-time memakai `dl[i]` asli, task panjang yang memblokir di-offset ke ekor antrean. Menaikkan `Compliance K` dan `Quality Q` tanpa menambah biaya/makespan di VM 1-PE. |
| **`build_initial_pool` + `build_length_priors` + `calibrate_prior_from_archive`** | Baris 486–764 | Membangkitkan ~32 kandidat konstruktif deterministik (0 FE) dari baseline klasik + *Objective-Aware Composite Greedy* + kurva koreksi overestimasi (`raw`, `mild`, `moderate`, `strong`, `heavy_tail`, `u050`, `u035`), lalu mengkalibrasi prior terbaik secara **0 FE** berdasarkan arsip evaluasi resmi `evaluate()`. |

---

## 2. Contoh Pemakaian Singkat di Track B, C, dan D

```python
# Di dalam solve(problem, evaluate, rng) milik Track B / C / D:
dl = list(problem.deadline) if problem.deadline is not None else [float(i) for i in range(problem.n)]
priors, _ = build_length_priors(problem)

# 1. Warm-start (~30 FE pertama) -> langsung menaikkan Efficiency E @ 10% FE & Consistency S
pool = build_initial_pool(problem, rng)
# Evaluasi seluruh kandidat unik dari `pool` dalam 1 batch `evaluate(...)`
# Simpan (fitness, assign, prio) ke `archive`

# 2. Kalibrasi prior koreksi estimasi secara gratis (0 FE!) dari arsip evaluasi aktual
cal_pk = calibrate_prior_from_archive(problem, priors, archive)
L_cal = priors[cal_pk]

# 3. Gunakan FastSurrogate(problem, L_cal, best_prio, best_assign) untuk screening cepat O(n/m)
```

---

## 3. Empat Aturan Emas dari Temuan Eksperimen `tA-v1` → `tA-v2`

1. **Wajib Reset `prio[i] = dl[i]` Saat Task Pindah VM:**  
   Karena `build_moore_hodgson_prio` menggunakan *deadline-anchored* `prio`, jika sebuah task sebelumnya di-eject ke ekor VM lama lalu dipindah (`relocate`/`swap`) ke VM baru, reset `prio[i] = dl[i]` agar otomatis masuk ke posisi EDD yang benar di VM baru.
2. **Jangan Panggil `FastSurrogate(...)` Penuh di Dalam Loop Ketat:**  
   Pertahankan 1 instance `FastSurrogate` untuk incumbent saat ini, lalu panggil `eval_relocate(i, v)` / `eval_swap(i1, i2)` / `eval_relocate_sla(i, v)` yang hanya menghitung ulang 2 VM terdampak ($O(n/m)$).
3. **Manfaatkan Pembulatan 4 Angka Penting (`SLA Tie-Breaking`):**  
   Evaluator membulatkan fitness ke 4 angka penting (`round_sig`). Bila `res.fitness == best_f`, terima kandidat baru jika `eval_relocate_sla` lebih kecil — ini mendongkrak **Compliance `K`** secara gratis tanpa mengorbankan `Q`.
4. **Saran Integrasi per Track:**
   - **Track B (Local Search / Tabu / VNS / ALNS):** Mulai dari top-3 `build_initial_pool` + `L_cal`, fokuskan operator pada *multi-task chain relocate*, *Tabu tenure* untuk mencegah siklus, dan *cost-cap repair*.
   - **Track C (GA / DE / Memetic):** Inisialisasi populasi awal **bukan dari random**, melainkan langsung dari seluruh 32 kandidat `build_initial_pool` + mutasi ringan agar `E @ 10%` dan `S` tidak jatuh.
   - **Track D (Champion Hybrid):** Gunakan `build_initial_pool` + kalibrasi 0-FE di 0–8% FE, pencarian global Track C + local search Track B di 8–55% FE, dan *Direct-Oracle Tier-Shift + Intra-VM Priority Rescue + Combo Acceptance* di 55–100% FE.
