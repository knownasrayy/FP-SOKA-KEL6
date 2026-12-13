# 06 — Pembagian Peran 4 Anggota, Checklist Kesiapan, & Skrip Simulasi 15 Menit

> **Aturan Emas Ujian Lisan SOKA (`SSOT.md §8C` & `panduan/README.md`):**  
> Dosen boleh menunjuk **anggota mana pun secara acak** untuk menjelaskan bagian mana pun dari kode `#203`. Karena itu, **4/4 anggota wajib paham alur besar keseluruhan**, sementara tiap anggota menjadi **"ahli utama"** pada 1 pilar agar saat presentasi pembuka pembagiannya rapi dan saling melengkapi.

---

## 1. Pembagian Fokus Presentasi (4 Anggota Kelompok C-6)

| Anggota | Pilar Keahlian Utama di `MultiTierID-MHSA-C6` (`v06`) | Baris Kode yang Wajib Dikuasai Detail | Topik Andalan |
| :--- | :--- | :---: | :--- |
| **Anggota 1** *(Rayhan Agnan Kusuma — `5027241102`)* | **Arsitektur End-to-End, Konstruksi & Moore-Hodgson, Kompresi Rank, & Evaluasi Server** | `L537–L736`, `L1279–L1345`, `L1630–L1654` | Fusi Track A + B, `build_initial_starts`, Exact Moore-Hodgson ($1 \mid\mid \sum U_j$), kompresi rank `0..k-1` (-40% JSON), seleksi akhir sadar-rubrik, & hasil `#203` (`96/A`) |
| **Anggota 2** *(Track B — Surrogate & Local Search Lead)* | **Kalibrasi Prior 0-FE, 3-Tier Cascade + Empty-Anchor VM, & Fast `DigitalTwin`** | `L61–L534`, `L742–L977` | `RATIO_TABLE` (`calibration.json`), fisika ballast probe + inversi Newton, penemuan **Empty-Anchor VM (`min_B ≡ 0`)**, 2× reinversi 0-FE, & `FastSchedule` $O(n/m)$ + top-3 extrema $O(1)$ |
| **Anggota 3** *(Track C — Search, Consistency & Guardrails)* | **Soft-Makespan SA, Two-Phase High-SLA SA, 2-Opt Polish, & Oracle Local Search** | `L983–L1245`, `L1396–L1628` | `run_sa` (`smooth` decay), `Hot<->Cold 2-Opt Swap`, **Two-Phase `2.8/4.5 → 1.75`**, Stage 4 Combo Acceptance, Plateau Walk 4 angka penting, & penyebab `S = 100.0` di 27/27 run |
| **Anggota 4** *(Track D — Budget, Constraints, Compare & Strategy Card)* | **2-Wave Checkpoint Budget, Constraint RAM/Cost/Jitter, `Compare`, & Strategy Card** | `L339–L342`, `L1287–L1395`, `L1481–L1558` | 2-Wave tight vs normal (`E = 97.63`), `eligible_vms(i)`, cushion `0.997·Cmax`, auto-guard `model_gap > 2.5%` (`S-MipsJit`), analisis 9 hidden instance & `Compare`, serta Deklarasi AI |

> **Catatan Wajib:** Pembagian di atas hanya untuk pembukaan & koordinasi! Jika dosen bertanya ke Anggota 1 tentang `z_empty` atau ke Anggota 4 tentang `moore_hodgson_queue`, semua anggota tetap harus bisa menjawab inti konsepnya menggunakan [`02_bedah_kode_baris_demi_baris.md`](./02_bedah_kode_baris_demi_baris.md) dan [`05_cheat_sheet_rumus_dan_parameter.md`](./05_cheat_sheet_rumus_dan_parameter.md).

---

## 2. Checklist Kesiapan Ujian Lisan (Wajib 4/4 Anggota Centang)

Gunakan daftar ini saat latihan tim sebelum masuk sesi ujian lisan:

