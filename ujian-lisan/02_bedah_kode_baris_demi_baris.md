# 02 — Bedah Kode Baris demi Baris (`v06_multitier_id_mhsa_c6.py`)

> **Total ukuran:** `1.658` baris (`75,6 KB`), 100% pure Python stdlib (`bisect`, `math`, `random`, `sys`, `time`, `typing`) + `soka_sdk`.  
> **Fokus Dokumen Ini:** Membantu seluruh anggota menjawab pertanyaan langsung berbasis nomor baris kode dari dosen (*"Fungsi ini ngapain?"*, *"Baris 955 pakai berapa FE?"*, *"Kenapa ada `z_empty` di baris 889?"*).

---

## 1. Diagram Alur Eksekusi `solve(problem, evaluate, rng)`

```mermaid
flowchart TD
    A["Mulai: solve() L1279<br/>Hitung allowed = eligible_vms(i) L1292"] --> B["TAHAP 1 (0 -> 1 FE) L1328<br/>calibrate_prior (20x51 RATIO_TABLE)<br/>Warm-Start SA singkat + 1 FE eval (L1343)"]
    B --> C["TAHAP 2A: Wave 1 (<= 9.4% FE) L1346<br/>measure_tier_batch (3-Tier + Empty-Anchor VM)<br/>Inversi Newton + 2x Reinversi 0-FE (L955)"]
    C --> D{"need_wave2? (L1361)<br/>tight & sisa task sig >= 12"}
    D -- "Ya (Tier Tight: 1.5K-5K FE)" --> E["Wave 1 SA (s1a, s1b) + 2 FE eval (L1375)<br/>SEBELUM Checkpoint 10% FE!"]
    E --> F["TAHAP 2B: Wave 2 (10%..24% FE) L1385<br/>Ukur sisa task + Cross-Wave Reinversi 0-FE"]
    D -- "Tidak (Tier Normal: 6K-20K FE)" --> G["TAHAP 3 (0 FE search -> 5 FE eval) L1396<br/>5 Run Full DigitalTwin Portfolio:<br/>sa_exact, sa_det, 2ph_2.8, 2ph_4.5, sa_rob1"]
    F --> G
    G --> H["Evaluasi 5 kandidat dlm 1 batch (L1437)<br/>SEBELUM 10% (normal) / 25% (tight)!"]
    H --> I["Cek model_gap L1483<br/>gap > 2.5% -> n_rand=45%, matikan Pareto"]
    I --> J["TAHAP 4: Oracle Local Search (Sisa FE) L1487<br/>Screen DigitalTwin -> Eval batch (L1576)<br/>+ Combo Acceptance (L1601) + Plateau Walk"]
    J --> K["Final Pareto + Moore-Hodgson Sweep L1516<br/>@ eff_prog >= 0.86 & fe >= 51% (7 FE, L1548)"]
    K --> L["Seleksi Akhir Sadar-Rubrik L1630<br/>min(F + 0.26*SLA_hat) s.t. F <= 1.0105*F*<br/>return final_sol (L1654)"]
```

---

## 2. Peta Lengkap Pemanggilan Evaluator (`evaluate()`) & Pemakaian FE

> **Fakta Kritis Ujian Lisan:**  
> Di seluruh 1.658 baris kode, panggilan asli `evaluate(...)` ke SDK/harness **HANYA ADA DI 1 BARIS: `L1318`** di dalam wrapper `evaluate_batch()` (`L1308–L1325`).  
> Semua komponen lain **wajib melewati `evaluate_batch()`** agar 100% dilindungi:
> 1. **FE Deduplication Cache** (`seen`, `L1311–L1314`): hash `(tuple(assign), tuple(prio))` mencegah pengiriman solusi kembar (0 FE terbuang).
> 2. **Budget Cap Guard** (`L1315–L1317`): memotong batch agar tidak melewati `evaluate.remaining`.
> 3. **Pelacakan `best["F"]` otomatis** (`L1323–L1324`).

Berikut **seluruh 7 titik pemanggil `evaluate_batch()`** beserta alokasi FE eksaknya:

