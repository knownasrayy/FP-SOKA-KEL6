# MATERI DOSEN (Minggu 12 & 15) DIKAITKAN KE KODE KITA + TABEL HASIL

## A. Minggu 12 — Hybrid Task Scheduling

**Tiga bagian dasar:**
- **Heuristik** memberi jadwal awal dalam sekejap.
- **Metaheuristik** menjelajah lebih luas daripada aturan rakus (greedy).
- **Local search** memperbaiki VM (Virtual Machine) yang jadi penghambat.

| Pendekatan | Kata materi | Di kode kita |
|---|---|---|
| Heuristik | Aturan praktis, 1 jalur, keputusan tidak diubah lagi; cepat, hasil selalu sama | `build_initial_starts` L708: 6 jadwal awal EDD-MCT, LPT-MCT, SPT-MCT, CG-bal, CG-cost, min_cost |
| Metaheuristik | Mencoba banyak calon berulang-ulang, ada unsur acak | `run_sa` L1113 (SA, Simulated Annealing) |
| Local search | Pindah/tukar kecil; bisa terjebak di solusi "lumayan" | Perapian `deterministic_twin_polish` L1161, perbaikan tahap 4 L1464 |
| Hybrid | Gabungan; mulai dari jadwal heuristik, lalu jelajah + perbaikan | Seluruh `solve()` L1279 |

Singkatan pada tabel:
- EDD = Earliest Due Date (deadline terdekat dulu);
- MCT = Minimum Completion Time (VM yang paling cepat menyelesaikan);
- LPT/SPT = Longest/Shortest Processing Time first;
- CG = Composite Greedy (greedy dengan skor gabungan).

**Taksonomi Talbi (cara menggabungkan algoritma):**
- **HRH** (High-level Relay Hybrid): algoritma utuh dijalankan **berurutan**; hasil A jadi masukan B.
- **HTH** (High-level Teamwork Hybrid): algoritma utuh berjalan **bersamaan** dan saling tukar solusi.
- **LRH** (Low-level Relay Hybrid): satu algoritma **memanggil prosedur lain di setiap langkahnya**.
- **LTH** (Low-level Teamwork Hybrid): operator algoritma lain jadi bagian dari populasi (contoh: memetic).

→ **Kita termasuk HRH:** heuristik → SA → perapian → local search, berurutan.
→ Ada unsur **LRH**: di dalam langkah SA kadang dipanggil Moore-Hodgson (L1090–1095).

**Lima pola hybrid:**
- **A.** Heuristik + heuristik (tidak memenuhi syarat tugas).
- **B.** Heuristik → metaheuristik: jadwal heuristik dipakai sebagai titik awal (*seeding*). Cepat konvergen, tapi bisa terlalu cepat puas.
- **C.** Metaheuristik + metaheuristik (GA-PSO, GA-SA, …).
- **D.** Memetic: GA (Genetic Algorithm) + local search di setiap anak. Hasil bagus, tapi **butuh sangat banyak evaluasi**.
- **E.** Hyper-heuristic: Q-learning memilih heuristik mana yang dipakai.

→ **Kita paling dekat pola B + local search.** SA dimulai dari jadwal heuristik terbaik (L1334–1335, L1416–1430).
→ **Kenapa bukan memetic (D)?**
- Di materi, memetic butuh 12.929 evaluasi dibanding 372 untuk GA + seeding. Jatah kita hanya 1.500–20.000 FE (Function Evaluation).
- Jadi perbaikan yang "mahal" kita lakukan di **model tiruan sendiri (gratis)**, bukan di evaluator.

