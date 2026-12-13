# 03 — Bank 25 Pertanyaan & Jawaban Ujian Lisan (Ala Dosen SOKA)

> Disusun langsung berdasarkan mekanisme ujian lisan SOKA (`soal/README.md` L124): dosen menerima daftar pertanyaan otomatis dari **kode `v06`, trace run `#203`, dan Strategy Card Kelompok C-6**. Hafalkan **inti logikanya** (bukan teks mati) agar bisa menjawab lugas meski pertanyaan dibolak-balik.

---

## Bagian I — Alur Kode & Pemakaian Evaluation Budget (FE)

### Q1. Jelaskan alur `solve()` dari awal sampai `return final_sol` secara ringkas!
- **Jawab:** `solve()` (`L1279`) dibagi menjadi **4 tahap**:
  1. **Tahap 1 (`0 → 1 FE`, `L1328`):** Kalibrasi prior 0-FE dari `RATIO_TABLE` (`calibration.json`), buat warm-start cepat, evaluasi 1 FE agar sudah punya jadwal sah sejak awal (*anytime safety*).
  2. **Tahap 2 (`L1346–L1393`):** Identifikasi durasi aktual task via **3-Tier Cascade + Empty-Anchor VM** (`measure_tier_batch`). Di tier *normal* selesai 1 gelombang `< 9.4% FE`; di tier *tight* dibagi 2 gelombang (Wave 1 + 2 SA sebelum `10% FE`, Wave 2 sebelum `25% FE`).
  3. **Tahap 3 (`L1396–L1461`):** Jalankan 5 konfigurasi Digital-Twin SA + 2-Opt Polish + Moore-Hodgson di **0 FE** (3 jangkar `pure-F` + 2 varian Two-Phase High-SLA), lalu evaluasi semua 5 kandidat dalam **1 batch (5 FE)**.
  4. **Tahap 4 (`L1464–L1647`):** Habiskan sisa FE untuk *Digital-Twin-Guided Oracle Local Search* + *Combo Acceptance* + *Plateau Walk* + sapuan akhir Moore-Hodgson/Pareto, lalu kembalikan `final_sol` hasil seleksi sadar-rubrik (`L1654`).

### Q2. Baris mana yang memanggil evaluator, dan berapa total FE di tiap tahap?
- **Jawab:** Pemanggilan SDK `evaluate()` hanya ada di **satu baris: `L1318`** di dalam `evaluate_batch()`. Ada **7 titik pemanggil**:
  - `L1343`: `1 FE` (warm-start awal).
  - `L955` (Wave 1 `L1351`): `~300–800 FE` di normal (`3%–7%`), atau maks `9.4% FE - 7` di tight.
  - `L1375` (Wave 1 SA, khusus tight): `2 FE` tepat sebelum checkpoint `10% FE`.
  - `L955` (Wave 2 `L1388`, khusus tight): sisanya hingga `ceil(0.25*B) - 8` sebelum checkpoint `25% FE`.
  - `L1437` (Tahap 3): `5 FE` (5 kandidat portfolio Digital-Twin).
  - `L1548` (Tahap 4 final sweep): maks `7 FE` sesudah `50% FE`.
  - `L1576` & `L1601` (Tahap 4 loop): seluruh sisa FE (`batch_k` 10–28, adaptif hingga 96, + `1–3 FE` saat Combo Acceptance aktif).

### Q3. Berapa kandidat yang disaring surrogate per 1 FE di Tahap 4, dan bagaimana mencegah FE duplikat?
- **Jawab:** Di `L1560`, `pool_sz = max(k_fe * 3, min(84, k_fe * 4))`, artinya setiap 1 FE yang dikirim ke evaluator telah disaring dari **3 hingga 4 kandidat gratis** di `DigitalTwin` (ditambah **ribuan iterasi SA + 2-opt polish 0-FE** di Tahap 3!). Untuk mencegah FE duplikat, `evaluate_batch()` (`L1311–L1314`) menyimpan `key = hash((tuple(a), tuple(p)))` di set `seen`; kandidat yang sudah pernah dievaluasi otomatis dilewati sebelum memanggil `evaluate()`.

