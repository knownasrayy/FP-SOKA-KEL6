# CARA KERJA ALGORITMA FINAL — LANGKAH DEMI LANGKAH (dari input sampai jawaban)

> Bagian ini menceritakan **apa yang terjadi pada task** di setiap langkah.
> Contoh angka memakai soal **"biasa"**: 600 task, 40 VM (Virtual Machine), jatah 12.000 FE (Function Evaluation = 1× tanya nilai ke evaluator). Untuk soal **"ketat"** (jatah ≤ 8× jumlah task, misalnya 300 task dengan jatah 1.500 FE), perbedaannya ditulis di setiap langkah.

## Gambaran besar (hafalkan ini dulu)

```
INPUT: daftar task + daftar VM + jatah FE
  │
  ├─ LANGKAH 1  Tebak durasi task dari tabel ................ 0 FE
  ├─ LANGKAH 2  Susun 6 jadwal awal (heuristik) ............. 0 FE
  ├─ LANGKAH 3  Rapikan 1 jadwal, kirim ke evaluator ........ 1 FE
  ├─ LANGKAH 4  UKUR durasi asli task (VM uji) .............. ±3–9% jatah
  │     (soal ketat: kirim 2 jadwal dulu, lalu ukur gelombang 2)
  ├─ LANGKAH 5  5× Simulated Annealing di model tiruan ...... 0 FE
  ├─ LANGKAH 6  Kirim 5 hasil SA, ambil yang terbaik ........ 5 FE
  ├─ LANGKAH 7  Perbaiki sedikit-sedikit + cek ke evaluator .. sisa jatah
  ├─ LANGKAH 8  Sapuan akhir (anti-telat) ................... maks 7 FE
  └─ LANGKAH 9  Pilih jawaban akhir & kembalikan ............ 0 FE
OUTPUT: untuk setiap task → (VM mana, urutan ke berapa)
```

**Kalimat ringkas:** "Tebak → susun → **ukur** → cari di model gratis → cek ke evaluator → perbaiki → pilih."

---

## LANGKAH 0 — Apa yang diterima program? (`solve(problem, evaluate, rng)`, L1279)

- **`problem`**: data soal.
  - Untuk setiap task: perkiraan panjang (`est_length`, sering meleset), kebutuhan RAM, dan deadline.
  - Untuk setiap VM: kecepatan (MIPS, Million Instructions Per Second), jumlah core (PE), RAM, dan harga sewa.
  - Ditambah jatah FE dan batas waktu.
- **`evaluate`**: "loket" untuk bertanya nilai jadwal ke evaluator resmi. Setiap jadwal yang ditanyakan memakai 1 FE.
- **`rng`**: pengacak resmi (seed dari judge).
- **Yang harus dikembalikan:** untuk setiap task, **VM mana** dan **urutan ke berapa** di antrean VM itu.

**Persiapan (L1280–1325):**
1. Catat batas waktu: berhenti di 80% waktu hitung dan 90% waktu nyata.
2. Tentukan soal ini "ketat" atau "biasa" (L1287). Contoh: 12.000 / 600 = 20 > 8, jadi **biasa**.
3. Untuk setiap task, buat **daftar VM yang boleh** (RAM VM ≥ kebutuhan task) (L1292). Mulai sekarang task **hanya pernah ditaruh di VM dari daftar ini**, jadi jadwal pasti sah.
4. Siapkan buku catatan: jadwal yang sudah pernah dikirim (supaya tidak dobel), jadwal terbaik, dan kumpulan calon jawaban akhir.

## LANGKAH 1 — Tebak durasi setiap task (L1330, fungsi L88–147) — 0 FE

- Masalahnya, `est_length` (perkiraan pengirim) sering meleset; task pendek sering ditulis terlalu panjang.
- Kita punya **tabel kalibrasi** publik yang berisi "untuk task seukuran ini, biasanya durasi aslinya sekian kali perkiraan".
- **Yang terjadi pada task:** setiap task mendapat dua angka:
  - **perkiraan durasi** (`mean`);
  - **seberapa tidak yakin** kita (`var`).
- Seed-nya tetap, jadi hasil tebakan selalu sama di setiap run.

## LANGKAH 2 — Susun 6 jadwal awal dengan heuristik (L1332, fungsi L708–736) — 0 FE

