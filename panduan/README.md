# Panduan Final Project SOKA — SOKA Judge (Hybrid Task Scheduling 2026)

> **Sumber:** [https://soka.it-its.id/#panduan](https://soka.it-its.id/#panduan)  
> **Mata Kuliah:** Strategi Optimasi Komputasi Awan (SOKA) — Departemen Teknologi Informasi ITS  
> **Platform:** SOKA Judge (`https://soka.it-its.id/`)

Tempat mengumpulkan dan menilai algoritma **cloud task scheduling** kelompokmu. Kirim program, judge menjalankannya, dan nilai 1–100 langsung keluar.

---

## Tentang Kelas SOKA

- **Mata kuliah:** Strategi Optimasi Komputasi Awan — Departemen Teknologi Informasi ITS
- **Peserta:**
  - **Kelas A:** 8 kelompok (`A-1` s.d. `A-8`)
  - **Kelas B:** 8 kelompok (`B-1` s.d. `B-8`)
  - **Kelas C:** 8 kelompok (`C-1` s.d. `C-8`)
  - *(Total 24 kelompok)*
- **Tugas:** Membuat algoritma **heuristic**, **metaheuristic**, atau **hybrid** untuk menjadwalkan task ke VM.

Capaian yang dilatih:
- **CPMK-1:** metrik dan batasan penjadwalan (deadline, cost)
- **CPMK-2:** memakai simulator secara efektif
- **CPMK-3:** optimasi dengan heuristic, metaheuristic, dan hybrid

Cerita lengkap soal ada di halaman Soal setelah masuk (lihat juga [`soal/README.md`](../soal/README.md)).

---

## Jadwal Contest

| CONTEST | TEST RUN DIBUKA | GRADED RUN DIBUKA | DITUTUP OTOMATIS | STATUS |
| :--- | :--- | :--- | :--- | :--- |
| **Hybrid Task Scheduling 2026** *(kelas A, B, C)* | 29 Nov 2026 23:32 WIB | 04 Des 2026 00:00 WIB | 11 Des 2026 23:59 WIB | `test run saja` |

> Semua waktu dalam **WIB (UTC+7)**. Sebelum graded run dibuka, kamu sudah boleh login, membaca soal, memakai local judge, dan mengirim **Test run**. Saat ditutup, submission baru otomatis ditolak.

---

## Panduan Langkah demi Langkah

### 1. Masuk
- Username dan kata sandi awal sama-sama **NRP**.
- Setelah masuk pertama kali, kamu langsung diminta mengganti kata sandi (minimal 8 karakter, tidak boleh sama dengan NRP).
- Satu kelompok berbagi **submission**, **leaderboard**, dan **kuota**.

### 2. Baca soal sampai habis
- Halaman **Soal** berisi cerita lengkap, animasi, aturan, cara penilaian, dan sebuah **mini-puzzle**.
- Mainkan puzzle-nya: di situ kamu merasakan sendiri bedanya **surrogate** (tebakan dari estimasi, gratis) dan **evaluator** (data aktual, memakai jatah FE).

### 3. Unduh SOKA Kit dan coba di laptop
- Kit berisi SDK, dua contoh algoritma, **local judge**, dan public instance. Cukup **Python 3.12** dan **numpy**.
  ```bash
  python judge.py run examples/local_search.py --instance instances/P-G-T.json
  ```
- Local judge memberi angka yang sama dengan server untuk public instance, jadi kamu bisa bereksperimen sepuasnya tanpa antre.

### 4. Test run
- Di menu **Submit**, pilih **Test run**: program dijalankan di **1 public instance** (1 random seed), log **stderr** ditampilkan, dan hasilnya **tidak dinilai**.
- Pakai ini untuk memastikan program berjalan di server (maksimal **1 test run per 2 menit** per kelompok).

### 5. Graded run + Strategy card
- Kalau sudah yakin, kirim **Graded run**. Program dijalankan di semua **hidden instance × 3 random seed** dan diverifikasi ulang dengan **CloudSim Plus**.
- Kamu wajib mengisi **Strategy card**:
  - ide algoritma
  - cara memakai evaluation budget
  - cara menangani deadline / cost cap
  - deklarasi penggunaan AI
- Graded run baru bisa dikirim mulai **04 Des 2026 00:00 WIB**.
- Kuota **10 graded per kelompok per hari** (reset pukul 00:00 WIB), dan hanya **1 graded** yang boleh antre sekaligus.

### 6. Baca hasilnya, perbaiki, ulangi
- Halaman submission menunjukkan nilai, rincian per instance, dan capaian per CPMK.
- Cari di instance mana algoritmamu lemah, perbaiki, lalu kirim lagi.
- Tandai submission terbaik sebagai **final (`★`)**. Itulah yang masuk ke rekap nilai.

### 7. Siap ujian lisan
- Setiap anggota bisa ditanya tentang kode, hasil run, dan Strategy card kelompoknya sendiri.
- Pastikan semua anggota paham program yang dikirim.

---

## Bagaimana Nilai Dihitung

- **Quality (60%)**: Seberapa bagus fitness akhir dibanding patokan: random, best heuristic, GA, dan best-known solution.
- **Consistency (10%)**: Hasil tetap bagus di setiap random seed, bukan kebetulan.
- **Efficiency (15%)**: Sudah dapat schedule bagus ketika evaluation budget baru terpakai sedikit.
- **Compliance (15%)**: Sedikit task yang melewati deadline, dan cost cap dipatuhi.

> Algoritma yang paling rumit belum tentu menang. Yang dinilai adalah strategi: memahami masalahnya, memakai evaluation budget dengan cerdas, dan menjaga deadline.

---

## Aturan Penting

- **Bahasa & Lingkungan Eksekusi:**
  - Bahasa **Python**, **satu berkas** (`.py`, maks. **1 MB**, memakai `soka_sdk`).
  - Library yang tersedia hanya **standard library**, **`numpy`**, dan **`scipy`**.
  - **Tidak ada akses internet.**
- **Output & Logging:**
  - Tulis log ke **`stderr`** (`print(..., file=sys.stderr)`).
  - **`stdout`** dipakai untuk komunikasi dengan judge.
- **Batas Waktu:**
  - Ada batas **CPU time** per instance. Kalau habis, schedule terbaik yang sudah dievaluasi yang dipakai.
- **Aturan Top 10 Leaderboard:**
  - Algoritma milik tim yang sedang berada di **top 10 leaderboard (gabungan)** tidak boleh dipakai tim lain.
  - Graded run ditolak otomatis bila nama algoritmanya sama atau kodenya **≥ 60% mirip** dengan submission tim tersebut.
  - **Pengecualian:** tim yang **lebih dulu** memakai algoritma itu (graded run-nya lebih awal) tetap boleh melanjutkan. Jadi temukan pendekatanmu sendiri dan kirim graded lebih awal.
- **Kebijakan AI & Kemiripan Kode:**
  - **AI boleh dipakai, asal dinyatakan** di Strategy card.
  - Kode dibandingkan antar-kelompok dan dengan jawaban chatbot AI.
  - Kode yang tidak bisa kamu jelaskan saat ujian lisan, atau deklarasi yang tidak sesuai, dapat membatalkan nilai submission itu.

---

## Panduan Menu & Fitur Platform SOKA Judge

### 1. Menu `Submit` (`/c/hybrid-2026/submit`)
Form untuk mengirim algoritma scheduling:
- **Source code:** berkas `.py`, maks. `1 MB`, memakai `soka_sdk`.
- **Nama algoritma:** wajib diisi.
- **Kategori:** `Hybrid` (default), `Metaheuristic`, atau `Heuristic`.
- **Mode:**
  - **Test run:** memilih 1 dari 6 public instance (1 random seed, log `stderr` ditampilkan, tidak dinilai):
    - `P-G-N · GoCJ n=600 m=40 (normal)`
    - `P-G-T · GoCJ n=300 m=20 (ketat)`
    - `P-R-N · SYN n=800 m=52 (normal)`
    - `P-R-T · SYN n=500 m=32 (ketat)`
    - `P-S-N · SDSC n=600 m=40 (normal)`
    - `P-S-T · SDSC n=300 m=20 (ketat)`
  - **Graded:** dinilai di semua hidden instance (3 random seed per instance). Dibuka mulai **04 Des 2026 00:00 WIB**.
- **Kuota graded harian:** `10/hari` per kelompok (`0/10` saat belum ada submission).

### 2. Menu `Submissions` (`/c/hybrid-2026/submissions`)
Menampilkan daftar submission kelompok (`#`, `WAKTU`, `ALGORITMA`, `KATEGORI`, `MODE`, `STATUS`, `NILAI`, `FINAL`).
- Tandai salah satu submission graded terbaik sebagai **final (`★`)** sebagai nilai resmi kelompok.

### 3. Menu `Queue` (`/c/hybrid-2026/queue`)
Memantau antrean eksekusi di server (`JALUR`, `STATUS`, `KELOMPOK`, `SUBMISSION`, `MASUK`, `PROGRES`):
- Memiliki dua lane: **`test`** (cepat, rata-rata durasi ~20 s) dan **`graded`** (rata-rata durasi ~120 s).
- Kelompok dilayani bergiliran (**round-robin**); maksimal **1 job graded aktif** per kelompok.

### 4. Menu `Leaderboard` (`/c/hybrid-2026/leaderboard`)
Menampilkan peringkat 24 kelompok (`A-1`–`A-8`, `B-1`–`B-8`, `C-1`–`C-8`) dengan filter tab:
- `Gabungan` (`?cls=`), `Kelas A` (`?cls=A`), `Kelas B` (`?cls=B`), `Kelas C` (`?cls=C`).
- Kolom: `# | KELOMPOK | ALGORITMA | KATEGORI | NILAI | Q | S | E | K | WAKTU SUBMIT`.
- `★` = ditandai final oleh kelompok. Tanpa tanda, dipakai submission bernilai tertinggi.
- Berlaku **Aturan Top 10** di leaderboard gabungan.

### 5. Menu `Compare` (`/c/hybrid-2026/compare`)
- Memilih hingga **5 submission graded** untuk dibandingkan pada instance, seed, dan budget yang sama (digunakan untuk kebutuhan dokumen final project **minggu 15**).

### 6. Menu `Account` (`/account`)
- Menampilkan informasi akun (nama, NRP, kelompok) serta formulir ganti kata sandi (minimal 8 karakter).

---

## Pertanyaan yang Sering Muncul (FAQ)

1. **Lupa kata sandi atau belum punya akun?**  
   Hubungi dosen. Akun dibuat oleh dosen, tidak bisa daftar sendiri.

2. **Berapa lama graded run?**  
   Biasanya beberapa menit, tergantung panjang antrean dan seberapa lama algoritmamu berjalan. Posisi antrean dan perkiraan waktunya terlihat di menu **Queue**.

3. **Kenapa nilai di server berbeda dengan di laptop?**  
   Local judge memakai public instance, sedangkan graded run memakai hidden instance yang berbeda (dan 3 seed). Algoritma yang terlalu disetel untuk public instance biasanya turun di hidden instance.

4. **Submission mana yang dinilai?**  
   Yang kamu tandai final (`★`). Kalau tidak ada yang ditandai, dipakai graded run dengan nilai tertinggi.

5. **Bolehkah memakai algoritma dari paper atau tugas sebelumnya?**  
   Boleh, tetapi biasanya perlu diadaptasi: soal ini punya deadline, cost cap, dan evaluation budget. Menyalin algoritma apa adanya sering kalah dari heuristic sederhana yang memahami soalnya.

---

## Tautan & Sumber Daya Unduhan

### Paket Utama (SDK, Contoh, Local Judge, Public Instances)
- **SOKA Kit:** [https://soka.it-its.id/downloads/soka-kit.zip](https://soka.it-its.id/downloads/soka-kit.zip)

### Public Instances (JSON)
- `P-G-N.json`: [https://soka.it-its.id/downloads/instances/P-G-N.json](https://soka.it-its.id/downloads/instances/P-G-N.json)
- `P-G-T.json`: [https://soka.it-its.id/downloads/instances/P-G-T.json](https://soka.it-its.id/downloads/instances/P-G-T.json)
- `P-R-N.json`: [https://soka.it-its.id/downloads/instances/P-R-N.json](https://soka.it-its.id/downloads/instances/P-R-N.json)
- `P-R-T.json`: [https://soka.it-its.id/downloads/instances/P-R-T.json](https://soka.it-its.id/downloads/instances/P-R-T.json)
- `P-S-N.json`: [https://soka.it-its.id/downloads/instances/P-S-N.json](https://soka.it-its.id/downloads/instances/P-S-N.json)
- `P-S-T.json`: [https://soka.it-its.id/downloads/instances/P-S-T.json](https://soka.it-its.id/downloads/instances/P-S-T.json)

### Tautan Situs
- **Panduan:** [https://soka.it-its.id/#panduan](https://soka.it-its.id/#panduan)
- **Soal & Submit:** [https://soka.it-its.id/c/hybrid-2026](https://soka.it-its.id/c/hybrid-2026)
- **Departemen Teknologi Informasi ITS:** [https://www.its.ac.id/it/](https://www.its.ac.id/it/)

> **SOKA Judge** — Online judge mata kuliah Strategi Optimasi Komputasi Awan, Departemen Teknologi Informasi, Institut Teknologi Sepuluh Nopember. Algoritma dinilai otomatis di simulator cluster DPTSI dan diverifikasi dengan CloudSim Plus.