### Q4. Kenapa `queues_to_solution()` (`L537`) mengisi `prio[i] = pos` (`0, 1, 2, ...`) alih-alih memakai deadline float?
- **Jawab:** Evaluator (`oracle.py` & CloudSim Plus) hanya memakai `prio` untuk **mengurutkan antrean per VM** (`key=(assign[i], prio[i], i)`). Mengganti angka float (mis. `1423.7582`) menjadi rank integer rapat `0..k-1` menghasilkan jadwal yang **100% identik bit-for-bit**, namun memangkas ukuran payload JSON IPC sekitar **40%** (sangat mempercepat komunikasi stdin/stdout di sandbox gVisor untuk `n = 800–1000`) dan membuat key deduplikasi `seen` lebih bersih.

### Q5. Mengapa batas `CPU_STOP = 0.80` (`L57`) dan `WALL_STOP = 0.90` (`L58`) memakai dua jam berbeda (`process_time` vs `monotonic`)?
- **Jawab:** Di server gVisor, proses solver bisa terkena batas **CPU time** (perhitungan Python di `DigitalTwin`/SA) **atau** batas **wall time** (waktu tunggu IPC JSON bolak-balik dengan judge). Memakai `time.process_time()` menjaga agar solver tidak pernah terkena `SIGXCPU` (TLE), sementara `time.monotonic()` + pacing `batch_k` adaptif (`L1495–L1507`) menjaga agar solver tidak kehabisan wall-time sebelum mengirim pesan `final`.

---

## Bagian II — Surrogate vs Aktual & Identifikasi Durasi (Inti Inovasi `v06`)

### Q6. Mengapa kita tidak boleh percaya penuh pada `problem.surrogate()` bawaan?
- **Jawab:** `problem.surrogate()` menghitung fitness memakai **`est_length`** (estimasi pengirim job). Pada dataset nyata (`GoCJ`, `SDSC`), estimasi bisa meleset 3–5× lebih lama dari aktual atau justru 1,5× lebih cepat dari aktual. Jika optimasi hanya mempercayai surrogate mentah, jadwal akan *over-fitting* ke durasi palsu sehingga *makespan* meleset dan puluhan task terlambat di evaluator asli.

### Q7. Bagaimana cara `measure_tier_batch()` (`L817`) mengetahui durasi aktual task padahal evaluator hanya mengembalikan 1 angka `fitness`?
- **Jawab:** Dengan **teknik ballast terisolasi + inversi Newton**:
  1. Kita pilih 1 VM probe `z` (1-PE & MIPS terkecil di tier RAM tersebut agar sinyal $\Delta t = L_i / \text{mips}_z$ sebesar mungkin) dan menumpuk beberapa task *ballast* di `z` hingga waktu selesainya `>= 1.85 * max_other + max_targ_dt` (`L925`).
  2. Karena `z` jauh paling sibuk, `z` menjadi penentu tunggal `makespan` (`M = C_z`) dan beban maksimum (`max_B = B_z`).
  3. Untuk setiap task target `i`, kita kirim 1 jadwal probe yang memindahkan `i` ke ekor `z` (`L950`), lalu hitung selisih `obs = f_probe - f_base`.
  4. `_invert_tier()` (`L742`) menjalankan **5 iterasi Newton-Raphson** untuk mencari $L_i$ yang membuat prediksi `DigitalTwin` sama persis dengan `obs`. Hasilnya, error median durasi jatuh dari ~25% menjadi **`0,25%–1,06%`**!