**Task diurutkan dengan 3 cara:**
- **EDD** (Earliest Due Date): deadline terdekat dulu.
- **LPT** (Longest Processing Time first): task terpanjang dulu.
- **SPT** (Shortest Processing Time first): task terpendek dulu.

**Lalu task ditaruh satu per satu ke VM:**
- `edd_mct`, `lpt_mct`, `spt_mct`: setiap task ditaruh di VM yang membuatnya **paling cepat selesai** (MCT, Minimum Completion Time).
- `cg_bal`, `cg_cost`: ditaruh di VM dengan skor gabungan terbaik (makespan + biaya + beban + telat). Satu versi seimbang, satu versi hemat biaya.
- `min_cost` (hanya kalau ada batas biaya): task ditaruh di VM termurah.

**Setelah task dibagi, antrean setiap VM dirapikan dengan Moore-Hodgson:**
1. Urutkan task menurut deadline.
2. Kalau ada task yang bakal telat, **task paling lama dipindah ke ujung antrean**.

Hasilnya: jumlah task telat di VM itu paling sedikit.

## LANGKAH 3 — Rapikan 1 jadwal dan kirim (L1333–1343) — 1 FE

1. Keenam jadwal dinilai di **model tiruan** (Digital Twin, kalkulator nilai buatan sendiri), lalu dipilih yang terbaik (L1334).
2. Jadwal itu diperbaiki singkat dengan SA (Simulated Annealing) selama ±2% waktu (L1335), lalu dirapikan (L1336).
3. **Dikirim ke evaluator: 1 FE** (L1343).

**Tujuannya:** sejak awal sudah ada jawaban sah, jadi kalau terjadi apa-apa tetap ada yang dikembalikan.

## LANGKAH 4 — UKUR durasi asli task (L1348–1393, fungsi L817–977) — inti algoritma

**Batas jatah ukur:** 9,4% jatah − yang sudah terpakai − 6. Contoh: 0,094 × 12.000 = 1.128 → ±1.121 FE. Soal biasa biasanya cukup ±3–7%.

**4a. Pilih VM uji** (L834–839).
- Untuk setiap ukuran RAM (1, 2, 4, 8 GB) dipilih 1 VM yang **paling lambat**. Di VM lambat, efek setiap task paling terasa.
- Setiap task diukur di VM uji terkecil yang muat untuknya (L841–848).

**4b. Pilih task yang diukur** (L859–871).
- Task terbesar didahulukan.
- Task yang **terlalu kecil dilewati** (L864): efeknya ke nilai lebih kecil dari pembulatan 4 angka, jadi tidak akan terlihat.
- Task kecil ini tetap memakai tebakan Langkah 1.

**4c. Susun jadwal dasar** (L884–935):
1. **1 VM dikosongkan** (`z_empty`) sebagai titik nol tetap untuk hitungan ketimpangan beban.
2. Task lain dibagi ke VM-VM biasa.
3. **VM uji diberi pemberat:** task-task (yang sudah terukur didahulukan) dipindah ke VM uji sampai VM itu ≥ 1,85× lebih lama dari VM lain. Sekarang **VM uji pasti yang paling akhir selesai**.

**4d. Buat jadwal uji** (L940–951). Untuk **setiap task target**, dibuat 1 jadwal yang sama persis dengan jadwal dasar, kecuali **task itu dipindah ke ujung VM uji**.

**4e. Kirim semuanya sekaligus** (L953–955): 1 jadwal dasar + 1 jadwal uji per task. Contoh: 300 task di tingkat ini = 301 FE.

**4f. Hitung balik** (L742–814):
1. Selisih nilai (jadwal uji − jadwal dasar) hanya disebabkan oleh task itu.
2. Durasi asli dicari dengan **metode Newton**: tebak durasi → model menghitung selisihnya → bandingkan dengan selisih asli → betulkan tebakan, 5 kali.
3. Hasil dipakai hanya kalau selisihnya ≥ 3,5× langkah pembulatan (L805). Kalau tidak, task tetap memakai tebakan.

- **Yang terjadi pada task:** perkiraan durasinya diganti **durasi hasil ukur**, dengan kesalahan median ±0,25–1%.
- Proses diulang untuk tingkat RAM berikutnya (SMALL → MEDIUM → LARGE → XLARGE).
- **4g.** Setelah semua tingkat selesai, hitung balik **diulang 2×** dengan data yang sama (L968–975). Tidak ada FE tambahan; tujuannya supaya angka makin akurat.

