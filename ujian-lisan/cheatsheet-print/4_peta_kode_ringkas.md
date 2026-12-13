# PETA KODE RINGKAS — `v06_multitier_id_mhsa_c6.py` (1658 baris)

> **Cara pakai:** cari pertanyaan dosen di bagian **"Menjawab"**, lalu tunjuk **rentang baris** bloknya. Kalau diminta detail, tunjuk **baris penting** di dalamnya dan baca penjelasannya.
>
> **Singkatan:**
> - L = Line (baris);
> - FE = Function Evaluation (1× tanya ke evaluator);
> - VM = Virtual Machine;
> - SA = Simulated Annealing;
> - MH = Moore-Hodgson;
> - DI = Degree of Imbalance;
> - SLA = Service Level Agreement (deadline);
> - PE = Processing Element (core).
>
> `n` = jumlah task, `m` = jumlah VM, `F` = fitness.

## Garis besar file (7 bagian)

| Baris | Bagian | Isi satu kalimat |
|---|---|---|
| L1–51 | Keterangan + import | Ringkasan algoritma; hanya pustaka bawaan Python + `soka_sdk` |
| L53–82 | Konstanta | Toleransi telat, batas waktu, tabel kalibrasi |
| L88–147 | 1. Tebakan awal durasi | Perkiraan durasi task dari tabel kalibrasi, tanpa FE |
| L153–547 | 2. Model tiruan (Digital Twin) | Kalkulator nilai buatan sendiri yang cepat |
| L553–736 | 3. Moore-Hodgson + jadwal awal | Aturan anti-telat + 5–6 jadwal heuristik |
| L742–977 | 4. Pengukuran durasi | VM uji 3 tingkat + hitung balik |
| L983–1108 | 5. Pembuat langkah | Cara mengubah jadwal (pindah/tukar) |
| L1113–1245 | 6. SA + perapian | Simulated Annealing + perbaikan tanpa acak |
| L1248–1654 | 7. `solve()` | Pengatur 4 tahap + pemilihan akhir |

---

## 0. Konstanta (L53–82)

**Menjawab:** "Kenapa berhenti di 80%?", "Tabel angka itu dari mana?"
- **L54** `LATE_TOL = 0.05`: task dianggap telat kalau lewat > 0,05 detik (sama dengan aturan evaluator).
- **L57–58** `CPU_STOP 0.80`, `WALL_STOP 0.90`: berhenti di 80% batas waktu hitung dan 90% waktu nyata, supaya jawaban sempat terkirim.
- **L61–82** `RATIO_TABLE`: tabel 20 kelompok ukuran task × 51 titik persentil, berisi "biasanya durasi asli berapa kali perkiraan". Diambil dari file publik `calibration.json`.

## 1. `calibrate_prior` (L88–147) — tebakan awal durasi, tanpa FE

**Menjawab:** "Sebelum mengukur, durasi ditebak dari mana?", "Kenapa tidak percaya perkiraan pengirim?"
- **L93** seed tetap 20261204: tebakan **selalu sama** di setiap run, sehingga hasil stabil.
- **L97–108**: setiap task diambilkan contoh-contoh rasio dari tabel sesuai ukurannya ("kalau task seukuran ini, biasanya aslinya ×berapa").
- **L110–124**: contoh-contoh itu dikelompokkan; tiap kelompok dihitung rata-rata koreksinya dan seberapa menyebar.
- **L141–144**: hasil akhir per task berupa **perkiraan durasi** (`mean`) dan **seberapa tidak pasti** (`var`).

## 2. Model tiruan / Digital Twin (L153–547)

**Menjawab:** "Model pengganti (surrogate) kalian apa?", "Kenapa SA bisa jutaan langkah tanpa FE?", "Bagaimana nilai dihitung?"

**`_lateness_gauss` (L153–168):** menghitung perkiraan lama telat dan peluang telat kalau waktu selesainya belum pasti. **L155**: kalau sudah pasti, pakai hitungan biasa (selesai − deadline).

**`DigitalTwin.__init__` (L174–208): pengaturan model**
- `safety` = cadangan waktu untuk ketidakpastian ("tambahkan sedikit untuk jaga-jaga").
- `var_scale` = seberapa besar ketidakpastian dianggap.
- `sla_mult` = pengali bobot deadline.
- **L200**: bobot deadline = 0,30 × `sla_mult`. Inilah bedanya SA dua fase (2,8× / 4,5×) dengan SA biasa.