| # | Baris Kode | Fase | Apa yang Dievaluasi? | Jumlah FE Dipakai | Tujuan Metrik |
| :-: | :---: | :--- | :--- | :--- | :--- |
| **1** | **`L1343`** | Tahap 1 | 1 jadwal warm-start (`first`) hasil kalibrasi prior 0-FE | **`1 FE`** | Keamanan *anytime* sejak FE pertama |
| **2** | **`L955`** *(via `L1351`)* | Tahap 2A (Wave 1) | `1 base + k probe` per tier RAM aktif (`SMALL → MEDIUM → LARGE → XLARGE`) | **Normal:** ~`300–800 FE` (`3%–7%`)<br>**Tight:** maks `9.4% FE - 7` (`~133–230 FE`) | Mengukur durasi asli task hingga error median `0,25%–1,06%` |
| **3** | **`L1375`** | Tahap 2A *(khusus tight)* | 2 kandidat Measured SA (`s1a`, `s1b`) berbasis data Wave 1 | **`2 FE`** *(tepat sebelum `10% FE`)* | Mendongkrak **Efficiency `E @ 10%`** di tier tight (`H-G1`, `H-R1`, `H-R3`, `H-S2`) |
| **4** | **`L955`** *(via `L1388`)* | Tahap 2B *(khusus tight)* | Wave 2: mengukur sisa task terukur yang belum sempat di Wave 1 | Maks sampai `ceil(0.25*B) - 8` (`~10–330 FE`) | Melengkapi identifikasi durasi sebelum checkpoint `25% FE` |
| **5** | **`L1437`** | Tahap 3 | 5 kandidat penuh Digital-Twin (`sa_exact`, `sa_det`, `2ph_2.8`, `2ph_4.5`, `sa_rob1`) | **`5 FE`** *(1 batch IPC)* | Mengunci **Quality `Q`**, **`E @ 10%/25%`**, dan basis **`K`** |
| **6** | **`L1548`** | Tahap 4 *(eff ≥ 86%)* | Sapuan akhir: 4 margin Moore-Hodgson (`0.86..1.12`) + 2 polish `best_phi_queues` + 1 Two-Phase `sla=3.8` | Maks **`7 FE`** *(sesudah `50% FE`)* | Memeras sisa `K` & `Q` tanpa mengganggu checkpoint `E` |
| **7** | **`L1576` & `L1601`** | Tahap 4 *(Loop Utama)* | Batch tetangga tersaring Digital-Twin (`L1576`) + gabungan non-konflik Combo Acceptance (`L1601`) | Sisa budget FE (`base_k = 10` tight, `20` normal `<800`, `28` normal `>=800`, adaptif s.d. `96`; Combo `1–3 FE`) | Menyempurnakan jadwal langsung terhadap evaluator aktual |

---

## 3. Bedah 7 Modul Kode (`L1–L1658`)

### Modul 1 — Konstanta & Kalibrasi Empirical-Bayes 0-FE (`L53–L147`)
- **`L53–L58`:** Konstanta inti: `LATE_TOL = 0.05` (sesuai `oracle.py`), `CPU_STOP = 0.80` (berhenti di 80% `cpu_limit_s`), `WALL_STOP = 0.90` (berhenti di 90% `time_limit_s`).
- **`L61–L82` (`RATIO_TABLE`):** Matriks `20 × 51` kuantil rasio estimasi-terhadap-aktual yang diekstrak langsung dari berkas publik resmi `soka-kit/calibration.json` (dibagi 20 kelompok ukuran job × 51 titik persentil `0%, 2%, ..., 100%`).
- **`L88–L147` (`calibrate_prior`):**
  - **Mengapa perlu?** Estimasi pengguna (`est_length`) sering bias (job pendek sering dilebih-lebihkan 3–5×, beberapa job panjang justru *under-estimated*).
  - **Cara kerja (0 FE, pure stdlib, tanpa `numpy`):** Mensimulasikan sampel sintetis dengan seed deterministik `20261204` (`24` atau `36` replika per task), mengelompokkan ke `n_bins` (`8..36` bin) berdasarkan $\log(\text{est})$, menghitung rata-rata koreksi `cm` dan simpangan baku `cs` per bin, lalu mengembalikan momen log-normal posterior:
    $$\mu_i = \text{est}_i \cdot \exp\!\left(c_m + \tfrac{1}{2} c_s^2\right), \qquad \sigma_i^2 = \mu_i^2 \cdot \bigl(\exp(c_s^2) - 1\bigr)$$

