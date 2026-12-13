# KARTU JAWABAN — 20 SOAL PALING MUNGKIN

> **Cara dapat skor 3:** (1) jawab intinya 1 kalimat → (2) beri alasan dengan bahasa sederhana → (3) **tunjuk baris kode atau angka hasil**.
> Kalau lupa detail, **tetap jawab intinya**: diam = −5, jawaban kurang tepat masih dapat 1.
> Pengingat: FE = Function Evaluation (1× tanya nilai ke evaluator resmi), SA = Simulated Annealing, VM = Virtual Machine, L123 = baris ke-123.

## I. SOURCE CODE

**1. Di baris mana program bertanya ke evaluator, dan berapa jatah (FE) yang dipakai?**
- Tanya ke evaluator yang asli **hanya di 1 baris: L1318**, di dalam fungsi pembungkus `evaluate_batch` (L1308).
- Aturannya: **1 jadwal yang dikirim = 1 FE**.
- Pembungkus itu dipanggil dari 7 tempat:

| Baris | Untuk apa | FE |
|---|---|---|
| L1343 | Jadwal pertama | 1 |
| L955 | Pengukuran durasi | 1 jadwal dasar + 1 per task yang diukur |
| L1375 | 2 jadwal SA, khusus soal jatah ketat | 2 |
| L1437 | Hasil 5 SA | 5 |
| L1548 | Sapuan akhir | maks 7 |
| L1576 | Perbaikan akhir per putaran | 10/20/28, bisa sampai 96 |
| L1601 | Gabungan langkah (combo) | 1–3 |

**2. Bagaimana supaya jatah FE tidak terbuang?**
- Setiap jadwal yang pernah dikirim dicatat sidik jarinya (hash) di `seen` (L1311–1314). Jadwal kembar tidak dikirim lagi.
- Jumlah kiriman dipotong supaya tidak melebihi sisa jatah (L1317).
- Kalau jatah habis, programnya tidak error karena "jatah habis" ditangkap (L1627), lalu jadwal terbaik tetap dikembalikan.

**3. Apa itu Digital Twin? Kenapa tidak pakai `problem.surrogate()` bawaan?**
- Digital Twin = **kalkulator tiruan evaluator buatan kami sendiri** (L171–534). Bisa dipakai ribuan kali per detik tanpa memakai jatah FE.
- `surrogate()` bawaan memakai perkiraan durasi yang mentah (sering salah) dan selalu menghitung ulang seluruh jadwal.
- Punya kami memakai durasi **hasil ukur**. Kalau hanya 1–2 VM yang berubah, **hanya VM itu yang dihitung ulang** (`try_change`, L408). Data VM tersibuk dan tersepi disimpan (3 teratas dan 3 terbawah), jadi tidak perlu mencari ulang.

**4. Bagaimana tahu durasi asli task, padahal evaluator cuma memberi 1 angka?**
- *Analogi:* menimbang keranjang, lalu keranjang + 1 apel. Selisihnya = berat apel.
- Satu VM dijadikan **VM uji**, dipilih yang paling lambat supaya efeknya besar. VM itu diberi **pemberat** (task-task lain) sampai ≥ 1,85× VM lain (L925), jadi dia pasti yang paling lama selesai.
- Lalu **1 task dipindah ke VM uji** (L950). Kenaikan nilai fitness = efek task itu saja.
- Dari selisih itu, durasi dihitung balik dengan **metode Newton** (tebak → cek → betulkan, 5 kali, L798).
- Hasilnya dipakai **hanya kalau selisihnya cukup jelas**, yaitu ≥ 3,5× langkah pembulatan (L805).

**5. Kenapa ada satu VM dikosongkan (`z_empty`, L884–893)?**
- Rumus ketimpangan beban (DI, Degree of Imbalance) memakai "VM paling sepi". Kalau VM paling sepi berganti-ganti selama pengukuran, hitungan balik jadi melenceng (−17% sampai +24%).
- Dengan satu VM kosong, VM paling sepi **selalu dia** (bebannya 0). Titik nolnya tetap, jadi pengukuran akurat.
- Buktinya: kesalahan terburuk (persentil 90) turun dari 6,62% → 1,44% di soal P-G-N, dan dari 15,69% → 2,41% di P-R-N.
- VM kosong ini **hanya dipakai saat mengukur**, bukan di jadwal akhir.