**`vm_stats` (L210–315): mensimulasikan 1 VM**
- Hasilnya: waktu selesai VM, beban, biaya, total telat, jumlah telat.
- **L229–253**: VM 1 core, task dikerjakan satu per satu berurutan.
- **L255–297**: VM 2 core, task masuk ke core yang lebih dulu kosong (sama seperti simulator CloudSim).
- **L299–315**: VM dengan core lebih banyak.

**`compose` (L317–348): rumus nilai resmi**
- **L330** ketimpangan DI.
- **L331** makespan + biaya + DI.
- **L335** deadline.
- **L337–342** penalti; **L340** batas biaya dianggap 0,3% lebih rendah sebagai cadangan aman.
- **L343** penalti × 3.
- **L344–347** `smooth`: VM yang sudah > 85% makespan ikut "dihukum" ringan. Gunanya, SA tidak hanya mengurus 1 VM terlama tapi juga VM yang hampir terlama.

**`FastSchedule` (L351–534): jadwal yang bisa dinilai ulang dengan cepat**
- **L362–371**: data tiap VM dan total keseluruhan dihitung sekali di awal.
- **L373–379**: menyimpan 3 VM paling lama, 3 paling sibuk, dan 3 paling sepi.
- **L408–492 `try_change` — kunci kecepatan:**
  - kalau jadwal diubah, **hanya 1–2 VM yang berubah yang dihitung ulang** (L413–421);
  - VM terlama/tersibuk/tersepi yang baru langsung ketemu dari simpanan 3 teratas/terbawah, tanpa memeriksa semua VM (L423–467).
- **L494–510 `apply`:** menerapkan perubahan.
- **L397–406 `sla_metric`:** perkiraan total keterlambatan + penalti, dipakai untuk memperkirakan nilai K (kepatuhan).

**`queues_to_solution` (L537–547):** mengubah antrean tiap VM menjadi format kiriman: `assign` = task di VM mana, `prio` = urutan ke berapa (0, 1, 2, …). Evaluator mengurutkan antrean menurut `prio`, jadi hasilnya sama persis, tapi pesannya lebih pendek.

## 3. Moore-Hodgson + jadwal awal (L553–736)

**Menjawab:** "Bagaimana menangani deadline?", "Jadwal awal dari mana?", "EDD/MCT/LPT itu apa?"

**`moore_hodgson_queue` (L553–602): aturan anti-telat per VM**
- **L559**: urutkan task dari deadline terdekat (EDD, Earliest Due Date).
- **L563–574 (VM 1 core):** jalankan satu per satu. Kalau ada yang bakal telat (L569), **keluarkan task yang paling lama** ke belakang (L570–573). Hasilnya terbukti jumlah task telat paling sedikit.
- **L575–601 (VM 2 core):** cara yang sama, dicek dengan simulasi 2 core (L587–594).
- **L602:** antrean akhir = task yang tepat waktu dulu, task yang "dikorbankan" di belakang.

**`apply_moore_hodgson_all` (L605–620):** MH dicoba di setiap VM, **hanya dipakai kalau nilai model membaik** (L617–619).

**`_edd_pos` (L623–629):** saat task dipindah, ia disisipkan di posisi sesuai deadline-nya, jadi antrean tetap urut deadline.

**`_build_mct_queues` (L632–653): MCT (Minimum Completion Time)**
- Setiap task ditaruh di VM yang membuatnya **paling cepat selesai** (L641–646).
- Lalu setiap antrean dirapikan dengan MH (L649–652).

**`_build_composite_queues` (L656–705): greedy dengan skor gabungan**
- Skor per VM (L683) mempertimbangkan kenaikan makespan, waktu selesai, biaya, dan beban.
- Ditambah hukuman kalau telat (L684–689), melewati deadline global (L690), atau melewati batas biaya (L692).

**`build_initial_starts` (L708–736):**
- **L711–713**: tiga urutan: deadline terdekat (EDD), terpanjang dulu (LPT), terpendek dulu (SPT).
- **L714–720**: 5 jadwal awal: `edd_mct`, `lpt_mct`, `spt_mct`, `cg_bal` (seimbang), `cg_cost` (hemat biaya).
- **L722–735** `min_cost`: hanya kalau ada batas biaya. Task ditaruh di VM termurah, sebagai cadangan yang pasti tidak kena penalti biaya.

