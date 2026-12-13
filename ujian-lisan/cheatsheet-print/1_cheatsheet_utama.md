# CHEATSHEET UJIAN LISAN — Kelompok C-6 · `MultiTierID-MHSA-C6` · Submission #203 · Nilai 96 (A)

**Arti nama (kemungkinan besar):** MultiTier IDentification + Moore-Hodgson + Simulated Annealing, Kelompok C-6. Singkatnya: "mengukur durasi di beberapa tingkat VM, lalu mengatur jadwal dengan Moore-Hodgson dan Simulated Annealing".
*Kepanjangan "MHSA" tidak tertulis di kode maupun dokumen. Konfirmasikan ke Anggota 1 (pembuat nama).*

**Skor resmi #203:** Nilai **96 (A)** (angka mentah 95,91)
- **Q** (Quality, kualitas) 98,13
- **S** (Stability, konsistensi) 100
- **E** (Efficiency, kecepatan dapat solusi bagus) 97,63
- **K** (Kepatuhan deadline/batas) 82,60
- Dijalankan pada 9 soal rahasia × 3 seed = 27 run.

**File:** `submissions/v06_multitier_id_mhsa_c6.py` · 1658 baris · hanya pustaka bawaan Python (tanpa numpy) · kategori **Hybrid**.

---

## A. PEMBUKAAN 30 DETIK

> "Masalah utamanya, kita **tidak tahu berapa lama sebenarnya setiap task**. Perkiraannya bisa meleset sampai 3–5 kali. Evaluator resmi juga cuma memberi satu angka nilai, dan kita hanya boleh bertanya ke evaluator sebanyak jatah tertentu (FE, Function Evaluation).
> Jadi algoritma kami **mengukur dulu durasi asli** task dengan jadwal uji khusus; kesalahannya tinggal sekitar 1%.
> Setelah durasinya tahu, kami menyusun jadwal di **model tiruan buatan sendiri** yang gratis dipakai, dengan Simulated Annealing dan aturan anti-telat Moore-Hodgson.
> Sisa jatah tanya dipakai untuk memperbaiki jadwal sedikit demi sedikit, langsung dicek ke evaluator.
> Hasilnya nilai 96, dan hasil antar-run sangat stabil."

## B. PERTANYAAN UMUM 1 — "Kenapa pilih algoritma itu?"

1. **Masalahnya ada di data, bukan di cara mencarinya.**
   - Track B sudah mencoba beberapa cara mencari: SA + LS (Simulated Annealing + Local Search), Tabu Search, dan SA multi-skenario. Semuanya mentok di nilai **87**.
   - Begitu SA diberi **durasi yang benar**, kualitas langsung 96–99.
   - Kesimpulan: yang perlu diperbaiki adalah **pengetahuan tentang durasi**, bukan algoritma pencariannya.
2. **Kenapa SA, bukan GA (Genetic Algorithm) atau PSO (Particle Swarm Optimization)?**
   - SA cukup mengurus 1 jadwal. Setiap perubahan kecil bisa dinilai sangat cepat di model kita (hanya VM yang berubah yang dihitung ulang, L408), jadi jutaan percobaan **tidak memakai jatah FE**.
   - GA butuh populasi besar dan banyak evaluasi.
   - Materi minggu 12 juga bilang GA bisa kalah dari heuristik sederhana kalau populasi awalnya acak dan generasinya sedikit.
3. **Kenapa hybrid (gabungan)?** Sesuai materi minggu 12, setiap bagian menutup kelemahan bagian lain:
   - **Heuristik** cepat memberi jadwal awal, tapi tidak pernah merevisi keputusan. Kita pakai EDD-MCT, LPT-MCT, SPT-MCT, Composite Greedy, dan min_cost:
     - EDD = Earliest Due Date, deadline terdekat dulu;
     - MCT = Minimum Completion Time, pilih VM yang membuat task paling cepat selesai;
     - LPT/SPT = task terpanjang/terpendek dulu.
   - **Metaheuristik SA** menjelajah banyak kemungkinan.
   - **Local search** (pindah task, tukar task, Moore-Hodgson) merapikan VM yang paling sibuk.
4. **Termasuk jenis hybrid apa (taksonomi Talbi)?**
   - Utamanya **HRH** (High-level Relay Hybrid): algoritma dijalankan berurutan, hasil satu jadi bahan berikutnya (heuristik → SA → perapian → local search).
   - Ada sisipan **LRH** (Low-level Relay Hybrid): di dalam langkah SA kadang dipanggil Moore-Hodgson (L1090–1095).
   - Dalam 5 pola hybrid materi, paling dekat ke **pola B** (heuristik → metaheuristik) ditambah local search.

