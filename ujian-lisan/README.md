# Paket Persiapan Ujian Lisan — `MultiTierID-MHSA-C6` (Kelompok C-6)

> **Kontes:** Final Project SOKA — *Hybrid Task Scheduling 2026* (Departemen Teknologi Informasi ITS)  
> **Submission Final (`★`):** **Submission `#203` — `MultiTierID-MHSA-C6`** (`v06`, kategori `Hybrid`)  
> **Skor Resmi Server (9 Hidden × 3 Seed = 27 Run):** **`96 / 100 (Grade A)`** *(`95.91` mentah · `Q = 98.13` · `S = 100.00` · `E = 97.63` · `K = 82.60` · `CPMK-3 = 98.40`)*  
> **Berkas Kode Final (Salinan Identik di Folder Ini):** [`./v06_multitier_id_mhsa_c6.py`](./v06_multitier_id_mhsa_c6.py) *(byte-for-byte sama dengan [`../submissions/v06_multitier_id_mhsa_c6.py`](../submissions/v06_multitier_id_mhsa_c6.py) · 1.658 baris · 75,6 KB · 100% pure Python stdlib)*

---

## Ringkasan 60 Detik (*Elevator Pitch* untuk Pembukaan Ujian Lisan)

> *"Inti masalah Hybrid Task Scheduling adalah perbedaan tajam antara **estimasi durasi** (yang dipakai surrogate) dan **durasi aktual** (yang hanya diketahui evaluator dengan budget FE terbatas). Di `MultiTierID-MHSA-C6` — gabungan Track A dan Track B Kelompok C-6 — kami tidak sekadar mencari acak, melainkan **mengukur dulu durasi aktual task** secara hemat FE lintas semua tier RAM menggunakan teknik **Empty-Anchor VM (`min_B ≡ 0`)** dan inversi Newton 2-gelombang hingga error median turun dari ~25% menjadi **0,25%–1,06%**. Begitu **Digital Twin** kami akurat, kami menjalankan optimasi 0-FE (5 varian **Simulated Annealing** termasuk **Two-Phase High-SLA SA → Rubric-Φ Polish**, **Hot↔Cold 2-Opt Swap**, dan **Exact Moore-Hodgson** per VM) sebelum checkpoint 10%/25% FE, lalu menutup sisa budget dengan **Oracle Local Search + Combo Acceptance + seleksi akhir sadar-rubrik**. Hasilnya di server resmi: **96/100 (Grade A)**, **Consistency `S = 100,0`** di 27/27 run, dan menang 9/9 hidden instance atas generasi sebelumnya (`#161`, 92/A)."*

---

## Daftar Isi Folder `ujian-lisan/`