### Modul 2 — Fast Incremental `DigitalTwin` & `FastSchedule` (`L153–L547`)
- **`L153–L168` (`_lateness_gauss`):** Menghitung ekspektasi tardiness $\mathbb{E}[\max(0, T - d)]$ dan probabilitas terlambat $\mathbb{P}(T > d + 0.05)$ secara analitik memakai `math.erf` untuk waktu selesai $T \sim \mathcal{N}(t, v)$. Jika varians $v \le 10^{-18}$ (mode deterministik), otomatis jatuh ke rumus eksak $\max(0, t-d)$.
- **`L171–L348` (`DigitalTwin`):**
  - `vm_stats(j, queue)` (`L210–L315`): jalur cepat terpisah untuk `1-PE` (`L229–L253`), `2-PE` (`L255–L297`), dan general `k-PE` (`L299–L315`), menghitung 6 nilai sekaligus: `(completion C_j, load B_j, cost_j, tard_j, late_j, fin_sum_j)`.
  - `compose(...)` (`L317–L348`): menyusun rumus resmi fitness + dukungan `sla_mult` (untuk Two-Phase SA), `smooth` (penalti halus pada VM yang melampaui `0.85 * M` agar SA tidak "buta" di dataran *makespan*), dan **cushion cost cap `c_eff = 0.997 * self.Cmax` (`L340`)** agar fluktuasi durasi `< 0,3%` tidak pernah melanggar `cost_max`.
- **`L351–L534` (`FastSchedule`):**
  - **Kunci kecepatan SA:** Saat mengevaluasi perpindahan task antara VM `u` dan `v`, `try_change(change)` (`L408–L492`) **HANYA menghitung ulang 1–2 VM yang berubah** dalam $O(n/m)$ (bukan $O(n \log n)$ seluruh jadwal!).
  - **Extrema $O(1)$ (`L425–L467`):** Menyimpan 3 VM dengan `C` tertinggi (`c_top3`), 3 VM `B` tertinggi (`b_top3`), dan 3 VM `B` terendah (`b_bot3`), sehingga `M`, `max_B`, dan `min_B` yang baru selalu bisa ditemukan dalam $O(1)$ tanpa men-scan seluruh $m$ VM!
- **`L537–L547` (`queues_to_solution`):** **Kompresi Rank Integer per-VM** — mengubah antrean tiap VM menjadi `prio[i] = 0, 1, 2, ..., k-1` (integer kecil, bukan float deadline panjang). Di Oracle dan CloudSim Plus, urutan antreannya **100% identik bit-for-bit**, namun ukuran JSON IPC di sandbox gVisor turun **~40%**.

### Modul 3 — Exact Per-VM Moore-Hodgson & Multi-Heuristic Starts (`L553–L736`)
- **`L553–L602` (`moore_hodgson_queue`):**
  - Untuk mesin tunggal (`1-PE`), teorema klasik **Moore-Hodgson ($1 \mid\mid \sum U_j$)** secara matematis **optimal meminimalkan jumlah task yang terlambat**: urutkan task berdasarkan deadline terawal (EDD); setiap kali waktu kumulatif melewati `dl[i] * margin + 0.05`, keluarkan task dengan durasi `L` terbesar dari himpunan *on-time* dan pindahkan ke ekor (`ejected`).
  - Untuk mesin `2-PE` (`L576–L601`), diterapkan ekstensi simulasi 2-core untuk menguji apakah pembuangan job terpanjang menjaga seluruh *on-time set* tetap tepat waktu.
- **`L708–L736` (`build_initial_starts`):** Membangun 5 konstruksi awal cepat (0 FE): `edd_mct`, `lpt_mct`, `spt_mct`, `cg_bal` (Composite Greedy seimbang), `cg_cost` (fokus biaya), ditambah jangkar **`min_cost`** (`L722–L735`) bila `cost_max` aktif. Semua hasil konstruksi langsung dirapikan dengan `moore_hodgson_queue`.