## 4. Pengukuran durasi (L742–977) — ide utama

**Menjawab:** "Bagaimana tahu durasi asli?", "Berapa FE untuk mengukur?", "Kenapa ada VM kosong?", "Kenapa 3 tingkat?", "Newton itu apa?"

**`measure_tier_batch` (L817–977):**
- **L834–839 Pilih VM uji:** untuk setiap ukuran RAM, dipilih 1 VM yang **paling lambat** (core paling sedikit, MIPS paling kecil), supaya efek tiap task paling terasa. Hasilnya 3–4 VM uji.
- **L841–848:** setiap task yang belum terukur diukur di VM uji **terkecil** yang boleh menampungnya (sesuai RAM).
- **L856 Perkiraan seberapa jelas efeknya:** `sig_est` = perkiraan kenaikan nilai kalau task ini ditaruh di VM uji.
- **L859–871 Pilih task yang diukur, sesuai jatah:** task terbesar didahulukan (L859). **L864**: task yang efeknya < 0,0018 dilewati, karena tidak akan terlihat setelah pembulatan. Biayanya per tingkat = 1 jadwal dasar + 1 per task.
- **L884–893 VM kosong (`z_empty`):** dipilih VM kecil yang boleh dikosongkan tanpa membuat task lain kehilangan tempat (L887). Fungsinya jadi titik nol tetap untuk hitungan ketimpangan.
- **L895–909 Jadwal dasar:** task dibagi secara MCT ke VM selain VM uji dan VM kosong, lalu diurutkan menurut deadline.
- **L917–935 Pemberat:** task (yang **sudah terukur didahulukan**, L919) dipindah ke VM uji sampai VM uji ≥ 1,85× VM lain + task target terbesar (L925). Jadi VM uji pasti yang paling lama. Kalau VM uji punya 2 core, pemberat diurutkan dari yang terpanjang supaya kedua core seimbang (L935).
- **L940–951 Jadwal uji:** untuk tiap task target, buat 1 jadwal di mana task itu dipindah ke ujung antrean VM uji (L950).
- **L953–955 Kirim:** jadwal dasar + semua jadwal uji dalam 1 kiriman. **FE = 1 + jumlah task yang diukur.**
- **L959 Langkah pembulatan:** misalnya nilai 1,234 → langkahnya 0,001.
- **L960–966:** data disimpan, lalu dihitung balik.
- **L968–975 Hitung ulang 2×, tanpa FE:** setelah semua tingkat terukur, rata-rata beban jadi lebih tepat, jadi hitung balik diulang memakai data yang sama.

**`_invert_tier` (L742–814): hitung balik durasi**
- **L762–790 `_pred_df`:** "kalau durasi task = x, model memperkirakan nilai naik berapa?"
- **L795:** kenaikan nilai **sebenarnya** dari evaluator (jadwal uji − jadwal dasar).
- **L798–804 Metode Newton, 5 kali:** tebak x, bandingkan prediksi dengan kenyataan, betulkan tebakan. x dibatasi 0,12–7× tebakan awal supaya tidak liar.
- **L805–810 Syarat diterima:** efek task harus ≥ 3,5× langkah pembulatan, supaya bukan noise. Tingkat ketidakpastian baru dicatat di L807.
- **L812–813:** hasil disimpan sekaligus setelah semua task di tingkat itu selesai dihitung, supaya hitungan task berikutnya tidak terganggu.

## 5. Pembuat langkah (L983–1108)

**Menjawab:** "Jenis perubahan (neighborhood) apa saja yang dicoba?"
- **`_move_task` L983–990:** pindahkan 1 task ke VM lain, disisipkan sesuai deadline.
- **`_late_tasks_vm` L993–1007:** cari task yang telat di 1 VM.
- **`_random_change` L1010–1046 (acak):**
  - 44% pindah task (L1013–1016);
  - 32% tukar 2 task antar-VM, setengahnya dipilih yang panjangnya mirip supaya beban tidak rusak (L1017–1037);
  - 24% ubah urutan di dalam 1 VM (L1038–1046).