| # | Berkas | Kegunaan Saat Ujian Lisan | Prioritas Baca |
| :---: | :--- | :--- | :---: |
| **★** | [`README_KETENTUAN_UJIAN.md`](./README_KETENTUAN_UJIAN.md) | **Ketentuan Resmi 11 Poin + Strategi Cerdas Cermat 4 Ronde**: aturan **tanpa laptop (wajib print)**, timer 30/35 dtk, simulasi nilai base `96`, template jawaban 35 dtk, & **Kamus Kilat 3-Detik "Kata Kunci → Baris Kode"** anti-`−2`! | **WAJIB PRINT!** |
| **01** | [`01_strategy_card_final.md`](./01_strategy_card_final.md) | **Strategy Card Final** (selaras 100% dengan kode `#203`), pemetaan setiap klaim ke nomor baris kode, & panduan menjawab pertanyaan soal **Deklarasi AI**. | **Wajib** |
| **02** | [`02_bedah_kode_baris_demi_baris.md`](./02_bedah_kode_baris_demi_baris.md) | **Peta Bedah Kode `v06` (`L1–L1658`)**: diagram alur `solve()`, daftar **7 titik pemanggil `evaluate_batch()`** beserta jumlah FE eksak, dan fungsi setiap blok kode. | **Wajib** |
| **03** | [`03_bank_soal_jawaban_ujian_lisan.md`](./03_bank_soal_jawaban_ujian_lisan.md) | **25 Pertanyaan & Jawaban Kritis Ala Dosen SOKA** (kode/baris spesifik, budget FE, surrogate vs aktual, rumus, instance lemah `H-R1/H-R3/H-S1/H-S2`, & etika AI). | **Wajib** |
| **04** | [`04_analisis_hasil_dan_compare.md`](./04_analisis_hasil_dan_compare.md) | **Data Resmi Server, Lokal, Stress-Test & `Compare`**: progres `#61 (83) → #66 (85) → #156 (87) → #161 (92) → #203 (96)`, rincian 9 hidden instance, dan 5 skenario ekstrem. | **Penting** |
| **05** | [`05_cheat_sheet_rumus_dan_parameter.md`](./05_cheat_sheet_rumus_dan_parameter.md) | **Contekan Cepat 1 Halaman**: seluruh rumus `fitness`, `Q`, `S`, `E`, `K`, `CPMK`, tabel konstanta kunci `v06` + alasan ilmiahnya, serta jebakan jawaban yang harus dihindari. | **Bawa / Buka** |
| **06** | [`06_simulasi_dan_pembagian_4_anggota.md`](./06_simulasi_dan_pembagian_4_anggota.md) | **Pembagian Peran 4 Anggota, Checklist Kesiapan Lisan, & Skrip Simulasi 15 Menit** agar semua 4 anggota siap ditanya acak oleh dosen. | **Latihan Tim** |
| **07** | [`07_cuplikan_kode_kunci.md`](./07_cuplikan_kode_kunci.md) | **Cuplikan Kode Kunci Verbatim Bernomor Baris (`L53–L1658`)**: blok kode inti lengkap dengan nomor baris asli untuk langsung dibaca saat dosen menunjuk baris tertentu. | **Buka Saat Ujian** |
| **Kode** | [`v06_multitier_id_mhsa_c6.py`](./v06_multitier_id_mhsa_c6.py) | **Salinan Lengkap Kode Final `#203` (`MultiTierID-MHSA-C6`)** identik byte-for-byte (SHA-256 sama) agar seluruh folder `ujian-lisan/` mandiri 100%. | **Kode Utama** |

---

## Cara Belajar Cepat Sebelum Masuk Ruangan (30 Menit)

1. **Menit 0–5:** Hafalkan **Elevator Pitch** di atas dan lihat diagram alur di [`02_bedah_kode_baris_demi_baris.md`](./02_bedah_kode_baris_demi_baris.md).
2. **Menit 5–12:** Kuasai **7 titik pemanggil evaluator** (`L1343`, `L955`, `L1375`, `L1437`, `L1548`, `L1576`, `L1601`) dan **1 titik tunggal `evaluate()`** (`L1318`) — ini pertanyaan favorit generator soal dosen (*"baris X memanggil evaluator, berapa FE yang dipakai?"*).
3. **Menit 12–20:** Baca [`03_bank_soal_jawaban_ujian_lisan.md`](./03_bank_soal_jawaban_ujian_lisan.md), terutama bagian **instance terlemah** (`H-R1: 93.81`, `H-S1: 94.56`, `H-R3: 94.74`, `H-S2: 94.94`) dan **Empty-Anchor VM (`min_B ≡ 0`)**.
4. **Menit 20–25:** Cocokkan [`01_strategy_card_final.md`](./01_strategy_card_final.md) dengan [`05_cheat_sheet_rumus_dan_parameter.md`](./05_cheat_sheet_rumus_dan_parameter.md) agar seluruh angka konsisten 100%.
5. **Menit 25–30:** Lakukan tanya-jawab acak antar-anggota mengikuti skrip di [`06_simulasi_dan_pembagian_4_anggota.md`](./06_simulasi_dan_pembagian_4_anggota.md).

> **Pengingat Aturan Ujian Lisan SOKA (`soal/README.md`):**  
> Dosen mendapatkan pertanyaan yang dibuat otomatis dari **kode (`v06`), trace run (`#203`), dan Strategy Card kelompokmu sendiri**. Memakai AI dengan deklarasi jujur **100% diperbolehkan** — yang menentukan kelulusan adalah **kemampuan menjelaskan setiap bagian kode dan keputusan algoritmiknya secara lisan**.