### Q8. Apa fungsi Empty-Anchor VM (`z_empty` di `L889`)? Kenapa itu penting sekali?
- **Jawab:** Rumus Degree of Imbalance adalah $\text{DI} = (\max B - \min B) / \bar{B}$. Tanpa `z_empty`, saat kita memindahkan task `i` keluar dari VM asalnya `a_src`, jika `a_src` kebetulan adalah VM dengan beban teringan ($\min B$) di realitas namun bukan di estimasi (atau sebaliknya), maka perubahan $\text{DI}$ melompat 2× lebih besar/kecil dari prediksi model — memicu bias sistematis `-17%` sampai `+24%`!
- Dengan **mengosongkan 1 VM terkecil `z_empty`** (`queues[z_empty] = []`), **`min_B` dijamin identik `0.0`** pada `base` dan seluruh `probe` di model maupun di Oracle asli. Bias hilang total: error `p90` turun dari `6,62% → 1,44%` di `P-G-N` dan `15,69% → 2,41%` di `P-R-N`.

### Q9. Kenapa harus 3-Tier Cascade (`SMALL → MEDIUM → LARGE → XLARGE`), bukan cukup 1 VM probe saja?
- **Jawab:** Ada 2 alasan:
  1. **Kelayakan RAM:** Task berkebutuhan `4096 MB` atau `8192 MB` tidak boleh masuk ke VM `SMALL`/`MEDIUM` (`1024/2048 MB`). Kalau hanya pakai 1-PE `MEDIUM` (seperti `#161`), seluruh task besar `> 2 GB` tidak pernah terukur!
  2. **Resolusi Sinyal:** Task `<= 1024 MB` yang diukur di `SMALL` (`500 MIPS`) menghasilkan perubahan waktu eksekusi **2× lebih besar** dibanding di `MEDIUM` (`1000 MIPS`), sehingga 2× lebih tahan terhadap pembulatan 4 angka penting evaluator. Dan karena urutan kaskade dari kecil ke besar, saat masuk ke VM `2-PE` (`LARGE`/`XLARGE`), *ballast*-nya memakai task yang **sudah terukur akurat** dan disusun LPT (`L935`) agar kedua core `PE0` dan `PE1` seimbang.

### Q10. Kenapa `_invert_tier()` (`L758`, `L812`) menulis ke `new_mean_t` dulu baru commit di akhir, dan kenapa ada 2 pass reinversi 0-FE (`L969`)?
- **Jawab:**
  - `base_stats` dihitung sekali sebelum loop probe memakai snapshot `mean` awal. Jika `mean[i]` diubah langsung di tengah loop, prediksi `_pred_df` untuk task berikutnya jadi tidak konsisten dengan `base_stats`. Menyimpan ke `new_mean_t` lalu commit serentak di `L812` menjaga konsistensi penuh.
  - Setelah seluruh task terukur, `mean_B` (penyebut `DI`) yang tadinya masih memakai estimasi prior kini berubah menjadi akurat (`< 0,1%` error). Maka kita jalankan **2 pass reinversi ulang pada data `res_map` yang sudah tersimpan di memori (0 FE tambahan!)** agar seluruh `mean[i]` konvergen sempurna.

### Q11. Apa yang terjadi jika hidden instance punya *hidden VM MIPS jitter* (kecepatan asli VM berbeda ±16% dari spesifikasi publik)?
- **Jawab:** Kami sudah mengantisipasinya secara eksplisit lewat **`model_gap`** (`L1483–L1485`) dan memverifikasinya di stress-test `S-MipsJit`:
  - Setelah Tahap 3, solver membandingkan fitness asli evaluator (`f_cur`) dengan prediksi `DigitalTwin` (`tw_det`). Pada instance normal, selisihnya `< 1%`; pada `S-MipsJit`, selisihnya langsung terdeteksi (`mgap = 25,5% > 2,5%`).
  - Begitu `model_gap > 2.5%`, solver otomatis: (1) menaikkan porsi eksplorasi acak Tahap 4 dari **22% → 45%** agar pencarian langsung dipandu evaluator asli, dan (2) **menonaktifkan Pareto override akhir (`L1637`)** agar tidak percaya pada `SLA_hat` yang bias. Hasil stress-test `S-MipsJit`: tetap `OK`, `pen = 0.0000`, `fit = 1.1255`.