**Checklist eksperimen adil (materi) → bukti kita:**
- **Ablasi** (uji satu-satu fitur): setiap fitur ditambah per putaran dan diukur efeknya (#161 → putaran 1 → 2 → 6 → final; lihat dokumen 04 §3B).
- **Jatah setara:** semua versi diuji dengan jatah FE resmi yang sama.
- **Banyak run:** lokal 18 run (6 soal × 3 seed), server 27 run. Kestabilan dilaporkan sebagai CV (Coefficient of Variation) 0,04–0,18%.
- **Metrik lengkap:** fitness memuat makespan, biaya, ketimpangan (DI), keterlambatan (SLA), dan penalti; nilai Q/S/E/K dilaporkan terpisah.
- **Waktu penjadwal ikut dihitung:** program berhenti di 80% batas waktu hitung (CPU) dan 90% waktu nyata (L57–58), dan ukuran kiriman menyesuaikan sisa waktu (L1495–1507).

**Kunci jawaban kuis minggu 12 (bisa ditanya ulang):**
1. GA kalah dari Min-Min → **B**: populasi awal acak dan jumlah generasi terbatas.
2. Local search di setiap anak GA → **D**: LTH (memetic).
3. Memetic vs GA murni sudah adil? → **B**: belum, jumlah evaluasinya beda jauh.
4. Makespan turun 1% tapi waktu 8× lebih lama → **C**: tergantung; analisis untung-ruginya dan uji signifikansinya.

## B. Minggu 15 — Riset vs industri: siapa yang dipakai?

- **Industri memakai heuristik.** Kubernetes `kube-scheduler` (dipakai 82% pengguna container) bekerja dengan cara: **saring node yang tidak layak → beri skor → pilih yang tertinggi**.
  - Mirip kode kita: `eligible_vms` (saring berdasarkan RAM) → pilih VM yang terbaik.
- **ML (Machine Learning) dipakai sebagai *peramal*, bukan yang menaruh task:**
  - Google Autopilot meramal kebutuhan CPU/RAM; sumber daya yang terbuang turun dari 46% ke 23%.
  - Azure Resource Central meramal perilaku VM.
  - **Ini sama dengan ide kita:** bagian "meramal/mengukur durasi" (kalibrasi + pengukuran + model tiruan) dipisah dari bagian "menaruh task" (heuristik + SA + local search).
- **DRL** (Deep Reinforcement Learning, misalnya Decima): ≥ 21% lebih baik dari heuristik, tapi masih tahap riset.
- **Metaheuristik:** belum ada laporan publik dipakai sebagai penjadwal utama skala besar di industri, walaupun populer di riset. Karena itu waktu jalannya harus dihitung; kita punya pembatas waktu CPU/wall.

## C. HASIL RESMI SERVER #203 (9 soal rahasia × 3 seed)

Keterangan nama soal: **H** = Hidden (rahasia).
- **G** = GoCJ (Google Cloud Jobs);
- **R** = data buatan (synthetic);
- **S** = SDSC (San Diego Supercomputer Center).

"Ketat" = jatah FE sedikit (≤ 8 per task).

| Soal | Jenis · jumlah task/VM · jatah | Q (kualitas) | Nilai | Catatan |
|---|---|---|---|---|
| H-G1 | GoCJ · 300/20 · 1.500 ketat | 99,17 | **98,55** | tertinggi |
| H-G2 | GoCJ · 600/40 · 12.000 | 98,67 | 97,00 | |
| H-G3 | GoCJ · 1000/64 · 20.000 | 98,92 | 96,01 | |
| H-R1 | Buatan · 500/32 · 2.500 ketat | 96,69 | **93,81** | terendah: banyak task kecil yang tidak terukur |
| H-R2 | Buatan · 800/52 · 16.000 | 99,44 | 97,48 | task RAM besar kini terukur (3 tingkat) |
| H-R3 | Buatan · 1000/64 · 5.000 ketat | 96,22 | 94,74 | banyak task + jatah ketat |
| H-S1 | SDSC · 300/20 · 6.000 | 96,50 | 94,56 | ukuran task sangat beragam |
| H-S2 | SDSC · 600/40 · 3.000 ketat | 99,10 | 94,94 | K ≈ 71 (deadline bentrok) |
| H-S3 | SDSC · 1000/64 · 20.000 | 98,50 | 96,12 | |
| **Rata-rata** | | **98,13** | **95,91 → 96** | S 100 · E 97,63 · K 82,60 |

**Dibanding #161:** menang di **9 dari 9 soal**, naik 4,13 poin (91,78 → 95,91).

**Lokal (6 soal latihan × 3 seed):** Q 99,1 · S 100 · E 98,5 · K 82,2 → **97**. Selisih antar-seed 0,04–0,18%.

**5 uji ekstrem, semua lolos tanpa penalti:**
- 1000 task.
- Jatah sangat ketat.
- Ada batas biaya: cadangan 0,3% membuat penalti 0.
- Tanpa deadline.
- Kecepatan VM dibuat meleset ±16%: model meleset 25,5%, terdeteksi, lalu pengaman aktif.