- [ ] **Alur `solve()` (`L1279–L1654`):** Bisa menjelaskan 4 tahap utama secara berurutan tanpa membaca layar.
- [ ] **Peta Pemanggilan Evaluator:** Tahu bahwa `evaluate()` asli hanya ada di **`L1318`** (`evaluate_batch`) dengan cache `seen` (`L1295`), serta tahu 7 titik pemanggilnya (`L1343`, `L955`, `L1375`, `L1437`, `L1548`, `L1576`, `L1601`).
- [ ] **Surrogate vs Aktual:** Bisa menjelaskan mengapa `est_length` meleset, bagaimana `measure_tier_batch` mengukur durasi asli lintas tier RAM, dan kenapa **`z_empty` (`min_B ≡ 0`)** menghapus bias `-17%/+24%`.
- [ ] **Rumus & Rubrik:** Hafal bobot `fitness` (`0.35 M + 0.25 C + 0.10 DI + 0.30 SLA + 3.0 pen`) dan bobot `Nilai` (`0.60 Q + 0.10 S + 0.15 E + 0.15 K`) beserta pemetaan CPMK-1/2/3.
- [ ] **Constraint & Keamanan:** Bisa menjelaskan `eligible_vms(i)`, Exact Moore-Hodgson, cushion `0.997·Cmax`, `model_gap > 2.5%`, `CPU_STOP = 0.80`, `WALL_STOP = 0.90`, dan `BudgetExhausted`.
- [ ] **Analisis Instance Lemah:** Bisa menjelaskan dengan data mengapa `H-R1 (93.81)`, `H-S1 (94.56)`, `H-R3 (94.74)`, dan `H-S2 (94.94)` sedikit lebih rendah dibanding `H-G1 (98.55)` dan `H-R2 (97.48)`.
- [ ] **Konsistensi Strategy Card & Deklarasi AI:** Seluruh anggota memberi jawaban yang 100% selaras dengan [`01_strategy_card_final.md`](./01_strategy_card_final.md) — tidak ada yang membantah atau melebih-lebihkan penggunaan AI.

---

## 3. Skrip Simulasi Latihan Ujian Lisan (15 Menit)

Lakukan 1 kali latihan cepat dengan 1 anggota berperan sebagai "Dosen Penguji" (boleh bergilir):

1. **Menit 0–3 (Pembukaan Tim — 45 detik/orang):**
   - **M1:** Masalah utama & arsitektur 4-tahap `MultiTierID-MHSA-C6` + hasil `#203` (`96/A`, `S=100.0`).
   - **M2:** Bagaimana 3-Tier Cascade + Empty-Anchor VM (`min_B ≡ 0`) mengukur durasi aktual hingga error `< 1%`.
   - **M3:** Optimasi 0-FE (Two-Phase High-SLA SA, Hot↔Cold 2-Opt, Moore-Hodgson) & Stage 4 Oracle Polish.
   - **M4:** Alokasi FE 2-Gelombang (`E = 97.63`), proteksi `cost_max`/`S-MipsJit`, & progres `Compare` `#61 → #161 → #203`.
2. **Menit 3–12 (Tanya-Jawab Acak Ala Generator Soal Dosen — 6 Soal Cepat):**
   - *"Coba buka `v06_multitier_id_mhsa_c6.py` baris `1318` dan `955` — berapa FE yang dipakai di situ dan kenapa ada `seen`?"* → Cek [`02_bedah_kode_baris_demi_baris.md`](./02_bedah_kode_baris_demi_baris.md) §2.
   - *"Kenapa di baris `889` kalian sengaja mengosongkan satu VM `z_empty`? Bukannya itu bikin `DI` jadi jelek?"* → Jelaskan bahwa itu **hanya dipakai di jadwal probe pengukuran**, bukan jadwal final, supaya `min_B ≡ 0.0` mutlak!
   - *"Di `H-S2`, `Q` kalian `99,10` tapi totalnya `94,94`. Kenapa?"* → Cek [`03_bank_soal_jawaban_ujian_lisan.md`](./03_bank_soal_jawaban_ujian_lisan.md) Q20 (`K ≈ 71` akibat konflik deadline SDSC & task mini `< 3.5×quantum`).
   - *"Kalau di hidden instance kecepatan asli VM beda 15% dari spek publik, apa program kalian rusak?"* → Jelaskan **`model_gap > 2.5%`** (`L1483`, `L1637`) + hasil stress-test `S-MipsJit` (`pen=0.0`).
   - *"Di baris `1641` ada `beta_k = 0.26` dan `max_trade = 1.05%`. Dari mana angka itu dan apakah merusak `E`?"* → Cek Q15 & Cheat Sheet jebakan #4.
   - *"Bagian mana yang kalian bikin pakai AI dan bagaimana kalian memvalidasinya?"* → Cek Q25 & Strategy Card §4.
3. **Menit 12–15 (Evaluasi):** Catat pertanyaan yang masih ragu-ragu lalu ulangi jawabannya menggunakan bahasa sendiri sampai lancar dalam `< 30` detik per jawaban!
