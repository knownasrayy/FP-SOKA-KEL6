# Soal Final Project SOKA — Hybrid Task Scheduling 2026

> **Sumber:** [https://soka.it-its.id/c/hybrid-2026](https://soka.it-its.id/c/hybrid-2026)  
> **Contest:** `Hybrid Task Scheduling 2026` · **SOKA Judge**  
> **Jadwal:**
> - **Test run dibuka:** 29 Nov 2026 23:32 WIB
> - **Graded run dibuka:** 04 Des 2026 00:00 WIB
> - **Ditutup otomatis:** 11 Des 2026 23:59 WIB

---

## Cerita: Pekan Akhir Semester di Data Center DPTSI ITS

Kamu dan kelompokmu sedang magang di **DPTSI ITS** (Direktorat Pengembangan Teknologi dan Sistem Informasi), unit yang mengelola **private cloud** kampus. Menjelang akhir semester, **Departemen Teknologi Informasi** mengirim ratusan **job** ke cluster DPTSI pada waktu yang **bersamaan**: `autograder` tugas pemrograman, `training model` riset dosen, `rendering video` perkuliahan, sampai `simulasi TA` (simulasi tugas akhir mahasiswa). Setiap job kita sebut satu **task**. Ada yang selesai dalam hitungan detik, ada juga yang butuh berjam-jam.

> **Alur Job (Diagram 1):** Job dari Departemen Teknologi Informasi (`autograder`, `training model`, `rendering video`, `simulasi TA`) mengalir secara bersamaan ke `antrean job` cluster DPTSI.

DPTSI menyediakan beberapa jenis **virtual machine (VM)**:
- **SMALL**: tarif paling murah, tetapi paling lambat.
- **MEDIUM**: dua kali lebih cepat, tarifnya sedikit lebih mahal.
- **LARGE** dan **XLARGE**: punya **2 core**, jadi bisa menjalankan dua task sekaligus. XLARGE paling cepat, tetapi tarifnya paling mahal.

Tarif VM ditagihkan DPTSI ke departemen (**chargeback**). Setiap VM menjalankan task **satu per satu sesuai antrean** (VM 2 core: dua antrean berjalan bersamaan). Task yang sudah mulai tidak bisa dihentikan di tengah jalan (**non-preemptive**).

### Perbandingan Tipe VM *(dari ilustrasi interaktif)*

Task berukuran sama dijalankan di setiap VM. Selama **SMALL** menyelesaikan 1 task, berikut perbandingan jumlah task yang selesai di VM lain dan tagihannya per siklus:

| Tipe VM | Core | Kecepatan | Task Selesai per Siklus | Tagihan per Siklus |
| :--- | :---: | :---: | :---: | :---: |
| **SMALL** | 1 core | 1× cepat | 1 task | 0.80 |
| **MEDIUM** | 1 core | 2× cepat | 2 task | 2.00 |
| **LARGE** | 2 core | 2× cepat | 4 task *(2 antrean paralel)* | 9.60 |
| **XLARGE** | 2 core | 4× cepat | 8 task *(2 antrean paralel)* | 24.00 |

### Tugasmu: Membuat Schedule

Untuk setiap task, tentukan dua hal:
- **Dijalankan di VM mana?** (`assign`)
- **Urutan ke berapa di antrean VM itu?** (`prio`)

### Kepala DPTSI Menilai Schedule-mu dari Empat Hal

- ⏱️ **Makespan** — **35%**: Waktu sampai task **terakhir** selesai. Makin singkat makin baik.
- 💰 **Cost** — **25%**: Total tagihan pemakaian VM yang harus dibayar departemen.
- ⚖️ **Load balance** — **10%**: Jangan sampai satu VM kewalahan sementara VM lain menganggur.
- 🤝 **SLA** — **30%**: Setiap task punya **deadline**, misalnya nilai autograder harus keluar sebelum batas input nilai. Makin sedikit task yang terlambat, dan makin kecil keterlambatannya, makin baik.

Keempatnya digabung menjadi satu angka **fitness**: **makin kecil, makin bagus**. Di beberapa instance, departemen juga memberi **cost cap** (batas anggaran). Melewatinya dikenai **penalty** yang menambah fitness.

### Masalahnya: Durasi Task Tidak Diketahui Pasti

Saat mengirim job, dosen dan mahasiswa hanya mengisi **estimasi** durasinya (seperti **requested walltime** di HPC), dan estimasi itu sering meleset. Kebanyakan orang melebih-lebihkan, apalagi untuk job yang ternyata pendek. Durasi **aktual** hanya diketahui oleh **evaluator** milik DPTSI, yaitu simulator (**digital twin**) cluster.

> **Contoh Perbandingan Estimasi vs Durasi Aktual (Diagram 3):**
> *(garis putus-putus = estimasi pengirim job · batang = durasi aktual yang hanya diketahui evaluator)*
> 1. `autograder`: estimasi **4.4× kelamaan** *(aktual jauh lebih cepat dari estimasi)*
> 2. `training model`: **aktual 1.3× lebih lama!** *(melebihi estimasi)*
> 3. `rendering video`: estimasi **2.4× kelamaan**
> 4. `simulasi TA`: estimasi **1.0× kelamaan**
> 5. `autograder`: estimasi **5.0× kelamaan**
> 6. `rendering video`: **aktual 1.5× lebih lama!** *(melebihi estimasi)*

Kamu boleh mengirim schedule ke evaluator, dan ia menjawab fitness yang **sesungguhnya**. Tetapi setiap evaluasi menghabiskan **1 FE** (**function evaluation**) dari **evaluation budget**-mu, dan budget itu **terbatas**. Contohnya, untuk 300 task kamu hanya punya **1.500 FE** (tier **tight**) atau **6.000 FE** (tier **normal**).

Kamu juga punya **surrogate** sendiri (`problem.surrogate`): fungsi yang menghitung fitness dari estimasi. Surrogate **gratis** dipakai sepuasnya, tetapi hasilnya hanya perkiraan.

### Referensi Mini-Puzzle Interaktif (di Halaman Soal)

Di halaman soal terdapat simulasi mini-puzzle untuk merasakan langsung perbedaan surrogate (estimasi) vs evaluator (aktual):
- **Aturan mainan:** klik task untuk memindahkannya antara VM **SMALL** dan **MEDIUM** (urutan di tiap VM = EDD).
- **Fitness mainan:** `makespan + 5 × task terlambat`.
- **Budget puzzle:** `5 FE`.
- **Daftar task awal:**
  - `T1`: `autograder` · estimasi `4` · deadline `4` → `SMALL`
  - `T2`: `training model` · estimasi `10` · deadline `16` → `MEDIUM`
  - `T3`: `rendering video` · estimasi `6` · deadline `7` → `SMALL`
  - `T4`: `simulasi TA` · estimasi `8` · deadline `12` → `MEDIUM`
  - `T5`: `autograder` · estimasi `3` · deadline `3` → `SMALL`
  - `T6`: `rendering video` · estimasi `5` · deadline `13` → `MEDIUM`
- **Status awal menurut surrogate (estimasi):** `makespan 13.0 · terlambat 2 · fitness 23.0`.

💡 **Inti tantangannya:** gunakan evaluation budget dengan cerdas. Algoritma yang rumit tetapi boros FE belum tentu menang melawan ide sederhana yang terarah. Contohnya: mulai dari heuristik yang bagus, saring banyak kandidat dengan surrogate, lalu hanya kandidat terbaik yang dikirim ke evaluator.

---

## Capaian Pembelajaran (CPMK) yang Dilatih

Tantangan ini melatih tiga CPMK mata kuliah. Di contest ini bobot terbesar ada di **CPMK-3**, yaitu kemampuan mengoptimasi schedule dengan metode heuristik, metaheuristik, dan hybrid.

| KODE | DESKRIPSI CPMK | DALAM CERITA INI ARTINYA… | DIUKUR DARI | BOBOT DI CONTEST |
| :--- | :--- | :--- | :--- | :---: |
| **CPMK-1** | Mahasiswa mampu mendefinisikan metrik optimasi dan batasan untuk penjadwalan tugas komputasi awan<br>*(Students are able to define optimization and constraints metrics for cloud task scheduling)* | Schedule-mu memenuhi SLA ke Departemen Teknologi Informasi: sedikit task yang melewati deadline, tidak melewati cost cap, dan setiap task ditaruh di VM yang RAM-nya cukup. | **Compliance (K)**<br>Violation (`SLA + penalty`) dibanding anchor: schedule paling patuh yang diketahui → 100, best heuristic → 50, random → 0. | **15%** |
| **CPMK-2** | Mahasiswa mampu menggunakan simulator untuk melakukan simulasi algoritma optimasi pada komputasi awan<br>*(Students are able to use a simulator to simulate optimization algorithms in cloud computing)* | Kamu memakai evaluator (simulator digital twin cluster DPTSI) dan evaluation budget dengan cerdas: sudah mendapat schedule bagus ketika FE baru terpakai sedikit. Hasil Graded diverifikasi ulang dengan **CloudSim Plus**. | **Efficiency (E)**<br>Rata-rata Quality schedule terbaikmu saat evaluation budget terpakai 10%, 25%, dan 50%. | **15%** |
| **CPMK-3** | Mahasiswa mampu melakukan optimasi penjadwalan tugas pada komputasi awan dengan menggunakan metode heuristik, metaheuristik, dan hibrid<br>*(Students are able to optimize task scheduling in cloud computing using heuristic, metaheuristic, and hybrid methods)* | Algoritmamu (heuristic, metaheuristic, atau hybrid) menghasilkan schedule dengan fitness bagus untuk cluster DPTSI, dan tetap bagus di setiap random seed, bukan cuma kebetulan. | **Quality (Q) + Consistency (S)**<br>Q: fitness akhir dibanding anchor (random 10, best heuristic 50, GA 80, BKS 100). S: seberapa mirip hasil antar-seed. | **70%** |

> Bobot mata kuliah secara keseluruhan: **CPMK-1 20%**, **CPMK-2 35%**, **CPMK-3 45%**. CPMK-1 dan CPMK-2 juga dinilai lewat laporan, demo, dan ujian.

---

## Bagaimana Nilaimu Dihitung

Programmu dijalankan pada **9 hidden instance**, masing-masing **3 kali** dengan **random seed** yang berbeda. Hasilnya dibandingkan dengan empat **anchor** yang sudah disiapkan dosen:
- 🎲 Setara schedule **random** → **≈ 10**
- 📏 Setara **best heuristic** (Max-Min + urutan EDD) → **50**
- 🧬 Setara **Genetic Algorithm (GA)** standar dengan budget yang sama → **80**
- 🏆 Menyamai **best known solution (BKS)** dari dosen → **100**

Nilai di antara anchor dihitung secara proporsional (**interpolasi linear**). Nilai akhirmu gabungan empat komponen:
- **Quality, Q (60%)**: seberapa bagus fitness schedule akhirmu dibanding anchor. → **CPMK-3**
- **Consistency, S (10%)**: hasilmu tetap bagus di setiap random seed, bukan cuma kebetulan. → **CPMK-3**
- **Efficiency, E (15%)**: seberapa bagus hasilmu saat evaluation budget baru terpakai 10%, 25%, dan 50%. → **CPMK-2**
- **Compliance, K (15%)**: seberapa baik schedule-mu memenuhi deadline dan cost cap. Setara best heuristic = 50, setara schedule paling patuh yang diketahui = 100. → **CPMK-1**

> **Tips:** anchor untuk public instance ditampilkan di tabel bawah, jadi kamu bisa mengukur diri sebelum submit Graded.

---

## Kebijakan Penggunaan AI

Kamu **boleh** memakai AI (ChatGPT, Gemini, Copilot, dll.) untuk memahami konsep, mencari bug, atau membantu menulis sebagian kode, **asal dinyatakan dengan jujur**. Yang dinilai adalah pemahamanmu, bukan siapa yang mengetik.

- **Strategy card wajib** untuk setiap Graded run: ide algoritma, cara memakai evaluation budget dan surrogate, cara menangani deadline/cost cap/RAM, serta **deklarasi AI** (tidak memakai / konsep / debug / menulis kode).
- **Ujian lisan.** Dosen mendapat pertanyaan yang dibuat otomatis dari **kode, trace run, dan Strategy card kelompokmu sendiri**, misalnya *"baris 41 memanggil evaluator, berapa FE yang dipakai?"* atau *"kenapa Quality-mu terendah di instance SDSC tight?"*. Setiap anggota kelompok bisa ditanya.
- **Pemeriksa kemiripan.** Kode dibandingkan antar-kelompok dan dengan jawaban yang dosen minta dari beberapa chatbot AI memakai teks soal ini. Mengganti nama variabel atau menambah komentar tidak mengubah hasilnya.
- **Konsekuensi.** Memakai AI dan menyatakannya: tidak apa-apa. Kode yang tidak bisa kamu jelaskan saat ujian lisan, atau deklarasi yang tidak sesuai, dapat membuat nilai submission itu dibatalkan.

> **Tips:** jawaban AI "tinggal tempel" biasanya menghabiskan evaluation budget untuk GA/PSO besar dan mengabaikan selisih estimasi vs aktual. Coba lagi mini-puzzle di atas: strategi yang bagus lahir dari memahami kapan surrogate bisa dipercaya.

---

## Quick Start (5 Langkah)

1. Unduh [soka-kit.zip](https://soka.it-its.id/downloads/soka-kit.zip). Isinya SDK, contoh program, local judge, dan public instance.
2. Tulis program Python yang memakai `soka_sdk`. Mulailah dari contoh `examples/local_search.py`.
3. Uji di laptop:
   ```bash
   python judge.py run program.py --instance instances/P-G-T.json
   ```
4. Di halaman [Submit](https://soka.it-its.id/c/hybrid-2026/submit), pilih **Test run** untuk mencoba di server (log ditampilkan).
5. Kalau sudah yakin, kirim sebagai **Graded**, lalu tandai submission terbaikmu sebagai **final**.

### Aturan
- Satu berkas `.py` per submission. Tulis log ke stderr (`print(..., file=sys.stderr)`), bukan ke stdout.
- Setiap schedule yang dikirim ke evaluator menghabiskan 1 FE, termasuk schedule yang sama dikirim dua kali.
- Kalau CPU time limit atau evaluation budget habis, schedule terbaik yang pernah kamu evaluasi yang dipakai.
- Kuota: **10 submission Graded per hari per kelompok**, satu yang berjalan dalam satu waktu. **Test run maksimal 1 per 2 menit**.
- Nilai kelompok = submission yang ditandai **final**. Kalau tidak ada yang ditandai, dipakai nilai tertinggi.

---

## Public Instance (untuk Latihan, Boleh Diunduh)

| KODE | DATASET | TASK | VM | EVALUATION BUDGET | CPU TIME LIMIT | 🎲 RANDOM (10) | 📏 HEURISTIC (50) | 🧬 GA (80) | 🏆 BKS (100) | UNDUH |
| :--- | :--- | :---: | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **P-G-N** | GoCJ (pola job ala Google) | 600 | 40 | 12,000 FE (normal) | 25 s | 2.917 | 1.299 | 1.168 | 1.095 | [P-G-N.json](https://soka.it-its.id/downloads/instances/P-G-N.json) |
| **P-G-T** | GoCJ (pola job ala Google) | 300 | 20 | 1,500 FE (tight) | 15 s | 2.704 | 1.258 | 1.159 | 1.069 | [P-G-T.json](https://soka.it-its.id/downloads/instances/P-G-T.json) |
| **P-R-N** | Synthetic | 800 | 52 | 16,000 FE (normal) | 40 s | 1.741 | 1.087 | 0.962 | 0.881 | [P-R-N.json](https://soka.it-its.id/downloads/instances/P-R-N.json) |
| **P-R-T** | Synthetic | 500 | 32 | 2,500 FE (tight) | 25 s | 4.212 | 1.471 | 1.443 | 1.403 | [P-R-T.json](https://soka.it-its.id/downloads/instances/P-R-T.json) |
| **P-S-N** | SDSC (log superkomputer nyata) | 600 | 40 | 12,000 FE (normal) | 25 s | 4.306 | 1.625 | 1.520 | 1.431 | [P-S-N.json](https://soka.it-its.id/downloads/instances/P-S-N.json) |
| **P-S-T** | SDSC (log superkomputer nyata) | 300 | 20 | 1,500 FE (tight) | 15 s | 3.649 | 1.549 | 1.523 | 1.429 | [P-S-T.json](https://soka.it-its.id/downloads/instances/P-S-T.json) |

> Angka anchor adalah **fitness** (makin kecil makin bagus). Contoh: kalau fitness programmu di `P-G-T` sama dengan kolom 🧬, Quality-mu di instance itu bernilai `80`.

---

## Hidden Instance (untuk Penilaian)

Mirip public instance, tetapi dengan data yang belum pernah kamu lihat.

| KODE | DATASET | TASK | VM | EVALUATION BUDGET |
| :--- | :--- | :---: | :---: | :--- |
| **H-G1** | GoCJ (pola job ala Google) | 300 | 20 | 1,500 FE (tight) |
| **H-G2** | GoCJ (pola job ala Google) | 600 | 40 | 12,000 FE (normal) |
| **H-G3** | GoCJ (pola job ala Google) | 1000 | 64 | 20,000 FE (normal) |
| **H-R1** | Synthetic | 500 | 32 | 2,500 FE (tight) |
| **H-R2** | Synthetic | 800 | 52 | 16,000 FE (normal) |
| **H-R3** | Synthetic | 1000 | 64 | 5,000 FE (tight) |
| **H-S1** | SDSC (log superkomputer nyata) | 300 | 20 | 6,000 FE (normal) |
| **H-S2** | SDSC (log superkomputer nyata) | 600 | 40 | 3,000 FE (tight) |
| **H-S3** | SDSC (log superkomputer nyata) | 1000 | 64 | 20,000 FE (normal) |

---

## Detail Teknis (Rumus Lengkap)

```text
fitness = 0.35·M/M_LB + 0.25·C/C_LB + 0.1·DI + 0.3·SLA + 3.0·penalty
M       = makespan (waktu task terakhir selesai)     M_LB, C_LB = konstanta normalisasi di berkas instance
C       = Σ execution time × tarif VM                 DI = degree of imbalance = (beban VM terberat − teringan) / rata-rata
SLA     = rata-rata tardiness / M_LB + porsi task yang terlambat (> deadline + 0,05 s)
penalty = (cost − cost cap) / cost cap, bila melewati cost cap
```

- Kirim `assign[i]` (indeks VM untuk task `i`) dan `prio[i]` (prioritas; angka kecil dijalankan lebih dulu di VM itu).
- Beberapa instance punya constraint memori: task hanya boleh di VM yang RAM-nya cukup (`problem.eligible_vms(i)`).
- Fitness dari evaluator dibulatkan 4 angka penting. Hasil Graded diverifikasi ulang dengan **CloudSim Plus**.
- `Nilai = 0,60·Q + 0,10·S + 0,15·E + 0,15·K`. Consistency diukur dari koefisien variasi fitness antar-seed (`≤ 0,5% → 100`, `≥ 5% → 0`).
- Compliance memakai `violation = SLA + 3.0·penalty`, dibanding tiga anchor: paling patuh yang diketahui → `100`, best heuristic → `50`, random → `0`.