**Khusus soal KETAT (L1358–1391):**
- Jatah ukur 9,4% belum cukup untuk semua task. Contoh: 1.500 FE → maks ±141 FE untuk 300 task.
- Kalau masih ≥ 12 task penting belum terukur:
  1. Jalankan 2 SA dengan data yang sudah ada, lalu **kirim 2 jadwal sebelum jatah terpakai 10%** (L1375). Tujuannya supaya nilai E (Efficiency) di titik cek 10% sudah bagus.
  2. **Gelombang 2:** ukur task sisanya sampai jatah terpakai ±25% (L1386–1390).

## LANGKAH 5 — 5× Simulated Annealing di model tiruan (L1399–1434) — 0 FE

Sekarang durasi sudah (hampir) benar, jadi model tiruan menjadi akurat. **Semua pencarian berikut gratis** (tidak memakai FE).

**Lima variasi (L1413–1419):**

| Nama | Mulai dari | Bedanya |
|---|---|---|
| `sa_exact` | jadwal awal terbaik | sedikit cadangan untuk ketidakpastian |
| `sa_det` | `lpt_mct` | anggap durasi pasti |
| `2ph_2.8` | jadwal awal terbaik untuk deadline | **sangat peduli deadline** (bobot ×2,8), lalu dirapikan dengan ×1,75 |
| `2ph_4.5` | `edd_mct` | lebih peduli deadline lagi (×4,5), lalu dirapikan dengan ×1,75 |
| `sa_rob1` | `cg_bal` | sangat hati-hati (cadangan besar) |

**Apa yang terjadi pada task di dalam SA (L1113–1158)? Diulang ribuan sampai jutaan kali:**
1. **Pilih perubahan kecil** (L1010–1107):
   - **pindah** 1 task ke VM lain (disisipkan sesuai deadline);
   - **tukar** 2 task antar-VM (sering dipilih yang panjangnya mirip);
   - **ubah urutan** task di dalam 1 VM.
   - Setelah 35% waktu, sebagian langkah dibuat **bertujuan**: pindah task dari VM tersibuk ke VM paling ringan, tukar task VM sibuk ↔ VM sepi, majukan task yang telat, jalankan Moore-Hodgson di VM yang ada telatnya, atau pindah task dari VM mahal ke VM murah kalau biaya mendekati batas.
2. **Nilai di model.** Hanya 1–2 VM yang berubah yang dihitung ulang, jadi sangat cepat.
3. **Terima atau tolak:**
   - lebih baik → **terima**;
   - lebih jelek → **kadang** diterima (peluangnya makin kecil seiring "suhu" turun).
   - Tujuannya supaya tidak terjebak di jadwal "lumayan".
4. Di awal, VM yang *hampir* paling lama juga ikut dihitung (`smooth`), supaya beban diratakan ke semua VM. Efek ini hilang di 55% waktu.

**Setelah SA, dirapikan tanpa acak (polish, L1161–1245), maks 4 putaran:**
1. setiap task dicoba di semua VM yang boleh, lalu ditaruh di posisi terbaik;
2. coba tukar pasangan task antara 4 VM tersibuk dan 6 VM tersepi;
3. Moore-Hodgson di semua VM.

Berhenti kalau sudah tidak ada perbaikan.

## LANGKAH 6 — Kirim 5 hasil, ambil titik mulai (L1436–1458) — 5 FE

- Kelima jadwal dikirim sekaligus (L1437).
- Semua hasilnya dicatat sebagai **calon jawaban akhir**, termasuk perkiraan keterlambatannya.
- Jadwal dengan nilai asli terbaik menjadi **jadwal aktif** untuk Langkah 7.
- Untuk soal biasa, semua ini terjadi **sebelum jatah terpakai 10%**, jadi nilai E tinggi.

**Cek kejujuran model (L1483–1485):** bandingkan nilai model dengan nilai asli. Kalau meleset > 2,5% (misalnya kecepatan VM ternyata berbeda dari spesifikasi), Langkah 7 akan lebih banyak mencoba acak dan pemilihan akhir di Langkah 9 dimatikan.

## LANGKAH 7 — Perbaiki sedikit-sedikit dengan sisa jatah (L1487–1626)

