# README Ketentuan Resmi Demo & Ujian Lisan + Strategi Cerdas Cermat (Kelompok C-6)

> **Berlaku untuk:** Demo & Ujian Lisan Final Project SOKA — *Hybrid Task Scheduling 2026*  
> **Submission Final Kelompok C-6 (`★`):** **Submission `#203` — `MultiTierID-MHSA-C6`** (**Skor Dasar = `96 / 100 · Grade A`**)  
> **Peringatan Kritis:** **❌ LAPTOP DILARANG DIBAWA KE RUANG UJIAN!** Hanya **catatan tertulis atau cetak (*print-out*)** yang diperbolehkan. Bukti kode harus merujuk langsung ke kode submission final yang dibuka penguji!

---

## 1. Ringkasan 11 Ketentuan Resmi (Wajib Hafal Sebelum Masuk Ruangan)

| # | Ketentuan Resmi | Implikasi Taktis untuk Kelompok C-6 |
| :-: | :--- | :--- |
| **1** | Bahan ujian diambil dari **submission final** (`source code`, `strategy card`, `hasil run`), deadline `11 Des 23.59 WIB`. | Fokus 100% hanya pada **`#203` (`MultiTierID-MHSA-C6` / `v06_multitier_id_mhsa_c6.py`)** + Strategy Card & hasil 27 run servernya. |
| **2** | Durasi **30 menit** per kelompok (demo singkat + tanya jawab). **Semua anggota wajib hadir.** | Demo pembuka harus super padat (**≤ 3–5 menit**), sisanya ~25 menit untuk 4 ronde cerdas cermat. |
| **3** | Pemilihan slot mengikuti kesepakatan kelas (undi / siapa cepat dia dapat); isi kode kelompok (`C-6`) di spreadsheet. | Pastikan `C-6` sudah tercatat pada 1 slot kosong & semua anggota kunci jadwal itu. |
| **4** | Tukar jadwal antarkelas diperbolehkan jika kedua kelompok setuju → perbarui kode kedua kelompok di spreadsheet. | Hanya lakukan jika darurat & langsung update spreadsheet bersama kelompok partner. |
| **5** | **Laptop TIDAK boleh dibawa ke ruang ujian.** **Catatan tertulis/cetak BOLEH dibawa.** Bukti kode merujuk ke layar kode yang dibuka penguji. | **WAJIB PRINT** lembar contekan & indeks nomor baris (`§5` di bawah) untuk **setiap anggota**! Tanpa indeks baris cetak, sangat rawan kena `−2` karena tidak sempat menunjuk bukti! |
| **6** | Tanya jawab terdiri dari **4 ronde cerdas cermat**. Tiap anggota mendapat **1 kesempatan per ronde** (4 anggota = 16 soal; 5 = 20; 6 = 24). | Setiap anggota pasti menjawab **tepat 4 soal** (1 soal di tiap ronde 1, 2, 3, dan 4). |
| **7** | **Angkat tangan SETELAH soal selesai dibacakan.** Yang tercepat ditunjuk. **1 soal dijawab 1 orang tanpa bantuan.** Jatah ronde itu langsung terpakai. | **Dilarang bisik-bisik / bantu teman!** Dengarkan soal sampai titik terakhir, lalu anggota yang paling menguasai topik itu langsung angkat tangan tercepat. |
| **8** | Jika **30 detik** tidak ada yang angkat tangan → penguji catat **`−5`** ke 1 peserta yang masih punya giliran (sesuai daftar anggota), lalu lanjut. Peserta terpilih punya **35 detik** untuk **menjawab + menunjukkan bukti**. | **Dua timer mematikan:** (a) Jangan biarkan lewat **20 detik** tanpa ada yang angkat tangan; (b) Jawaban + penunjukan bukti WAJIB tuntas dalam **≤ 30 detik**! |
| **9** | Skema pengurangan per soal: **`0`** (benar + bukti kuat), **`−2`** (benar, bukti kurang), **`−4`** (salah/meleset), **`−5`** (tidak jawab / tidak tahu / timeout 30 dtk). | **Target utama: NOL (`0`) dengan bukti eksak!** Menjawab benar tanpa menunjuk baris kode / angka run langsung memotong `−2` poin. |
| **10** | **Nilai Individu = Nilai Submission Final − Total Pengurangan 4 Soal.** | Dengan base **`96`**, kelompok kita punya **margin safety besar (`10 poin` di atas batas `A = 86`)**! Lihat simulasi tabel di `§2`. |
| **11** | Anggota yang **absen** dianggap tidak menjawab 4 soal → **pengurangan `−20` poin**. | Nilai langsung jatuh dari `96 → 76 (AB)`. **Jangan sampai ada satu pun anggota yang absen!** |