- **`_targeted_change` L1049–1107 (bertujuan):**
  - **Biaya:** kalau biaya > 98% batas, pindah task dari VM termahal ke 3 VM termurah (L1054–1060).
  - **42%:** pindah task dari VM terlama/tersibuk ke 4 VM paling ringan (L1061–1069).
  - **20%:** tukar task antara VM tersibuk dan VM tersepi; pasangannya kira-kira 0,75× panjangnya (L1070–1084).
  - **38%, urusan deadline:**
    - pilih VM yang ada task telat (L1086);
    - 25% jalankan MH di VM itu (L1090–1095);
    - selain itu majukan task telat di antrean (L1099–1103) atau pindahkan ke VM yang lebih cepat (L1104–1106).

## 6. SA + perapian (L1113–1245)

**Menjawab:** "Bagaimana SA bekerja?", "Suhunya diatur bagaimana?", "Apa itu polish/2-opt?"

**`run_sa` (L1113–1158):**
- **L1121:** suhu awal kecil, 0,1% dari nilai jadwal.
- **L1130–1139:** setiap 256 langkah, cek progres (berdasarkan waktu):
  - **L1134** efek `smooth` dikurangi sampai hilang di 55% waktu;
  - **L1136** target "berapa persen langkah jelek diterima" turun dari 28% ke 0,15%;
  - **L1138** kalau langkah jelek terlalu jarang diterima, suhu dinaikkan (×1,25); kalau terlalu sering, diturunkan (×0,8).
- **L1140–1143:** setelah 35% waktu, 1 dari 4 langkah adalah langkah bertujuan; sisanya acak.
- **L1146–1152 Aturan terima:** langkah lebih baik selalu diambil; langkah lebih jelek diambil dengan peluang `exp(−selisih/suhu)` (L1150). Makin jelek atau makin dingin, makin jarang diambil.
- **L1154–1158:** simpan jadwal terbaik **setelah** `smooth` hilang (nilai murni), lalu kembalikan.

**`deterministic_twin_polish` (L1161–1245): perapian tanpa acak, maks 4 putaran**
1. **L1174–1196 Pindah terbaik:** setiap task (dari VM tersibuk dulu) dicoba di semua VM yang boleh, lalu ambil posisi terbaik.
2. **L1198–1235 Tukar sibuk↔sepi (2-opt swap):** 4 VM tersibuk × 6 VM tersepi; coba tukar pasangan task yang RAM-nya cocok (L1215, L1220), dengan syarat task yang masuk ke VM sibuk tidak lebih panjang (< 1,15×, L1223).
3. **L1237–1242:** MH di semua VM.
- **L1243:** kalau satu putaran tidak ada perbaikan, berhenti (sudah mentok).

**`make_ctx` (L1248–1273):** daftar task yang bisa dipindah. **L1258–1263:** saat memilih task, 45% acak biasa dan 55% lebih sering memilih task besar (karena efeknya lebih besar).

## 7. `solve()` (L1279–1654)

**Menjawab:** "Jelaskan alurnya", "Kapan FE dipakai?", "Kenapa E tinggi?", "Jawaban akhir dipilih bagaimana?"

**Persiapan (L1280–1325):**
- **L1284–1290:** batas waktu dan fungsi `time_left()` ("masih ada waktu?").
- **L1287:** `tight` (jatah ketat) kalau jatah ≤ 8× jumlah task.
- **L1292:** `allowed` = daftar VM yang boleh untuk tiap task (cukup RAM). **Inilah jaminan RAM.**
- **L1295–1297:** catatan jadwal yang sudah dikirim, jadwal terbaik, dan kumpulan calon jawaban akhir.
- **L1299–1306 `_update_best`:** nilai lebih kecil langsung jadi juara. Kalau nilainya sama (karena pembulatan), pilih yang menurut model lebih bagus dan telatnya lebih sedikit.
- **L1308–1325 `evaluate_batch` (pembungkus tanya ke evaluator):**
  - buang kembaran (L1311–1314);
  - potong sesuai sisa jatah (L1317);
  - **L1318: satu-satunya `evaluate()`**;
  - catat juara (L1323–1324).

**Tahap 1, L1330–1343 (1 FE):**
- tebakan durasi (L1330), 5–6 jadwal awal (L1332);
- model yang hati-hati (L1333);
- pilih jadwal awal terbaik (L1334), SA singkat (L1335), perapian (L1336);
- **L1343: kirim 1 jadwal.**