Diulang sampai jatah atau waktu habis. Setiap putaran:
1. **Buat 3–4× calon perubahan** pada jadwal aktif (pindah/tukar/urutan, selang-seling acak dan bertujuan). Semuanya dinilai di model (gratis).
2. **Pilih yang dikirim:** k calon terbaik menurut model, ditambah beberapa acak supaya tidak 100% percaya model (L1560–1574).
   - k = 10 untuk soal ketat, 20 untuk soal biasa, 28 untuk ≥ 800 task. Bisa dinaikkan sampai 96 kalau waktu mepet (L1494–1507).
3. **Kirim k jadwal (k FE)** (L1576).
4. **Kalau ada yang lebih baik menurut evaluator:**
   - kalau ≥ 2 perubahan membaik dan menyentuh VM yang berbeda, **coba gabungkan** 2/4/8 perubahan menjadi 1 jadwal, lalu kirim 1–3 FE (L1601);
   - pakai gabungan kalau lebih bagus; kalau tidak, pakai perubahan tunggal terbaik.
5. **Kalau nilainya sama persis** (karena pembulatan 4 angka) tapi model bilang lebih baik, tetap pindah (*plateau walk*, L1617–1625). Perbaikan kecil yang tidak terlihat lama-lama terkumpul.
6. Di 12% terakhir, model diganti ke versi yang lebih peduli deadline (L1510–1513).

**Yang terjadi pada task:** task terus dipindah atau ditukar sedikit demi sedikit. Setiap perubahan **dibuktikan dulu ke evaluator asli** sebelum dipakai.

## LANGKAH 8 — Sapuan akhir anti-telat (L1516–1558) — maks 7 FE

Dijalankan sekali saat jatah > 51% dan progres ≥ 86%, hanya kalau soal punya deadline. Calon yang dibuat:
- **4 jadwal:** jadwal aktif + Moore-Hodgson dengan 4 tingkat kelonggaran deadline (0,86 / 0,95 / 1,00 / 1,12);
- **2 jadwal:** perapian ulang jadwal paling seimbang dari Langkah 6;
- **1 jadwal:** SA dua fase singkat (deadline ×3,8, lalu dirapikan).

Semuanya dikirim (maks 7 FE) dan masuk ke calon jawaban akhir. Langkah ini terjadi **setelah titik cek 50%**, jadi tidak mengganggu nilai E.

## LANGKAH 9 — Pilih jawaban akhir dan kembalikan (L1632–1654) — 0 FE

- **Bawaannya:** jadwal dengan nilai asli terbaik.
- **Pemilihan seimbang** hanya aktif kalau ada deadline, ≥ 35% task terukur, dan model tidak meleset > 2,5%:
  - Dari calon yang nilainya **paling banyak 1,05% lebih jelek** dari juara, pilih yang **nilai + 0,26 × perkiraan keterlambatan** paling kecil.
  - Artinya, kita rela rugi sedikit di kualitas (Q) demi task telat jauh lebih sedikit, sehingga kepatuhan (K) naik.
- Catatan log ditulis ke stderr, bukan stdout (stdout khusus untuk komunikasi dengan judge).
- **Dikembalikan** (L1654): untuk setiap task, `assign` = nomor VM dan `prio` = urutan 0, 1, 2, … di antrean VM itu.

---

## Contoh pemakaian jatah (perkiraan)

| Langkah | Soal biasa (600 task, 12.000 FE) | Soal ketat (300 task, 1.500 FE) |
|---|---|---|
| 3. Jadwal pertama | 1 | 1 |
| 4. Ukur gelombang 1 | ±400–800 (selesai < 9,4%) | maks ±134 |
| 4. 2 jadwal SA | — | 2 (sebelum 10% = 150) |
| 4. Ukur gelombang 2 | — | sampai ±367 (sebelum 25% = 375) |
| 6. 5 hasil SA | 5 (sebelum 10%) | 5 (sebelum 25%) |
| 7. Perbaikan | sisa jatah (bisa berhenti lebih awal karena waktu) | sisa ±1.100 |
| 8. Sapuan akhir | ≤ 7 | ≤ 7 |

**Inti jawabannya kalau ditanya "kenapa urutannya begini":**
1. Ukur dulu, karena tanpa durasi yang benar pencarian apa pun salah arah.
2. Cari di model gratis, karena jatah tanya terbatas.
3. Cek ke evaluator di akhir, karena model tetap bisa sedikit meleset.
4. Patuhi titik cek 10/25/50%, karena di situ nilai E diukur.