**6. Kenapa VM uji dibuat 3 tingkat (SMALL → MEDIUM → LARGE/XLARGE)?**
- **(a) Batas RAM:** task yang butuh RAM 4–8 GB tidak boleh masuk VM kecil. Versi sebelumnya (#161) cuma punya 1 VM uji, jadi task besar tidak pernah terukur.
- **(b) Lebih tajam:** VM SMALL paling lambat (500 MIPS, Million Instructions Per Second), jadi selisih nilainya 2× lebih besar dan lebih mudah terbaca.
- **(c) Pemberat lebih akurat:** untuk VM 2 core, pemberatnya memakai task yang **sudah terukur** dan disusun dari yang terpanjang (L935).

**7. Apa itu Moore-Hodgson (MH) dan di mana dipakai?**
- Cara mengurutkan antrean 1 VM supaya **jumlah task telat paling sedikit**.
- Caranya: urutkan menurut deadline terdekat. Kalau ada yang bakal telat, **buang task yang paling lama ke belakang** antrean (L569–573). Satu task panjang dikorbankan supaya beberapa task pendek selamat.
- Dipakai di:
  - jadwal awal (L708–736);
  - perapian (L1237–1242);
  - di dalam langkah SA (L1090–1095);
  - sapuan akhir dengan 4 variasi kelonggaran (L1525).

**8. Apa isi 5 SA di tahap 3 (L1396–1461)?**
- 3 SA biasa, bedanya di seberapa hati-hati terhadap ketidakpastian:
  - `sa_exact` (sedang);
  - `sa_det` (anggap durasi pasti);
  - `sa_rob1` (sangat hati-hati).
- 2 **SA dua fase**: `2ph_2.8` dan `2ph_4.5`. Awalnya bobot deadline dibesarkan 2,8× atau 4,5×, lalu dirapikan dengan bobot 1,75× (L1403–1417).
- Kelima hasilnya dikirim bersamaan: 5 FE di L1437.

## II. STRATEGY CARD (4 isian)

**9. Ide utama algoritma?** Gabungan 4 tahap:
1. tebak durasi dari tabel kalibrasi (tanpa jatah) + kirim 1 jadwal awal;
2. ukur durasi asli dengan VM uji 3 tingkat + 1 VM kosong, dalam 2 gelombang;
3. 5 variasi SA di model tiruan (gratis) + perapian + Moore-Hodgson;
4. sisa jatah dipakai memperbaiki langsung dengan evaluator, lalu pilih jawaban akhir yang seimbang antara nilai dan ketepatan deadline.

**10. Bagaimana memakai jatah FE dan model tiruan?**
- **Patuh titik cek nilai E:** E diukur saat jatah terpakai 10%, 25%, 50%. Jadi jadwal bagus harus sudah dikirim sebelum titik itu.
  - Soal jatah longgar: semua task terukur dengan 3–7% jatah, lalu 5 jadwal SA dikirim sebelum 10%.
  - Soal jatah ketat: ukur maks 9,4% + 2 jadwal SA sebelum 10%, lalu ukur sisanya + 5 jadwal SA sebelum 25%.
- **Model menyaring dulu:** setiap 1 jadwal yang dikirim di tahap 4 adalah yang terbaik dari 3–4 calon yang dinilai model secara gratis (L1560).

**11. Bagaimana menangani deadline (SLA, Service Level Agreement), batas biaya, dan RAM?**
- **RAM:** setiap task hanya boleh ditaruh di VM dari daftar `eligible_vms(i)` (L1292). Jadi semua jadwal pasti sah.
- **Deadline:**
  - Moore-Hodgson di setiap VM;
  - SA dua fase yang sangat peduli deadline;
  - pemilihan akhir Φ = fitness + 0,26 × perkiraan keterlambatan (L1641).
- **Biaya:**
  - ada jadwal "paling murah" sebagai cadangan (L722);
  - model menganggap batas biaya 0,3% lebih rendah sebagai cadangan aman (L340);
  - langkah khusus memindah task dari VM mahal ke VM murah saat biaya mendekati batas (L1054).

**12. Deklarasi pemakaian AI (Artificial Intelligence)?**
- Kategorinya: **"Memakai AI untuk menghasilkan sebagian kode"**.
- AI dipakai sebagai teman analisis dan menulis kode. Desain, percobaan, dan pengecekan dikerjakan tim, dan kami bisa menjelaskan setiap baris.
- Lihat catatan di `README.md` soal nama AI yang dicantumkan.

## III. KONSEP DASAR

**13. Apa beda heuristik, metaheuristik, local search, dan hybrid?** (materi minggu 12)
- **Heuristik:** aturan praktis yang langsung menyusun 1 jadwal, tanpa revisi. Cepat, hasilnya selalu sama. Contoh: Min-Min, MCT (Minimum Completion Time), EDD (Earliest Due Date).
- **Metaheuristik:** mencoba banyak jadwal berulang-ulang, biasanya dengan unsur acak. Contoh: GA (Genetic Algorithm), PSO (Particle Swarm Optimization), SA.
- **Local search:** perbaikan kecil di sekitar 1 jadwal (pindah/tukar task). Bisa terjebak di solusi "lumayan".
- **Hybrid:** gabungan dari yang di atas.
- Di kode kita: jadwal heuristik (L708) → SA (L1113) → perbaikan lokal (tahap 4).

**14. Kenapa SA bisa keluar dari solusi yang "lumayan" (local optimum)?**
- SA kadang **mau menerima perubahan yang lebih jelek**, dengan peluang yang makin kecil kalau makin jelek (L1150).
- Peluang ini dikendalikan "suhu": awalnya 28% langkah jelek diterima, di akhir tinggal 0,15% (L1136).
- *Analogi:* untuk turun ke lembah yang lebih dalam, kadang harus mendaki bukit kecil dulu.

**15. EDD, MCT, LPT itu apa?**
- **EDD** (Earliest Due Date): urutkan dari deadline terdekat.
- **MCT** (Minimum Completion Time): taruh task di VM yang membuatnya paling cepat selesai.
- **LPT** (Longest Processing Time first): task paling panjang ditempatkan dulu, supaya beban lebih rata. **SPT** kebalikannya.
- Kita membuat jadwal awal EDD-MCT, LPT-MCT, SPT-MCT (L632, L708).

**16. Arti M, C, DI, SLA di rumus?**
- **M** (makespan) = kapan task terakhir selesai.
- **C** (cost) = total biaya sewa VM.
- **DI** (Degree of Imbalance) = seberapa timpang beban antar-VM.
- **SLA** (Service Level Agreement) = seberapa banyak dan seberapa lama task terlambat.
- Bobotnya 0,35 / 0,25 / 0,10 / 0,30, ditambah 3× penalti pelanggaran batas.

## IV. HASIL RUN

**17. Kenapa nilai terendah ada di H-R1 (93,81), H-S1 (94,56), H-R3 (94,74), H-S2 (94,94)?**
- Itu soal dari data superkomputer SDSC (San Diego Supercomputer Center) dan data buatan (R). Ukuran task-nya sangat beragam, dan **banyak task kecil**.
- Efek task kecil ke nilai lebih kecil dari langkah pembulatan, jadi tidak bisa diukur: dilewati (L864) atau hasilnya ditolak (L805). Untuk task itu kita masih memakai tebakan awal.
- H-S2: kualitas (Q) 99,10, tapi kepatuhan (K) ≈ 71 karena deadline-nya bentrok dengan target makespan/biaya.
- H-R3 punya 1000 task dengan jatah ketat, jadi waktu hitung habis banyak untuk mengukur dan sisa waktu untuk SA lebih sedikit.

**18. Kenapa konsistensi S = 100?**
- Selisih hasil antar-seed sangat kecil: rata-rata 0,12% (S = 100 kalau ≤ 0,5%).
- Tebakan awal memakai seed tetap (L93).
- Durasi hasil ukur sama di setiap run.
- Perapian akhir (polish) tidak memakai acak, jadi semua seed berakhir di jadwal yang hampir sama.

**19. Kenapa efisiensi E tinggi (97,63; versi sebelumnya 90,62)?**
- E dicek saat jatah terpakai 10%, 25%, 50%.
- Di #203, jadwal hasil ukur + SA **sudah dikirim sebelum titik 10%**: pengukuran gelombang 1 dibatasi 9,4% (L1349), lalu 2 jadwal SA dikirim di L1375.

**20. Kenapa nilai lokal 97 tapi server 96?**
- Selisihnya hanya 0,66 poin (96,57 vs 95,91).
- Server memakai 9 soal **rahasia** (termasuk 3 soal berisi 1000 task) dan lingkungan yang lebih lambat.
- Kode tidak pernah melihat nama soal; semua penyesuaian berdasarkan ukuran soal. Jadi tidak "menghafal" soal latihan (tidak overfit).

**Bonus — "Kalau ada 1 kesempatan lagi, apa yang diperbaiki?"**
- Task kecil yang hasil ukurnya ditolak (L805) tetap kita ketahui batas atasnya. Informasi itu bisa dipakai, daripada kembali ke tebakan awal.
- Mempercepat hitung balik untuk soal 1000 task.
