# Strategy Card — `MomentLS-C6` (`tB-v1`)

> **Kelompok:** `C-6` · **PIC:** Anggota 2 (Track B)
> **Berkas solver:** [`track_b_v1.py`](./track_b_v1.py)
> **Form submit:** Nama algoritma `MomentLS-C6` · Kategori `Hybrid` · Mode `Graded`
> **Skor lokal (18 run):** `Q 83.9 / S 99.4 / E 80.1 / K 80.0 → 84 (AB)`

Form Strategy Card meminta jawaban "dengan kata-katamu sendiri", dan jawaban ini dicocokkan dengan kode pada ujian lisan. Teks di bawah adalah draf. Baca, pahami, lalu sesuaikan dengan bahasamu sebelum ditempel. Angka dan nama fungsi di dalamnya sudah sesuai dengan isi `track_b_v1.py`.

---

## 1. Ide utama algoritma

Hybrid: surrogate terkalibrasi + Simulated Annealing (0 FE) + local search pada evaluator.

Masalah utama soal ini adalah `est_length` meleset dari durasi aktual. Dari analisis kami, `problem.surrogate()` bawaan meremehkan fitness 13–31% di 6 public instance. Karena itu kami tidak langsung mengoptimasi surrogate bawaan. Kami membangun surrogate yang lebih jujur dulu:

1. **Kalibrasi panjang task tanpa FE.** File `calibration.json` di soka-kit memuat model galat estimasi (kuantil rasio `est/length` per 20 bin). Kami menemukan bahwa bin itu ditentukan oleh peringkat panjang task di dalam instance. Kami mensimulasikan generator tersebut pada `est_length` instance sendiri, lalu mendapat perkiraan mean dan variance panjang aktual per task (`build_length_model`). Galat fitness surrogate turun menjadi 0.2–2.7%. Langkah ini hanya memakai data publik, jadi tidak overfit ke public instance.
2. **Moment surrogate.** Setiap task dianggap acak `(mean, variance)`. Waktu selesai di antrean VM dihitung sebagai jumlah mean dan variance, sehingga SLA menjadi peluang terlambat dan ekspektasi tardiness, bukan 0/1 kaku. Completion VM ditambah `κ·sd` karena makespan aktual (maksimum dari beban yang tidak pasti) cenderung lebih besar daripada perkiraan.
3. **Adaptive Simulated Annealing (0 FE)** dengan move relocate, swap, dan geser urutan, serta evaluasi delta O(n/m). Suhu disetel otomatis dari rasio penerimaan, dan task besar lebih sering dipilih. Di awal kami memakai "makespan halus" agar SA tidak terjebak saat banyak VM berimpit di makespan (sering terjadi di SDSC/Synthetic yang heavy-tail).
4. **Local search pada evaluator resmi** untuk mengoreksi sisa galat model.

Kenapa cocok: dengan panjang aktual, optimizer kami mencapai Q 96–99. Artinya sisa gap berasal dari ketidakpastian estimasi, dan itu yang diserang oleh kalibrasi dan local search berbasis FE.

## 2. Pemakaian evaluation budget dan surrogate

- **Tahap 0 FE (±36% CPU):** 4 run SA pada varian model (sd 1.0/κ 1, sd 0.5/κ 2, sd 0, dan smoothing lebih lemah). Surrogate dipanggil ratusan ribu kali di sini tanpa FE.
- **Warm start: 5 FE**, yaitu 4 hasil SA + EDD-MCT dievaluasi dalam 1 batch. Yang terbaik menjadi incumbent, sehingga checkpoint 10% FE sudah bagus.
- **Local search, 1 batch per iterasi:**
  - Bangkitkan `10·k` tetangga incumbent dan nilai semuanya dengan surrogate (gratis).
  - Kirim `k` kandidat ke `evaluate()`: `k = 6 FE/iterasi` di tier tight (4 terbaik menurut surrogate + 2 acak) dan `k = 12 FE/iterasi` di tier normal (8 + 4). Kandidat acak dipakai untuk menembus titik buta surrogate.
  - Terima kandidat dengan fitness resmi terkecil. Bila fitness sama (dibulatkan 4 angka penting), pilih yang lebih baik menurut surrogate.
  - Move membaik yang menyentuh VM berbeda digabung dan dievaluasi dengan +1 FE.
- **FE dedup cache:** hash `(assign, prio)` dicatat, sehingga jadwal yang sama tidak pernah dievaluasi dua kali.
- **Saat macet 25 batch:** "Thompson kick". Ambil sampel panjang task dari posterior, optimasi ulang singkat, lalu 1 FE. Kick dimatikan setelah 5 kali gagal berturut-turut.
- **Guard:** berhenti di 75% `cpu_limit_s` (`time.process_time()`) atau 80% `time_limit_s` (wall-clock). `BudgetExhausted` ditangkap dan solusi terbaik yang pernah dievaluasi resmi dikembalikan.

## 3. Penanganan deadline (SLA), cost cap, dan RAM

- **RAM:** semua konstruksi dan move hanya memilih VM dari `problem.eligible_vms(i)`. Task yang hanya punya 1 VM eligible tidak pernah dipindah, jadi semua jadwal feasible.
- **Deadline/SLA:**
  - Task yang masuk ke VM disisipkan di posisi EDD (sebelum task pertama dengan deadline lebih besar).
  - Ada move geser urutan dalam VM, termasuk mendorong task panjang yang memblokir ke ekor antrean.
  - Surrogate menghitung P[terlambat] dan E[tardiness], sehingga task yang mepet deadline sudah terhindari sejak tahap 0 FE.
  - Di local search ada operator rescue: task yang diprediksi terlambat dipindah ke VM lain yang lebih cepat atau lebih ringan.
- **Cost cap & deadline global:** penalti `λ·(cost − cost_max)/cost_max` dan `λ·(M − deadline_s)/deadline_s` dimasukkan ke surrogate. Bila estimasi biaya > 98% `cost_max`, operator repair memindahkan task dari VM dengan tarif per MI tertinggi ke VM termurah yang eligible.

## 4. Deklarasi penggunaan AI generatif

**Memakai AI.** Isi bagian ini dengan jujur dan sesuai kenyataan. Contoh kerangka:

> Kami memakai Claude (Anthropic, lewat Claude Code) untuk: menganalisis `calibration.json` dan data public instance, merancang dan menulis sebagian besar kode `track_b_v1.py` (model kalibrasi, moment surrogate, SA, local search), serta menjalankan benchmark lokal. Yang kami lakukan/pahami sendiri: … *(tulis bagian yang benar-benar kamu cek, ubah, atau uji sendiri, mis. menjalankan benchmark, memeriksa rumus fitness terhadap `oracle.py`, memilih parameter, dsb.)*

Centang "Kami memahami setiap bagian kode ini…" hanya setelah kamu bisa menjelaskan alur `solve()`. Lihat checklist Ujian Lisan di `SSOT.md` §8C.
