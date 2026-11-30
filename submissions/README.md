# Submissions — Arsip Solver Siap Upload & Strategy Card (Kelompok C-6)

Folder ini menyimpan setiap versi berkas `.py` mandiri (maks. `1 MB`, 1 berkas) yang di-upload ke **SOKA Judge** beserta dokumen **Strategy Card** pendampingnya.

## Konvensi Penamaan

- Solver: `v01_<nama_algoritma>.py`
- Strategy Card: `v01_<nama_algoritma>_strategy.md`

## Checklist Sebelum Upload Graded (Mengacu `SSOT.md` §7)

1. Lulus 18 run lokal (`python3 tools/benchmark.py submissions/vXX_<algo>.py`) dengan `status=OK`, `feasible=True`, dan `wall_s` aman di bawah `0.80 * cpu_limit_s`.
2. Lulus minimal 1× **Test run** di server (tidak ada output ke `stdout`, hanya `stderr`).
3. Nama algoritma unik & tidak melanggar **Aturan Top 10** (kemiripan kode < 60% dengan tim lain di Top 10 leaderboard gabungan).
4. Berkas `vXX_<algo>_strategy.md` sudah terisi lengkap (ide algoritma, pemakaian budget FE & surrogate, penanganan deadline/cost cap/RAM, dan deklarasi AI).
5. Catat hasil skor lokal & server ke tabel **Log Eksperimen Bersama** di [`../SSOT.md`](../SSOT.md).