---

## 2. Simulasi Nilai Individu Kelompok C-6 (Base Submission `#203` = `96`)

$$\text{Nilai Individu} = 96 - (\Delta_1 + \Delta_2 + \Delta_3 + \Delta_4)$$

| Pola Pengurangan 4 Soal | Total Pengurangan | Nilai Individu C-6 | Huruf Mutu | Evaluasi |
| :--- | :---: | :---: | :---: | :--- |
| `0, 0, 0, 0` *(semua benar + bukti)* | **`0`** | **`96`** | **A** | **Sempurna! Target Utama** |
| `0, 0, 0, −2` *(1 bukti kurang)* | `−2` | **`94`** | **A** | Sangat aman |
| `0, 0, −2, −2` atau `0, 0, 0, −4` | `−4` | **`92`** | **A** | Sangat aman |
| `0, −2, −2, −2` | `−6` | **`90`** | **A** | Aman di A |
| `−2, −2, −2, −2` *(semua benar, lupa bukti)* | `−8` | **`88`** | **A** | Masih A, tapi sayang hilang 8 poin! |
| `0, −2, −4, −4` *(batas maksimal A)* | `−10` | **`86`** | **A** | **Batas terakhir Grade A!** |
| `−2, −2, −4, −4` | `−12` | `84` | AB | Turun ke AB |
| `−4, −4, −4, −4` *(semua salah)* | `−16` | `80` | AB | Turun ke AB |
| `−5, −5, −5, −5` *(tidak jawab / absen)* | `−20` | `76` | AB | Batas bawah AB |

> **Kesimpulan Kunci:** Karena base kita sudah **`96`**, setiap anggota hanya perlu menjaga total pengurangan **≤ 10 poin** untuk mengunci **Grade A (`≥ 86`)**, dan dengan **indeks nomor baris cetak** kita sangat realistis mengejar **`92–96`** per individu!

---

## 3. Strategi Cerdas Cermat 4 Ronde (Aturan Rebutan & Anti-`−5`)

### A. Protokol Rebutan Per Ronde (Siapa Angkat Tangan Kapan?)
1. **Fase 0–5 Detik (Spesialis Langsung Sambar):**
   - Bagi 4 domain keahlian utama tim (lihat [`06_simulasi_dan_pembagian_4_anggota.md`](./06_simulasi_dan_pembagian_4_anggota.md)):
     - **Domain 1 (Alur & Evaluasi):** `solve()`, 7 titik `evaluate_batch`, cache `seen`, rank compression, Moore-Hodgson, seleksi akhir.
     - **Domain 2 (Pengukuran Durasi):** `RATIO_TABLE`, `calibrate_prior`, 3-Tier Cascade, ballast, **Empty-Anchor VM `z_empty`**, Newton & 2× reinversi.
     - **Domain 3 (Optimasi & Search):** `DigitalTwin`/`FastSchedule` $O(n/m)$, Soft-Makespan SA, Two-Phase High-SLA, Hot↔Cold 2-Opt, Combo Acceptance, Plateau Walk, `S=100`.
     - **Domain 4 (Budget, Constraint, Hasil & AI):** 2-Wave tight vs normal (`E`), `eligible_vms`, `0.997·Cmax`, `model_gap > 2.5%`, 9 hidden instances (`#203` vs `#161`), Strategy Card & Deklarasi AI.
   - Begitu soal **selesai dibacakan**, anggota yang memegang domain soal itu (dan jatah rondenya belum terpakai) **langsung angkat tangan di detik 1–3!**