### Modul 4 — 3-Tier Cascade Ballast + Empty-Anchor VM (`L742–L977`) — *Inovasi Inti!*
Ini adalah bagian yang paling sering dikagumi sekaligus ditanyakan secara mendalam oleh dosen:
- **Ide dasar fisika pengukuran:** Evaluator hanya mengembalikan 1 angka `fitness` bulat 4 angka penting. Jika kita menumpuk beberapa task *ballast* pada 1 VM probe `z` sampai `C_z >= 1.85 * max_other + max_targ_dt` (`L925`), maka **`z` dijamin menjadi penentu tunggal `makespan` (`M = C_z`) dan `max_B` (`max_B = B_z`)**. Saat 1 task target `i` dipindahkan ke ekor `z`, perubahan fitness `obs = f_probe - f_base` menjadi fungsi monoton langsung dari durasi aktual $L_i$!
- **Mengapa 3-Tier Cascade (`L834–L848`)?**
  - Solver M2 `#161` hanya memakai VM `MEDIUM` (`1000 MIPS, 2048 MB`), sehingga task `4096/8192 MB` tidak pernah terukur dan task `<= 1024 MB` hanya mendapat separuh sinyal.
  - `v06` mengukur berurutan dari tier RAM terkecil ke terbesar: **`SMALL` (`500 MIPS`, sinyal 2× lebih tajam!) → `MEDIUM` (`1000 MIPS`) → `LARGE` (`2-PE 1000`) → `XLARGE` (`2-PE 2000`)**. Karena kaskade, saat masuk tier `2-PE`, *ballast*-nya memakai task yang **sudah terukur akurat** dan diurutkan LPT (`L935`) agar kedua core `PE0` dan `PE1` seimbang!
- **Mengapa Empty-Anchor VM `z_empty` (`L884–L893`)?**
  - Pada eksperimen awal, ditemukan bias sistematis `-17%` di `P-G-N` dan `+24%` di `P-R-N`. Akar masalahnya: `DI = (max_B - min_B) / mean_B`. Jika VM asal `a_src` kebetulan menjadi `min_B` di realitas tetapi bukan di model (atau sebaliknya), turunan `dDI` meleset 2×!
  - **Solusi elegan 2 baris (`L884–L893`):** Kosongkan 1 VM kapasitas terkecil `z_empty != z` (`queues[z_empty] = []`). Akibatnya, **`min_B ≡ 0.0` mutlak** pada `base` maupun semua `probe` — baik di `DigitalTwin` maupun di Oracle asli! Bias `-17%/+24%` lenyap total; galat `p90` turun dari `6,62% → 1,44%` (`P-G-N`) dan `15,69% → 2,41%` (`P-R-N`).
- **Mengapa Snapshot Newton (`L758–L813`) + 2× Reinversi 0-FE (`L969–L975`)?**
  - Hasil inversi disimpan ke salinan `new_mean_t` lalu baru di-commit setelah 1 tier selesai (`L812`) agar tidak mencemari `base_stats` task berikutnya.
  - Setelah seluruh task terukur, `mean_B` kini akurat hingga `< 0,1%`, sehingga 2 pass reinversi ulang terhadap `saved_tiers` dilakukan di **0 FE** untuk memeras akurasi akhir.

### Modul 5 — Move Generators (`L983–L1108`)
- `_random_change` (`L1010–L1046`): 44% pindah VM (`relocate` dengan posisi sisip EDD), 32% tukar antar-VM (50% *size-matched swap* berdurasi mirip dalam rentang `mov_by_len` agar tidak merusak balance, 50% acak), 24% geser prioritas intra-VM (35% eject ke ekor, 65% acak).
- `_targeted_change` (`L1049–L1108`):
  1. Jika `tot_cost > 0.98 * Cmax` (`L1054`): pindahkan task dari VM berbiaya per-MI tertinggi ke top-3 VM termurah.
  2. 42% (atau tanpa deadline): pindahkan task dari VM *makespan* / `B` terpadat ke top-4 VM teringan.
  3. 20%: *Hot↔Cold size-matched swap* antara VM terpanas dan 3 VM terdingin (memilih pasangan `L2 ≈ 0.75 * L1`).
  4. 38%: fokus pada VM yang punya keterlambatan — 25% langsung jalankan **Per-VM Moore-Hodgson** (`L1084–L1089`), sisanya majukan task terlambat di antrean atau pindahkan ke VM lebih cepat.