## C. PERTANYAAN UMUM 2 — "Prosesnya gimana kok bisa dapat 96?"

| Submission | Nilai | Yang ditambahkan | Efeknya |
|---|---|---|---|
| #61 `MHS-CalHybrid` | 83 | Tebakan awal durasi dari tabel kalibrasi + heuristik + Moore-Hodgson | Titik awal |
| #66 `OP-CalHybrid` | 85 | Ringkas format kiriman + teknik tebak dari evaluator | Naik sedikit |
| #156 Track B v2 | 87 | Model tiruan + SA + local search | Nilai A pertama |
| #161 `MeasuredSA-LS` (Track B v3) | 92 | **Tahap mengukur durasi asli** (1 VM uji) | Kualitas 87,5 → 94,2 |
| **#203 (final)** | **96** | Ukur di 3 tingkat VM + VM kosong sebagai acuan + ukur 2 gelombang + SA dua fase untuk deadline + Moore-Hodgson | E +7, Q +4, K +4, S 100 |

**Cara kerja tim:**
1. Setiap versi diuji di 6 soal latihan × 3 seed (18 run).
2. Dicari komponen mana yang lemah (Q/S/E/K).
3. Ditambah **satu perbaikan per putaran**, lalu diuji ulang. Ini disebut *ablasi*: membuktikan sumbangan tiap fitur.
4. Ada juga 5 uji ekstrem: soal sangat besar, jatah sangat ketat, ada batas biaya, tanpa deadline, dan kecepatan VM yang dibuat meleset.

**Kenapa #161 (92) bisa naik ke #203 (96)? Tiga kelemahan dan perbaikannya:**
1. *Task yang butuh RAM > 2 GB tidak bisa diukur.*
   → Diperbaiki dengan **VM uji di setiap ukuran RAM** (3 tingkat).
2. *Hasil ukur bisa meleset −17% sampai +24%,* karena VM paling ringan berganti-ganti.
   → Diperbaiki dengan **satu VM dikosongkan** sebagai titik nol tetap.
3. *Di soal berjatah ketat, jadwal bagus baru dikirim setelah titik cek 10%,* jadi nilai E rendah.
   → Diperbaiki dengan **pengukuran dibatasi 9,4% dari jatah**, lalu 2 jadwal langsung dikirim sebelum titik 10% (L1375).

## D. ALUR PROGRAM `solve()` (L1279–1654) — 4 TAHAP

| Tahap | Baris | Jatah tanya (FE) | Yang dilakukan |
|---|---|---|---|
| 1. Jadwal awal | L1328–1343 | **1** | Tebak durasi dari tabel kalibrasi → buat 5–6 jadwal heuristik → perbaiki singkat dengan SA → kirim 1 jadwal (supaya sejak awal sudah punya jawaban sah) |
| 2A. Ukur gelombang 1 | L1346–1383 | maks **9,4%** jatah | Ukur durasi task dengan jadwal uji. Kalau jatah ketat: langsung kirim 2 jadwal SA **sebelum titik cek 10%** |
| 2B. Ukur gelombang 2 | L1385–1393 | sampai ±25% jatah | Hanya untuk soal berjatah ketat yang masih banyak task belum terukur |
| 3. Lima SA | L1396–1461 | **5** (L1437) | Jalankan 5 variasi SA di model tiruan (gratis), masing-masing dirapikan, lalu kirim 5 hasilnya sekaligus |
| 4. Perbaikan akhir | L1464–1628 | sisa jatah | Model memilih calon perubahan terbaik → dicek ke evaluator → diambil kalau lebih baik |
| Pilih jawaban akhir | L1630–1654 | 0 | Boleh pilih jadwal yang fitness-nya sedikit lebih jelek (≤ 1,05%) asal task telatnya lebih sedikit |

**Tempat bertanya ke evaluator:**
- Panggilan `evaluate()` asli hanya ada di **1 baris: L1318**, di dalam fungsi pembungkus `evaluate_batch` (L1308).
- Pembungkus itu dipanggil dari 7 tempat: L1343, L955, L1375, L1437, L1548, L1576, L1601.
- Jadwal yang pernah dikirim dicatat (`seen`, L1311–1314), jadi jadwal kembar tidak dikirim dua kali dan jatah tidak terbuang.

## E. RUMUS RESMI

**Fitness** (makin kecil makin bagus):

F = 0,35·M/Mn + 0,25·C/Cn + 0,10·DI + 0,30·SLA + 3·penalti