2. **Fase 5–15 Detik (Jika Spesialis Sudah Habis Jatah di Ronde Itu):**
   - Anggota lain yang jatah rondenya masih ada **langsung buka Kamus Kata Kunci Cetak (`§5`)** dalam 3 detik, pastikan tahu baris kode/buktinya, lalu angkat tangan!
3. **Aturan Darurat Detik ke-20 (Anti-Timeout `−5`):**
   - **JANGAN PERNAH biarkan 30 detik berlalu tanpa tangan terangkat!**
   - Jika sampai **detik ke-20** belum ada yang angkat tangan, peserta berikutnya yang jatah rondenya masih kosong **wajib angkat tangan** dan jawab sebaik mungkin berdasarkan catatan cetak:
     - Menjawab benar + bukti parsial = **`−2`** (hemat 3 poin vs `−5`!).
     - Bahkan jika meleset = **`−4`** (masih lebih baik daripada `−5`!).
4. **Dilarang Menunggu Soal Terakhir di Ronde:**
   - Kalau soal awal sudah sangat kamu kuasai, **ambil sekarang** — jangan menunda karena soal terakhir di ronde bisa jauh lebih sulit atau di luar domainmu!

---

## 4. Template Jawaban Kilat **35 Detik** (Anti-`−2`!)

Karena batas waktu hanya **35 detik** untuk **menjawab DAN menunjukkan bukti**, **JANGAN bertele-tele**. Wajib ikuti pola **3 Bagian (`JAWAB → BUKTI → DAMPAK`)**:

```text
[Detik 00–08] JAWABAN LANGSUNG (1 kalimat tegas menjawab inti pertanyaan)
[Detik 08–22] TUNJUK BUKTI KONKRET ke layar penguji:
              → "Buktinya ada di source code baris L___ fungsi `___`, variabel `___`..."
              → ATAU "Di Strategy Card bagian ___, paragraf ___..."
              → ATAU "Di hasil run #203 pada instance H-__, nilainya ___..."
[Detik 22–32] ALASAN / DAMPAK KUANTITATIF (1 kalimat mengapa desain itu dipakai)
```

### Contoh Latihan 35 Detik (Hafalkan Ritmenya!)
- **Soal:** *"Bagaimana solver kalian menghindari bias saat mengukur durasi task?"*
  - *(0–7 dtk — Jawab):* "Kami memakai **Empty-Anchor VM**, yaitu sengaja mengosongkan 1 VM berkapasitas terkecil saat jadwal *probe* pengukuran agar `min_B` selalu identik `0.0`."
  - *(7–20 dtk — Bukti):* "Buktinya di **kode baris `884–893`** dalam fungsi `measure_tier_batch()`, variabel **`z_empty`**, lalu di **baris `900`** seluruh task menghindari `z_empty` sehingga antreannya kosong."
  - *(20–30 dtk — Dampak):* "Karena `min_B ≡ 0` di model maupun oracle asli, bias `DI` `-17%/+24%` hilang total dan error pengukuran `p90` turun dari `15,7%` ke `2,4%` di `P-R-N`."
  - **Total: ~28 detik → Pengurangan `0`!**

---

## 5. Kamus Kilat Cetak: "Dengar Kata Kunci → Tunjuk Baris Ini ke Penguji!"

> **WAJIB DI-PRINT & DIBAWA MASUK RUANGAN!** Cari kata kunci di kolom kiri dalam **3 detik**, langsung arahkan penguji ke baris di kolom tengah agar mendapat pengurangan **`0`**!