### Q12. Kenapa `calibrate_prior()` memakai `RATIO_TABLE` dari `calibration.json`? Apakah itu termasuk *overfitting* ke public instance?
- **Jawab:** **Tidak.** `soka-kit/calibration.json` adalah berkas statistik kalibrasi publik resmi yang memang disediakan panitia/dosen di dalam `soka-kit` untuk memodelkan distribusi error estimasi secara umum (sama seperti dataset mentah `GoCJ`/`SDSC`). Kode kita sama sekali **tidak** membaca `problem.id` dan tidak menyimpan angka apa pun yang spesifik pada 6 public instance — buktinya di 9 **hidden** instance server (`#203`), skornya **`96/100` (`Q=98.13, S=100.0`)**, sangat konsisten dengan skor lokal (`97/100`).

---

## Bagian III — Optimasi (`Q`, `S`, `E`, `K`), Constraint, & Matematika

### Q13. Bagaimana solver menjaga agar **Efficiency `E` (`97.63` di server)** setinggi itu di checkpoint 10%, 25%, dan 50% FE?
- **Jawab:** Dengan **penjadwalan 2-Gelombang sadar-checkpoint**:
  - Di **tier normal** (`6K–20K FE`), 100% task terukur hanya butuh `3%–7% FE` (selesai di Wave 1 `< 9.4% FE`), lalu Tahap 3 langsung mengevaluasi 5 jadwal hasil Digital-Twin SA **sebelum `10% FE`** — jadi di checkpoint `10%`, `Q` sudah langsung `98–99+`!
  - Di **tier tight** (`1.5K–5K FE`), jika semua task diukur sekaligus sebelum SA (seperti di `#161`), checkpoint `10% FE` terlewat tanpa jadwal Measured SA. Di `v06`, Wave 1 dibatasi ketat `< 9.4% FE` lalu langsung mengevaluasi 2 Measured SA (`L1375`) **sebelum `10% FE`**, barulah Wave 2 melengkapi pengukuran + 5 portfolio Stage 3 **sebelum `25% FE`**. Hasilnya `E` melonjak **`+7,01` poin** (`90.62 → 97.63`)!

### Q14. Apa itu **Two-Phase High-SLA SA → Rubric-Φ Polish** (`2ph_2.8`, `2ph_4.5` di `L1416–L1417`) dan kenapa tidak cukup pakai `sla_mult = 1.0` saja?
- **Jawab:** Ada 2 alasan matematis:
  1. **Struktur Rubrik:** Nilai akhir adalah $0.60\,Q + 0.10\,S + 0.15\,E + 0.15\,K$. Komponen `SLA` sudah berbobot `0.30` di dalam `fitness` ($Q$), **dan** muncul lagi sebagai 100% penentu Compliance $K$ (bobot `15%` Nilai)! Jadi bobot efektif `SLA` terhadap total Nilai lebih tinggi daripada `0.30` (sekitar `1.75×`).
  2. **Barier Energi Diskrit:** Jumlah task terlambat adalah fungsi tangga (*step function*). Jika SA dijalankan dengan bobot SLA normal (`1.0`), SA sulit melewati barier untuk merombak penempatan task ber-deadline ketat. Maka di Fase 1 SA dijalankan dengan `sla_mult = 2.8` dan `4.5` untuk menemukan lembah *low-SLA*, lalu di Fase 2 dipoles dengan `deterministic_twin_polish` pada `tw_phi` (`sla_mult = 1.75`) untuk merapikan *makespan* dan `DI` tanpa merusak deadline.

