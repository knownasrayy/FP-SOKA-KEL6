# 05 — Cheat Sheet 1 Halaman: Rumus Resmi, Konstanta `v06`, & Jebakan Lisan

> Buka halaman ini tepat sebelum ujian lisan untuk menyegarkan ingatan semua angka & rumus dalam 2 menit.

---

## 1. Rumus Resmi SOKA Judge (`soka-kit/soka/oracle.py` & `scoring.py`)

### A. Fungsi Objektif (*Fitness* — Makin Kecil Makin Bagus)
$$\text{Fitness} = 0.35\,\frac{M}{M_{\text{norm}}} + 0.25\,\frac{C}{C_{\text{norm}}} + 0.10\,\text{DI} + 0.30\,\text{SLA} + 3.0\,\text{penalty}$$

- **Makespan ($M$):** $\max_i \text{finish}_i$ (waktu selesai task paling akhir).
- **Cost ($C$):** $\sum_i \left(\frac{L_i}{\text{mips}_{a_i}} \cdot \text{rate}_{a_i}\right)$ (tagihan total pemakaian VM).
- **Degree of Imbalance ($\text{DI}$):** $\frac{\max_j B_j - \min_j B_j}{\bar{B}}$, dengan $B_j = \frac{\text{busy}_j}{\text{pes}_j}$ (beban rata-rata per core di VM $j$).
- **SLA:** $\frac{\text{mean}(\max(0, \text{finish}_i - d_i))}{M_{\text{norm}}} + \frac{\#\{i : \text{finish}_i > d_i + 0.05\}}{n}$ (tardiness ternormalisasi + proporsi task terlambat; toleransi `0.05 s`).
- **Penalty ($\lambda = 3.0$):** $\max\!\left(0, \frac{M - D}{D}\right) + \max\!\left(0, \frac{C - C_{\max}}{C_{\max}}\right)$ (bila ada constraint `deadline_s` atau `cost_max`).
- **Pembulatan Evaluator:** Fitness yang dikembalikan `evaluate()` dibulatkan ke **4 angka penting** (`round_sig(F, 4)`), dan hasil Graded diverifikasi ulang di **CloudSim Plus**.

### B. Rumus Nilai Akhir & Pemetaan CPMK
$$\text{Nilai} = \text{clamp}\bigl(\text{round}(0.60\,Q + 0.10\,S + 0.15\,E + 0.15\,K),\ 1,\ 100\bigr)$$

| Komponen | Bobot | CPMK | Cara Hitung | Skor `#203` (Server) |
| :--- | :---: | :---: | :--- | :---: |
| **Quality (`Q`)** | **60%** | CPMK-3 | Median fitness 3 seed, interpolasi linear antar-jangkar (`BKS/A3=100`, `GA/A2=80`, `Heur/A1=50`, `Rand/A0=10`, `2·A0=0`) | **`98.13`** |
| **Consistency (`S`)** | **10%** | CPMK-3 | Dari Koefisien Variasi $\text{CV} = 100\cdot\sigma/\mu$: $\text{CV} \le 0.5\% \to 100$, $\text{CV} \ge 5\% \to 0$ | **`100.00`** |
| **Efficiency (`E`)** | **15%** | CPMK-2 | Rata-rata `quality(best_so_far)` pada checkpoint **10%, 25%, dan 50% budget FE** | **`97.63`** |
| **Compliance (`K`)** | **15%** | CPMK-1 | $\text{violation} = \text{SLA} + 3.0\cdot\text{penalty}$ (`Rbest→100`, `R1→50`, `R0→0`; infeasible `→ 0`) | **`82.60`** |
| **Nilai Akhir** | **100%** | — | Huruf mutu: **`A ≥ 86`** · `AB ≥ 76` · `B ≥ 66` · `BC ≥ 61` · `C ≥ 56` | **`96 (Grade A)`** |

---

## 2. Tabel Konstanta Kunci di `v06_multitier_id_mhsa_c6.py` + Alasan Ilmiah

| Konstanta / Variabel | Baris | Nilai | Alasan Ilmiah Singkat (Siap Ucap) |
| :--- | :---: | :---: | :--- |
| `CPU_STOP` / `WALL_STOP` | `L57–L58` | `0.80` / `0.90` | Berhenti aman sebelum `SIGXCPU` atau wall-time timeout gVisor agar `final` terkirim |
| `LATE_TOL` | `L54` | `0.05` | Mengikuti toleransi keterlambatan resmi `0.05 s` di `oracle.py` |
| `RATIO_TABLE` | `L61–L82` | `20 × 51` | Tabel kuantil publik resmi `soka-kit/calibration.json` untuk prior Empirical-Bayes 0-FE |
| `c_eff` | `L340` | `0.997 * Cmax` | Cushion `0,3%` di bawah `cost_max` agar error ukur kecil tidak pernah memicu penalti biaya |
| `sig_est` filter | `L864` | `< 0.0018` | Pra-filter 0-FE untuk melewatkan task mini yang sinyalnya tenggelam di pembulatan 4 angka penting |
| `z_empty` | `L889` | `queues=[]` | **Empty-Anchor VM**: mematok `min_B ≡ 0.0` mutlak agar bias `DI` (`-17%/+24%`) hilang total |
| Ballast threshold | `L925` | `1.85 * max_other` | Menjamin VM probe `z` menjadi penentu tunggal `makespan` & `max_B` |
| Newton acceptance | `L805` | `>= 3.5 * quantum` | Hanya terima hasil inversi yang rasio sinyal-terhadap-kuantum pembulatannya `>= 3.5×` |
| `tight` detector | `L1287` | `budget/n <= 8.0` | Deteksi tier *tight* (`1.5K–5K FE`) vs *normal* (`6K–20K FE`) tanpa hardcode `problem.id` |
| `fe_10_cap` | `L1349` | `0.094 * budget` | Menjamin Wave 1 + evaluasi SA selesai **sebelum** checkpoint `10% FE` |
| `sla_mult` Two-Phase | `L1403–L1405` | `2.8 / 4.5 → 1.75` | Fase SA lewati barier diskrit deadline, fase Polish rapikan *makespan* & `DI` di bobot rubrik |
| `model_gap` guard | `L1483–L1484` | `> 0.025` (`2.5%`) | Deteksi otomatis *hidden VM MIPS jitter* → eksplorasi acak `22% → 45%` & matikan Pareto override |
| `beta_k` & `max_trade` | `L1640–L1641` | `0.26` & `1.05% F*` | Optimasi langsung `0.60·Q + 0.15·K` di akhir dengan pagar risiko maksimal `1,05%` fitness |

---

## 3. Enam Jebakan Ujian Lisan yang HARUS Dihindari

1. ❌ **Salah:** *"Kami pakai `problem.surrogate()` di semua loop."*  
   ✅ **Benar:** Kami membangun **`DigitalTwin` + `FastSchedule` inkremental $O(n/m)$ sendiri** (`L171–L534`) memakai durasi terkalibrasi & terukur (bukan `problem.surrogate()` yang $O(n \log n)$ dan memakai `est_length` mentah).
2. ❌ **Salah:** *"Evaluasi dipanggil di banyak tempat secara bebas."*  
   ✅ **Benar:** Panggilan `evaluate()` ke SDK **hanya satu titik (`L1318`)** di dalam `evaluate_batch()`, dengan cache deduplikasi `seen` (`L1295`) sehingga 0 FE terbuang untuk duplikat.
3. ❌ **Salah:** *"Kami memakai `numpy` untuk mempercepat perhitungan."*  
   ✅ **Benar:** `v06` **100% pure Python stdlib** (tanpa `numpy`), karena antrean per VM kecil (~15 task) sehingga loop skalar Python justru lebih cepat dan bebas masalah dependensi.
4. ❌ **Salah:** *"Seleksi akhir Pareto memakai `beta_k` yang mengorbankan `E`."*  
   ✅ **Benar:** Checkpoint `E` (`10%, 25%, 50%`) sudah terkunci dari `best_so_far` pure-`F` jauh sebelum seleksi akhir di `L1630`, sehingga seleksi Pareto akhir **sama sekali tidak menurunkan `E`**.
5. ❌ **Salah:** *"Kami menyetel parameter khusus untuk `P-G-N` atau `H-S2`."*  
   ✅ **Benar:** Tidak ada satu pun referensi `problem.id` di kode — seluruh adaptasi (`tight`, `need_wave2`, `base_k`, `probe_vms`, `model_gap`, `c_eff`) murni membaca properti umum `problem`.
6. ❌ **Salah:** *"Semua kodenya 100% diketik manual tanpa AI."*  
   ✅ **Benar:** Tetap **100% konsisten dengan Deklarasi AI di Strategy Card** (`Memakai AI untuk menghasilkan sebagian kode` — sebagai partner analisis/implementasi, sementara eksperimen, verifikasi, dan pemahaman penuh dikuasai tim).