| Jika Soal Menyebut Kata Kunci Ini… | Tunjuk Bukti Ini di Layar Penguji | Inti Jawaban 1 Kalimat |
| :--- | :--- | :--- |
| **Pemanggilan `evaluate()` / total FE** | **`L1318`** (`evaluate_batch`) + 7 pemanggil: **`L1343`** (1 FE), **`L955`** (Wave 1/2), **`L1375`** (2 FE), **`L1437`** (5 FE), **`L1548`** (7 FE), **`L1576`** (Stage 4), **`L1601`** (Combo) | Semua evaluasi lewat 1 pintu `evaluate_batch()` (`L1318`) agar terlindungi cache & sisa budget. |
| **FE duplikat / cache** | **`L1295`** (`seen: set[int]`) & **`L1311–L1314`** | Menyimpan `hash((tuple(a), tuple(p)))` di `seen` sehingga 0 FE terbuang untuk solusi kembar. |
| **Kalibrasi awal / `calibration.json` / 0-FE prior** | **`L61–L82`** (`RATIO_TABLE` 20×51) & **`L88–L147`** (`calibrate_prior`, seed `20261204`) | Menghitung posterior log-normal `(mean, var)` dari `est_length` + kuantil publik pada 0 FE tanpa `numpy`. |
| **Surrogate cepat / inkremental / $O(n/m)$** | **`L171–L348`** (`DigitalTwin`) & **`L408–L492`** (`FastSchedule.try_change`) | Hanya hitung ulang 1–2 VM yang berubah + extrema top-3 $O(1)$ (`c_top3/b_top3/b_bot3`, `L373–L379`). |
| **Pengukuran durasi / ballast / 3-tier RAM** | **`L817–L977`** (`measure_tier_batch`), tier **`L834–L848`**, filter mini **`L864`** (`<0.0018`), ballast **`L925`** (`1.85*max_other`) | Mengukur durasi asli lintas `SMALL(500)→MEDIUM(1000)→LARGE/XLARGE(2-PE)` lewat selisih fitness probe. |
| **Empty-Anchor VM / `z_empty` / bias `DI`** | **`L884–L893`** (`z_empty`) & **`L900`** | Mengosongkan 1 VM terkecil saat probe agar `min_B ≡ 0.0` mutlak → hapus bias `-17%/+24%`. |
| **Inversi Newton / snapshot / reinversi 0-FE** | **`L742–L814`** (`_invert_tier`, 5 iterasi **`L798`**, ambang `3.5*quantum` **`L805`**, commit **`L812`**) & **`L969–L975`** (2× reinversi) | 5 langkah Newton terhadap snapshot `mean` tetap + 2 pass reinversi 0-FE setelah `mean_B` akurat. |
| **Efficiency `E` / 10% & 25% FE / 2-Wave** | **`L1287`** (`tight`), **`L1349`** (`fe_10_cap = 0.094*B`), **`L1361`** (`need_wave2`), **`L1375`** (2 SA <10%), **`L1386`** (`fe_25_cap`) | Normal: semua ukur + 5 SA selesai <10% FE; Tight: Wave 1 + 2 SA <10% FE, Wave 2 + 5 SA <25% FE (`E=97.63`). |
| **Moore-Hodgson / urutan intra-VM / SLA** | **`L553–L602`** (`moore_hodgson_queue`), **`L605–L620`** (`apply_moore_hodgson_all`), **`L1525`** (4 margin akhir) | Algoritma eksak $1 \mid\mid \sum U_j$ (urut EDD, buang durasi terpanjang ke ekor bila telat) + ekstensi 2-PE. |
| **Kompresi `prio` / rank integer / payload JSON** | **`L537–L547`** (`queues_to_solution`: `prio[i] = pos`) | Ubah float deadline menjadi integer `0..k-1` per VM; identik 100% di CloudSim, hemat ~40% JSON IPC. |
| **Soft-Makespan SA / `smooth` / suhu `T`** | **`L1113–L1158`** (`run_sa`: `smooth0=5.0`, peluruhan ke 0 di `progress=0.55`, adaptive `T` tiap 256 step) | Smoothing `0.85*M` (`L344–L347`) beri gradien di awal SA, lalu 45% akhir optimasi objektif murni. |
| **Two-Phase High-SLA SA (`2ph_2.8`, `2ph_4.5`)** | **`L1403–L1419`** (`sa_plan`, `tw_hi1=2.8`, `tw_hi2=4.5`, `tw_phi=1.75`) & **`L1430–L1433`** | SA di bobot SLA tinggi lewati barier diskrit deadline, lalu dipoles *makespan* & `DI` di `sla_mult=1.75`. |
| **2-Opt Swap / Deterministic Polish** | **`L1161–L1245`** (`deterministic_twin_polish`: `best_relocate` + Hot↔Cold 2-Opt **`L1196–L1234`**) | Tukar pasangan task antara 4 VM terpanas × 6 VM terdingin untuk memecah *local optimum* relocate tunggal. |
| **Constraint RAM (`eligible_vms`)** | **`L1292`** (`allowed = [problem.eligible_vms(i) ...]`) & dipakai di semua operator | Seluruh konstruksi, probe, SA, swap, dan Stage 4 hanya memilih VM dari `allowed[i]` → 100% feasible. |
| **Cost Cap (`cost_max`) & penalti `0`** | **`L339–L342`** (`c_eff = 0.997 * self.Cmax`), **`L722–L735`** (`min_cost`), **`L1054–L1060`** (pindah VM termurah) | Cushion `0,3%` di bawah `cost_max` + jangkar `min_cost` → terbukti `pen = 0.0000` di stress-test `S-CostCap`. |
| **Hidden VM MIPS Jitter / `model_gap`** | **`L1483–L1485`** (`model_gap > 0.025 → n_rand_frac = 0.45`) & **`L1637`** (matikan Pareto override) | Deteksi otomatis selisih prediksi >2,5%: naikkan eksplorasi oracle 22%→45% & aman di `S-MipsJit`. |
| **Combo Acceptance & Plateau Walk 4-sig-fig** | Combo: **`L1585–L1610`** (`cap=2,4,8`); Plateau: **`L1298–L1305`** (`_update_best`) & **`L1617–L1625`** (`ties`) | Gabung move non-konflik dlm 1–3 FE; saat nilai bulat sama (`fn==f_cur`), tetap maju jika `DigitalTwin` membaik. |
| **Seleksi Akhir Pareto (`beta_k`, `max_trade`)** | **`L1630–L1647`** (`beta_k = 0.26`, `max_trade = 0.0105 * f_star`, syarat `measured >= 35% n`) | Memilih `min(F + 0.26*SLA_hat)` berpagar ketat `dF <= 1.05%` setelah checkpoint `E` terkunci (`50% FE`). |
| **Guard CPU / Wall / `BudgetExhausted` / `stderr`** | **`L57–L58`** (`0.80` / `0.90`), **`L1289–L1290`** (`time_left`), **`L1627`** (`BudgetExhausted`), **`L1649–L1652`** (`sys.stderr`) | Hentikan loop aman sebelum limit, tangkap `BudgetExhausted`, 0 `print` ke `stdout`. |
| **Hasil Server `#203` & Instance Terlemah** | Hasil Run `#203`: **`96/A`** (`Q=98.13, S=100.0, E=97.63, K=82.60`); terkuat `H-G1 (98.55)`, `H-R2 (97.48)`; terlemah `H-R1 (93.81)`, `H-S1 (94.56)`, `H-R3 (94.74)`, `H-S2 (94.94)` | Menang 9/9 hidden atas `#161` (`92/A`); 4 instance `<95` adalah `SDSC`/`SYN-tight` (*heavy-tailed* & task mini `<3.5×quantum`). |
| **Deklarasi AI & Orisinalitas** | Strategy Card §4: **`Memakai AI untuk menghasilkan sebagian kode`** | Jujur & konsisten: AI sebagai partner analisis/kode stdlib; ide fusi, ablasi 6 putaran, stress-test & pemahaman dikuasai tim. |