### Q15. Jelaskan seleksi akhir sadar-rubrik (`L1630–L1647`): apa maksud `beta_k = 0.26` dan `max_trade = 1.05%`?
- **Jawab:** Solusi yang dikembalikan `solve()` menentukan `Q` (60%) dan `K` (15%), sedangkan checkpoint `E` (`10%/25%/50%`) sudah terkunci dari `best_so_far` pure-`F`. Di akhir, dari semua kandidat yang sudah dievaluasi resmi (`pareto_pool`), kita memilih yang meminimalkan $\Phi = F_{\text{oracle}} + 0.26 \cdot \widehat{\text{SLA}}$ **dengan pagar aman keras** $F_{\text{oracle}} \le 1.0105 \cdot F^*$. Artinya, kita hanya mau menukar kenaikan fitness maksimal `1,05%` jika penurunan `SLA`-nya minimal ~4× lebih besar (sehingga tambahan skor `K` jauh melampaui sedikit penurunan `Q`). Jika tidak ada trade-off yang menguntungkan (seperti di `P-R-T`/`P-S-T`), ia otomatis tetap memilih `F*` murni.

### Q16. Mengapa **Consistency `S` mencapai `100.0` sempurna** di seluruh 9 hidden instance (27/27 run) dan 6 public instance (18/18 run)?
- **Jawab:** `S = 100` tercapai bila Koefisien Variasi $\text{CV} \le 0.5\%$. Di `v06`, CV lokal rata-rata hanya **`0,12%`** karena:
  1. Kalibrasi prior (`calibrate_prior`, seed tetap `20261204`), portofolio konstruksi awal (`build_initial_starts`), dan pengukuran durasi (`measure_tier_batch`) **100% deterministik**.
  2. Di Tahap 3, kelima run SA memakai `DigitalTwin` yang sama-sama akurat `< 1%` dan selalu ditutup `deterministic_twin_polish` (relocate + 2-opt + Moore-Hodgson) yang mengonvergenkan semua seed ke lembah global yang nyaris identik.
  3. Di Tahap 4 tetap menggunakan objek `rng` resmi dari SDK sesuai aturan.

### Q17. Bagaimana algoritma menjamin 100% kelayakan RAM, menangani deadline, dan mencegah pelanggaran `cost_max`?
- **Jawab:**
  - **RAM (100% feasible):** Daftar `allowed = [problem.eligible_vms(i) for i in range(n)]` dibuat sekali di `L1292` dan menjadi satu-satunya ruang pilih di seluruh konstruksi, pengukuran, SA, 2-opt swap, dan Stage 4.
  - **Deadline / SLA:** Exact Per-VM **Moore-Hodgson ($1 \mid\mid \sum U_j$)** di setiap konstruksi (`L649`, `L703`), polish (`L1239`), operator targeted (`L1087`), dan sapuan akhir 4 margin (`0.86, 0.95, 1.00, 1.12`, `L1525`), ditambah Two-Phase High-SLA SA dan seleksi akhir sadar-rubrik.
  - **`cost_max` & `deadline_s`:** Jangkar `min_cost` di konstruksi awal (`L722`), operator pindah dari VM termahal ke termurah saat `tot_cost > 0.98*Cmax` (`L1054`), dan **cushion `c_eff = 0.997 * self.Cmax` (`L340`)** agar selisih pengukuran `< 0,3%` tidak pernah menyentuh penalti (`pen = 0.0000` di stress-test `S-CostCap`).

### Q18. Apa perbedaan perilaku `v06` pada tier *tight* vs tier *normal*?
- **Jawab:** Di `L1287`, solver mendeteksi secara otomatis dari properti umum `tight = (problem.budget / max(1, n)) <= 8.0` (tanpa hardcode `problem.id`!):
  - **Tier *tight* (`1.5K–5K FE`):** Mengaktifkan pengukuran **2-Gelombang (`need_wave2`)** agar checkpoint `10%` & `25%` tetap tinggi, memakai `s3_scale = 0.72` (menyisakan CPU untuk Wave 1 SA), dan `base_k = 10` di Stage 4.
  - **Tier *normal* (`6K–20K FE`):** 100% pengukuran selesai di **Wave 1 (`3%–7% FE`)**, memakai `s3_scale = 0.84` untuk konvergensi SA lebih dalam sebelum `10% FE`, dan `base_k = 20` (`28` jika `n >= 800`) untuk kecepatan IPC.