- **M** = makespan (kapan task terakhir selesai), **C** = biaya total; Mn dan Cn adalah pembagi supaya skalanya sebanding.
- **DI** (Degree of Imbalance) = (beban VM tersibuk − beban VM tersepi) ÷ rata-rata beban.
- **SLA** (Service Level Agreement) = rata-rata lama terlambat + persentase task yang telat (dianggap telat kalau lewat > 0,05 detik).
- **Penalti** = pelanggaran batas global: deadline keseluruhan dan plafon biaya.
- Nilai dari evaluator **dibulatkan ke 4 angka penting**. Jadi untuk F antara 1 dan 10, perbedaan terkecil yang terlihat adalah 0,001.

**Nilai akhir** = 0,60·Q + 0,10·S + 0,15·E + 0,15·K. Batas nilai A adalah ≥ 86.
- **Q** = fitness tengah (median) dari 3 seed, dibandingkan dengan patokan: terbaik diketahui → 100, GA → 80, heuristik → 50, acak → 10.
- **S** = selisih antar-seed (CV, Coefficient of Variation). ≤ 0,5% → 100; ≥ 5% → 0.
- **E** = rata-rata kualitas jadwal terbaik **saat jatah terpakai 10%, 25%, dan 50%**.
- **K** = seberapa sedikit pelanggaran (SLA + 3·penalti), dibandingkan patokan: paling patuh → 100, heuristik → 50, acak → 0.

**CPMK** (Capaian Pembelajaran Mata Kuliah):
- CPMK-1 = K (memahami metrik dan batasan);
- CPMK-2 = E (memakai simulator);
- CPMK-3 = Q + S (optimasi).

## F. ANGKA-ANGKA DI KODE (paling sering ditanya)

| Angka | Baris | Penjelasan sederhana |
|---|---|---|
| `CPU_STOP 0.80`, `WALL_STOP 0.90` | L57–58 | Berhenti di 80% batas waktu hitung dan 90% batas waktu nyata, supaya jawaban sempat terkirim sebelum waktu habis |
| `tight = budget/n ≤ 8` | L1287 | Kalau jatah tanya ≤ 8 kali per task, soalnya dianggap "jatah ketat". Tidak melihat nama soal |
| `0.094·budget` | L1349 | Pengukuran gelombang 1 dibatasi 9,4% jatah, supaya sebelum titik cek 10% jadwal bagus sudah terkirim |
| `sig_est < 0.0018` | L864 | Task yang terlalu kecil dilewati: efeknya ke nilai lebih kecil dari pembulatan, jadi mengukurnya buang jatah |
| `z_empty` | L884–893 | Satu VM dikosongkan sebagai titik nol tetap saat mengukur |
| `1.85 × VM lain` | L925 | VM uji diberi pemberat sampai hampir 2× VM lain, supaya pasti dia yang paling lama |
| Newton 5 kali, syarat `3.5 × quantum` | L798, L805 | Durasi dihitung balik dengan tebak-betulkan 5 kali; hasil dipakai hanya kalau efeknya ≥ 3,5× langkah pembulatan (bukan sekadar noise) |
| 2× hitung ulang | L969–975 | Setelah semua terukur, hitungan diulang 2× dengan data yang sama, supaya lebih akurat (tanpa tambah jatah) |
| `0.997·Cmax` | L340 | Model menganggap batas biaya 0,3% lebih rendah, sebagai cadangan aman kalau pengukuran sedikit meleset |
| `smooth0 = 5` hilang di 55% | L1114, L1134 | Di awal SA, VM yang *hampir* paling lama juga dianggap; di akhir hanya nilai asli |
| Rasio terima 28% → 0,15% | L1136, L1140 | "Suhu" SA diatur supaya awalnya sering menerima langkah jelek, akhirnya hampir tidak pernah |
| `sla_mult 2.8 / 4.5` → `1.75` | L1403–1417 | SA dua fase: sangat peduli deadline dulu, lalu dirapikan dengan bobot normal |
| `base_k` 10 / 20 / 28 (maks 96) | L1467, L1502 | Jumlah jadwal yang dikirim per putaran. Bisa diperbesar kalau waktu mepet |
| `max(3k, min(84, 4k))` | L1560 | Setiap 1 jadwal yang dikirim dipilih dari 3–4 calon yang sudah dinilai model |
| `model_gap > 0.025` | L1483–1485 | Kalau model meleset > 2,5% dari evaluator, lebih banyak coba acak dan pemilihan akhir Φ dimatikan (L1637) |
| `0.26` dan `1.05%` | L1640–1641 | Pemilihan akhir: boleh rugi fitness maks 1,05% demi task telat lebih sedikit |
| `prio[i] = urutan` | L537–547 | Urutan dikirim sebagai 0, 1, 2, …; urutannya sama, pesan lebih pendek |