**Tahap 2, L1348–1393 (ukur):**
- **L1348–1351 Gelombang 1:** jatah ukur = 9,4% jatah total − yang sudah terpakai − 6 (cadangan).
- **L1358–1361 Perlu gelombang 2?** Ya, kalau jatah ketat, masih ≥ 12 task penting belum terukur, dan sisa jatah > 18%.
- **L1364–1383:** 2 SA dengan data gelombang 1; **L1375: kirim 2 jadwal sebelum titik cek 10%.**
- **L1386–1390 Gelombang 2:** ukur sampai jatah terpakai ±25% − 8.

**Tahap 3, L1399–1461 (5 FE):**
- **L1400–1405: 6 pengaturan model:**
  - `tw_exact` (sedang);
  - `tw_det` (anggap pasti);
  - `tw_rob1` (sangat hati-hati);
  - `tw_phi` (deadline ×1,75);
  - `tw_hi1` (×2,8);
  - `tw_hi2` (×4,5).
- **L1411:** porsi waktu dikecilkan (0,72) kalau gelombang 2 sudah memakan waktu; kalau tidak, 0,84.
- **L1413–1419: daftar 5 SA**: nama, model untuk SA, model untuk perapian, jadwal awal, porsi waktu.
- **L1427–1434:** jalankan. Untuk SA dua fase, perapiannya memakai model berbeda (L1431–1432).
- **L1436–1437: kirim 5 jadwal.**
- **L1441–1458:** catat semua hasil ke kumpulan calon jawaban akhir, simpan jadwal yang paling seimbang (L1452–1454), dan jadikan yang nilainya terbaik sebagai titik mulai tahap 4 (L1455–1457).

**Tahap 4, L1467–1626 (sisa FE):**
- **L1467:** jumlah kiriman per putaran: 10 (ketat), 20 (biasa), 28 (≥ 800 task).
- **L1483–1485 Pengecekan kejujuran model:** selisih model vs evaluator. Kalau > 2,5%, lebih banyak coba acak (22% → 45%).
- **L1487–1491:** perulangan; progres = yang paling jauh di antara jatah, waktu nyata, dan waktu hitung.
- **L1494–1507 Atur kecepatan:** kalau waktu kurang, kiriman per putaran diperbesar 1,6×/2,5×/4× (maks 96).
- **L1510–1513:** di 12% terakhir, model diganti ke versi yang lebih peduli deadline (×1,85).
- **L1516–1558 Sapuan akhir (maks 7 FE, L1548):** setelah jatah > 51% dan progres ≥ 86%, kirim:
  - 4 variasi MH dengan kelonggaran berbeda (L1525–1530);
  - 2 perapian ulang jadwal paling seimbang (L1532–1537);
  - 1 SA dua fase singkat (L1539–1547).
- **L1560–1574 Saring calon:** buat 3–4× calon perubahan (selang-seling bertujuan/acak), nilai di model, ambil yang terbaik + beberapa acak.
- **L1576: kirim.**
- **L1580–1615 Terima perbaikan:**
  - kalau ada beberapa yang membaik, coba **gabungkan** 2/4/8 perubahan yang tidak saling tumpang tindih VM (L1587–1599); **L1601: kirim 1–3 gabungan**;
  - kalau gabungan lebih bagus, pakai gabungan; kalau tidak, pakai perubahan tunggal terbaik (L1612).
- **L1617–1625 Jalan di dataran (plateau walk):** kalau nilai evaluator sama persis (karena pembulatan) tapi model bilang lebih baik, tetap pindah.
- **L1627:** jatah habis → keluar dengan aman.

**Pemilihan jawaban akhir (L1632–1654):**
- **L1632:** bawaannya = jadwal dengan nilai terbaik.
- **L1633–1638:** pemilihan seimbang hanya aktif kalau ada deadline, ≥ 35% task terukur, dan model tidak meleset > 2,5%.
- **L1640–1646:** dari jadwal yang nilainya paling banyak 1,05% lebih jelek dari juara, pilih yang **nilai + 0,26 × perkiraan keterlambatan** paling kecil.
- **L1649–1653:** catatan log ditulis ke stderr (jalur pesan error), karena stdout dipakai untuk komunikasi dengan judge.
- **L1654:** kembalikan jawaban.