### Modul 6 — Soft-Makespan SA & Exhaustive 2-Opt Polish (`L1113–L1245`)
- **`run_sa` (`L1113–L1158`):** Menyalakan `tw.smooth = 5.0` di awal agar SA melihat gradien penurunan beban seluruh VM yang mendekati `makespan`, lalu meluruhkannya ke `0.0` pada 55% waktu sehingga 45% akhir SA murni mengoptimasi objektif asli. Suhu `T` beradaptasi setiap 256 langkah mengikuti kurva rasio terima `0.28 → 0.0015`.
- **`deterministic_twin_polish` (`L1161–L1245`):** Coordinate-descent deterministik 0-FE hingga 4 pass:
  1. `best_relocate` seluruh task (VM panas didahulukan),
  2. **Hot↔Cold 2-Opt Swap** (`L1196–L1234`): uji pertukaran pasangan task kompatibel RAM antara 4 VM terpanas × 6 VM terdingin (`L2 < 1.15 * L1`) untuk memecah *local optimum* relocate tunggal,
  3. `apply_moore_hodgson_all` (`L1237–L1242`) untuk meminimalkan keterlambatan di tiap VM.

### Modul 7 — Orkestrasi `solve()`: 2-Wave, Two-Phase Portfolio, Stage 4 & Rubric Selection (`L1279–L1654`)
- **Tahap 1 (`L1328–L1343`):** Prior calibration + 1 warm-start SA singkat + evaluasi `1 FE`.
- **Tahap 2A/2B (`L1346–L1393`):** Deteksi otomatis `tight = (budget / n) <= 8.0` (`L1287`). Di normal semua selesai di Wave 1 (`< 9.4% FE`); di tight jika masih banyak task terukur tersisa (`unmeas_sig >= 12`), jalankan 2 SA Wave 1 (`2 FE` sebelum 10% FE), lalu Wave 2 sebelum 25% FE + cross-wave reinversi 0-FE.
- **Tahap 3 (`L1396–L1461`):** 5 run penuh di 0 FE:
  - `sa_exact` (`safety=0.15, vs=0.35, sla=1.0`), `sa_det` (`0.0, 0.0, 1.0`), `sa_rob1` (`0.55, 0.85, 1.0`) → 3 jangkar **Quality `Q` & `E`**.
  - **`2ph_2.8`** (`SA sla=2.8 → Polish sla=1.75`) dan **`2ph_4.5`** (`SA sla=4.5 → Polish sla=1.75`) → **Two-Phase High-SLA SA**: melewati barier diskrit deadline dulu lalu merapikan *makespan* & `DI`.
  - Seluruh 5 kandidat dievaluasi dalam 1 batch (`5 FE`) dan dicatat ke `pareto_pool`.
- **Tahap 4 (`L1464–L1628`):**
  - Hitung `model_gap` (`L1483`): bila `> 2.5%` (indikasi *hidden VM MIPS jitter*), eksplorasi acak naik `22% → 45%` dan Pareto override akhir dimatikan (`L1637`).
  - Pacing `k_fe` adaptif berbasis laju murni Phase 4 (`p4_fe / p4_w`, `L1495–L1507`) agar wall-time gVisor tetap tuntas aman.
  - Sapuan Final Pareto + Moore-Hodgson (`L1516–L1558`, 7 FE) setelah `50% FE` terkunci.
  - **Multi-Tier Combo Acceptance (`L1585–L1610`)** + **Plateau Walk sadar-`tie_score` (`L1617–L1625`)** pada pembulatan 4 angka penting.
- **Seleksi Akhir Sadar-Rubrik (`L1630–L1647`):** Memilih kandidat di `pareto_pool` yang meminimalkan $\Phi = F_{\text{oracle}} + 0.26 \cdot \widehat{\text{SLA}}$ dengan pagar ketat $F_{\text{oracle}} \le F^* + 1.05\% \cdot F^*$ (untuk memaksimalkan langsung rubrik $0.60\,Q + 0.15\,K$ tanpa merusak $Q$ dan $S$).