### Q19. Apa itu *Plateau Walk* pada 4 angka penting (`L1617–L1625`) dan *Multi-Tier Combo Acceptance* (`L1585–L1610`)?
- **Jawab:**
  - **Plateau Walk:** Karena evaluator membulatkan fitness ke **4 angka penting** (mis. `1.436` mencakup rentang `[1.4355, 1.4365)`), banyak langkah bagus mengembalikan angka bulat yang sama persis (`fn == f_cur`). Jika `DigitalTwin` memastikan langkah itu benar-benar menurunkan fitness unrounded (`F_tw < cur.F`), kita tetap menerima perpindahan tersebut dan memperbarui `best["sol"]` via `tie_score`, sehingga jadwal perlahan menembus batas pembulatan berikutnya dan sekaligus menurunkan `SLA` di dalam bin pembulatan yang sama.
  - **Combo Acceptance:** Jika dalam 1 batch Stage 4 ada `>= 2` langkah yang membaik di evaluator, kita menggabungkan 2, 4, hingga 8 langkah yang menyentuh himpunan VM berbeda (*non-conflicting*) lalu mengevaluasinya dalam 1–3 FE — sering kali langsung melompat 2–4× lebih jauh dalam 1 iterasi.

---

## Bagian IV — Analisis Hasil Server (`#203`), Instance Lemah, & Perbandingan

### Q20. Kenapa skor `#203` paling rendah di `H-R1` (`93.81`), `H-S1` (`94.56`), `H-R3` (`94.74`), dan `H-S2` (`94.94`) dibanding `H-G1` (`98.55`) dan `H-R2` (`97.48`)?
- **Jawab (jawaban analitis kelas A!):** Keempatnya punya pola yang sangat jelas — semuanya berasal dari keluarga **`SDSC`** dan **`SYN-tight`**:
  1. **Sifat distribusi `SDSC` & `SYN`:** Rentang ukuran task sangat lebar (*heavy-tailed*, rasio task terbesar vs terkecil bisa > 100×) dan banyak task memiliki estimasi awal meleset `+150%..+200%`.
  2. **Batas kuantum 4 angka penting (`L805`):** Pada `SDSC` (`H-S1`, `H-S2`), sekitar 35%–55% task berukuran kecil-menengah punya sinyal `< 3.5 * quantum` saat `f_base ~ 2.2`, sehingga dilewati oleh filter `sig_est < 0.0018` (`L864`) atau ditolak inversinya di `L805`. Akibatnya `DigitalTwin` masih mengandalkan prior pada task-task kecil tersebut (sedangkan di `GoCJ` seperti `H-G1/G2/G3`, 100% task berhasil terukur presisi!).
  3. **Trade-off struktural `K` pada `H-S2` (`Q=99.10`, namun `Total=94.94`):** Di `H-S2` (SDSC 600 tight), deadline beberapa task sangat ketat dan berkonflik langsung dengan `makespan`/`cost`; karena sebagian task tidak terukur, penurunan `SLA` lebih terbatas (`K ≈ 71`) dibanding `H-G1` (`K ≈ 95+`).
  4. **Tight budget `n=1000` di `H-R3` (`5.000 FE`):** Mengukur ~1.000 task dalam 2 gelombang plus 2× reinversi memakan proporsi CPU lebih besar pada `n=1000`, menyisakan jatah iterasi SA yang sedikit lebih singkat dibanding `H-R2` (`16.000 FE`).