---

## 6. Checklist Cetak (*Print-Out*) Wajib Sebelum Masuk Ruangan (Tanpa Laptop!)

Cetak **1 set per anggota** (cukup **4–6 lembar A4 bolak-balik**, stabilo warna per domain!):

- [ ] **Lembar 1 (WAJIB PALING ATAS):** Halaman `§4` & `§5` dari dokumen ini (*Template 35 Detik + Kamus Kata Kunci → Baris Kode Eksak*).
- [ ] **Lembar 2:** [`05_cheat_sheet_rumus_dan_parameter.md`](./05_cheat_sheet_rumus_dan_parameter.md) (*Rumus `fitness/Q/S/E/K/CPMK`, konstanta kunci, & 6 jebakan*).
- [ ] **Lembar 3:** [`01_strategy_card_final.md`](./01_strategy_card_final.md) (*Strategy Card Final `#203` + matriks bukti baris*).
- [ ] **Lembar 4:** [`04_analisis_hasil_dan_compare.md`](./04_analisis_hasil_dan_compare.md) (*Tabel 9 hidden instance `#203` vs `#161`, 18 run lokal, ablasi 6 putaran, & 5 stress-test*).
- [ ] **Lembar 5 (Opsional/Bersama):** [`02_bedah_kode_baris_demi_baris.md`](./02_bedah_kode_baris_demi_baris.md) (*Diagram alur & peta 7 titik `evaluate_batch()`*).
- [ ] **Alat tulis + Stabilo:** Tandai baris-baris domainmu sendiri dengan warna mencolok supaya mata langsung ketemu dalam **< 3 detik** saat timer 35 detik berjalan!
- [ ] **Cek Administrasi:** Kode kelompok **`C-6`** sudah masuk di spreadsheet jadwal kelas, **100% anggota hadir 15 menit lebih awal**, dan **laptop ditinggal di tas/luar ruangan** sesuai aturan #5.

