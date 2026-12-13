# cheatsheet-print/ — Yang Perlu Di-print untuk Ujian Lisan

## Yang di-print (urut prioritas)

| # | File | Isi | Halaman A4 (perkiraan) |
|---|---|---|---|
| 1 | **`CHEATSHEET_PRINT.pdf`** (langsung print) atau `CHEATSHEET_PRINT.html` | Gabungan file 0–4 di bawah, layout padat 2 kolom, huruf 7,8pt, margin 6 mm | **8 halaman** (4 lembar bolak-balik) |
| 1-0 | `0_singkatan_dan_istilah.md` | **Daftar singkatan + kepanjangan + arti sederhana**, ditambah 12 penjelasan berlapis (inti → lebih jelas → analogi) untuk kalau dosen minta "jelaskan lagi" | (di dalam HTML) |
| 1-0b | `0b_alur_algoritma_step_by_step.md` | **Cara kerja algoritma final langkah demi langkah** (Langkah 0–9): apa yang terjadi pada task di tiap langkah, berapa FE, contoh angka soal biasa vs ketat | (di dalam HTML) |
| 1a | `1_cheatsheet_utama.md` | Pitch, jawaban 2 pertanyaan umum, alur solve + FE, rumus, angka penting + baris | (di dalam HTML) |
| 1b | `2_kartu_jawaban_20_soal.md` | 20 soal paling mungkin (kode, strategy card, konsep, hasil), jawaban + bukti baris | (di dalam HTML) |
| 1c | `3_konsep_materi_dosen_dan_hasil.md` | Materi minggu 12 & 15 dikaitkan ke kode, tabel hasil #203 | (di dalam HTML) |
| 1d | `4_peta_kode_ringkas.md` | **Pengganti ringkas dokumen 07**: setiap fungsi/blok berisi rentang baris, pertanyaan yang dijawab, dan baris penting + penjelasan | (di dalam HTML) |
| 2 (opsional) | `../07_cuplikan_kode_kunci.md` | Cuplikan kode asli lengkap (989 baris, sudah dicek cocok). Tidak wajib, karena sudah diringkas di file 4 | ±25 |

**Cara print:** print `CHEATSHEET_PRINT.pdf` apa adanya (A4, skala 100% / "Actual size", jangan "Fit to page"). Kalau print dari HTML: Ctrl+P → A4 → Margins "Default" → centang "Background graphics".
Untuk membuat ulang setelah mengedit file .md: `bash build.sh`.

> Sebaiknya bawa juga laptop yang membuka `v06_multitier_id_mhsa_c6.py` (atau print kode lengkap), karena skor 3 butuh "nunjukin di source code".

---

## Hasil crosscheck folder `ujian-lisan/` (13 Des 2026)

**Yang LOLOS cek:**
- `ujian-lisan/v06_multitier_id_mhsa_c6.py` **identik** dengan `submissions/v06_multitier_id_mhsa_c6.py` (SHA-256 sama, 1658 baris).
- Semua 7 titik pemanggil `evaluate_batch` dan 1 titik `evaluate()` (L1318) di README/02/03 **benar**.
- Nomor baris konstanta di 01/02/03/05 (`L57–58`, `L340`, `L805`, `L864`, `L889`, `L925`, `L1287`, `L1349`, `L1361`, `L1403–1417`, `L1483–1485`, `L1525`, `L1560`, `L1637`, `L1640–1641`, `L1654`) **sesuai kode**.
- Cuplikan di `07_cuplikan_kode_kunci.md`: **989/989 baris cocok** (dicek dengan skrip).
- Rumus fitness, Q/S/E/K, dan checkpoint 10/25/50% **sesuai** `soka-kit/soka/scoring.py` dan `instance.py`.
- Teks Strategy Card di `01_strategy_card_final.md` **isinya sama** dengan `submissions/v06_..._strategy.md`. Ada sedikit tambahan detail di 01 (misalnya "20x51", "maks 84", ukuran batch per tier), tapi tidak ada yang bertentangan.

**Yang perlu DILURUSKAN (kecil, tapi bisa jadi jebakan):**
1. **Komentar kode L1515 menulis "8 FE"**, padahal final sweep maksimal **7 kandidat** (4 margin MH + 2 polish + 1 two-phase). Dokumen sudah benar menulis 7. Kalau ditanya, jawab: "kandidatnya maksimal 7; angka 8 itu syarat `evaluate.remaining >= 8` (L1520)".
2. **Q16 di 03: "pengukuran 100% deterministik".** Ini kurang tepat. Durasi hasil ukurnya konsisten, tetapi jadwal dasarnya berasal dari SA (pakai `rng`, lama run berbasis CPU time), jadi tidak bit-identik. Jawaban aman: "**hasilnya sangat konsisten** (CV 0,12%), bukan 100% deterministik."
3. **Klaim "tanpa mengorbankan Q" di seleksi Pareto.** Kode memang boleh menukar sampai **1,05% F*** (L1640) demi SLA. Jawaban jujur: "Q bisa turun sedikit (maks 1,05% fitness), dibayar dengan K yang naik; E tidak terpengaruh karena checkpoint-nya sudah lewat."
4. **"Payload JSON −40%" dan "bit-for-bit".** SDK mengubah `prio` jadi float (`0.0, 1.0, …`, lihat `soka_sdk._norm`). Urutan antreannya memang identik. Angka 40% tidak saya ukur ulang, jadi sebut saja "payload jauh lebih kecil" kalau tidak yakin.
5. **Deklarasi AI hanya menyebut "Google Antigravity / Gemini".** Kode Track B yang jadi fondasi #203 (MeasuredSA-LS #161, track_b_v2/v3) dikerjakan dengan bantuan **Claude (Claude Code)**. Aturan `soal/README.md` L126: deklarasi yang tidak sesuai bisa membatalkan nilai. **Sepakati dengan tim sebelum ujian**: kalau ditanya, sebutkan juga Claude untuk bagian Track B. Kategorinya ("sebagian kode") tetap benar.
6. **Docstring L3 hanya menyebut nama M1.** Anggota 2 ditulis "(Track B)" tanpa nama. Tidak masalah untuk nilai, cukup tahu saja.
7. **File materi:** yang ada `minggu12.html` dan **`minggu15.html`**. Tidak ada `minggu13.html`. Isi minggu 12 menyebut tugas minggu 13–14 (demo hybrid), dan minggu 15 berisi pengayaan "heuristik vs metaheuristik vs ML di industri". Keduanya sudah dirangkum di file 3.
8. Strategy Card yang **dilihat dosen adalah versi yang diisi di form judge #203**. Pastikan teksnya sama dengan `01_strategy_card_final.md` (cek di halaman submission).

**Catatan untuk Anggota 2 (kamu):** bagian yang berasal dari Track B-mu adalah fondasi #203:
- ide ukur durasi dengan ballast probe + inversi;
- SA dengan soft-makespan (`smooth`);
- local search dengan batch FE dan cache.

Di dokumen 06 kamu dipetakan sebagai ahli L61–534 (kalibrasi + DigitalTwin) dan L742–977 (pengukuran). Kuasai kartu soal no. 3–6.