### Q21. Apa bedanya `#203` (`96/A`) dengan submission sebelumnya `#161` (`92/A`) dan `#66` (`85/AB`)?
- **Jawab:**
  - `#66` (`OP-CalHybrid-C6`, `85/AB`, Track A): belum mengukur durasi aktual per task — mengandalkan kalibrasi 0-FE + *Oracle Tomography* per VM + Moore-Hodgson + kompresi rank.
  - `#161` (`MeasuredSA-LS`, `92/A`, Track B): memperkenalkan pengukuran ballast 1-PE (`MEDIUM`) + Soft-Makespan SA (`+7` poin di atas `#66`), tetapi belum mengukur task `> 2 GB`, terkena bias `min_B` di `DI`, menunda evaluasi SA melewati `10% FE` di tier tight (`E = 90.62`), dan belum punya Moore-Hodgson/Two-Phase SLA (`K = 78.6`).
  - **`#203` (`MultiTierID-MHSA-C6`, `96/A`, Fusion Track A + B):** menggabungkan seluruh kekuatan keduanya ditambah **3-Tier Cascade + Empty-Anchor VM (`min_B ≡ 0`)**, **2-Wave scheduling**, **Two-Phase High-SLA SA → Rubric-Φ Polish**, **Hot↔Cold 2-Opt Swap**, **Exact Moore-Hodgson**, **Rank Compression**, dan **guard `cost_max` + `model_gap`**. Hasilnya: menang **9/9 hidden instance** atas `#161` (`Q +3.98`, `S +0.90 → 100.0`, `E +7.01`, `K +4.01`).

### Q22. Kenapa `v06` ditulis 100% pure Python stdlib tanpa `numpy`?
- **Jawab:** Operasi di dalam inner loop `FastSchedule.try_change()` hanya men-scan 1–2 antrean pendek (`n/m ≈ 15` task per VM). Untuk list kecil 15 elemen, *overhead* konversi array `numpy` justru lebih lambat dibanding loop skalar Python murni! Selain itu, pure stdlib membuat kode portabel 100% di semua environment (Windows, WSL, maupun server gVisor tanpa risiko beda versi library).

### Q23. Kenapa skor lokal (`97/A`) sedikit berbeda dengan skor server (`96/A`)?
- **Jawab:** Selisihnya sangat kecil (`96.57` lokal vs `95.91` server = hanya **`0,66` poin!**), yang justru membuktikan algoritma kita **sangat general dan tidak *overfit***! Perbedaan tipis itu wajar karena server menguji 9 hidden instance (termasuk 3 instance besar `n=1000`: `H-G3`, `H-R3`, `H-S3`) di dalam sandbox gVisor dengan latensi IPC berbeda dari laptop lokal.

---

## Bagian V — Integritas, Peran Tim, & Pertanyaan "Andai Kata"

### Q24. Jika diberi waktu 1 iterasi lagi (`v07`), perbaikan spesifik apa yang akan kalian lakukan?
- **Jawab:** Ada 2 perbaikan paling berdampak berdasarkan data `#203`:
  1. **Tidak membuang hasil ukur task *over-estimated* di `L805`:** Di `SDSC`/`SYN`, saat task ber-`est` besar ternyata aslinya kecil (`abs(slope)*x < 3.5*quantum`), saat ini `L805` membuang hasil ukurnya dan mengembalikannya ke prior salah (`+180%`). Padahal kita sudah tahu batas atasnya — menyimpannya dengan varians jujur `(0.7*quantum/slope)^2` langsung menurunkan galat `H-R1/H-R3/H-S1/H-S2` di **0 FE tambahan**.
  2. **Optimasi kecepatan `_invert_tier()` untuk `n=1000` (`H-R3`):** Memakai evaluasi inkremental `FastSchedule` di `_pred_df` alih-alih `sum(s[k] for s in st)` agar CPU untuk reinversi pada `n=1000` turun 4× dan dialihkan ke SA.

### Q25. Bagian mana yang memakai AI dan bagian mana kontribusi kalian sendiri?
- **Jawab:** Sesuai deklarasi jujur di Strategy Card: kami memakai asisten AI (Gemini) untuk membantu *brainstorming* komparatif, analisis hasil benchmark/PDF, penulisan struktur kode stdlib yang rapi, dan skrip pengujian stress-test. Namun seluruh arah rekayasa — diagnosis bottleneck `#61/#66/#161`, penemuan bug bias `min_B` lewat uji empiris lokal, desain fusi Track A + Track B, pengujian ablasi 6 putaran di 18 run + 5 skenario stress-test, hingga keputusan akhir upload `#203` — kami verifikasi dan pahami bersama oleh tim.