---

## 7. Struktur Demo Singkat Pembuka (Total ≤ 4 Menit Sebelum 4 Ronde Dimulai)

Karena total slot hanya **30 menit** dan harus memuat 4 ronde cerdas cermat (~20–24 menit), buat demo pembuka **padat, visual lewat catatan cetak, maksimal 3–4 menit**:
1. **Menit 0–1 (Masalah & Evolusi C-6):** Jelaskan gap estimasi vs aktual dan lompatan skor kelompok `#61 (83) → #66 (85) → #156 (87) → #161 (92) → #203 (96/A)`.
2. **Menit 1–2 (Arsitektur 4 Tahap `MultiTierID-MHSA-C6`):** Prior 0-FE → 2-Wave 3-Tier Cascade + **Empty-Anchor VM (`min_B ≡ 0`)** → 5 Run Digital-Twin (Two-Phase High-SLA + 2-Opt + Moore-Hodgson) → Stage 4 Oracle Polish + Combo Acceptance + Seleksi Akhir Sadar-Rubrik.
3. **Menit 2–3 (Hasil Server `#203` & Ketahanan):** Sorot **`Q=98.13, S=100.0 (27/27), E=97.63, K=82.60`**, sapu bersih 9/9 hidden atas `#161`, dan `5/5 PASS (0 penalti)` di stress-test (`S-CostCap`, `S-MipsJit`, `S-1000-G`).
4. **Menit 3–3.5 (Penutup):** Sampaikan jujur kelemahan di `H-R1/H-R3/H-S1/H-S2` + ide perbaikan `v07`, lalu siap masuk ke **4 Ronde Cerdas Cermat**!
