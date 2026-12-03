# Submissions — Arsip Solver Siap Upload & Strategy Card (Kelompok C-6)

Folder ini menyimpan setiap versi berkas `.py` mandiri (maks. `1 MB`, 1 berkas) yang siap di-upload ke **SOKA Judge** beserta dokumen **Strategy Card** pendampingnya.

## Daftar Paket Submission

| Versi | Berkas Solver | Strategy Card | Nama Algoritma (Form) | Kategori | Skor Lokal 18 Run (`Q / S / E / K → Nilai`) | Status Server |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`v01`** *(Lock-In 04 Des)* | [`v01_mhs_cal_hybrid_c6.py`](./v01_mhs_cal_hybrid_c6.py) *(67 KB, stdlib)* | [`v01_mhs_cal_hybrid_c6_strategy.md`](./v01_mhs_cal_hybrid_c6_strategy.md) | `MHS-CalHybrid-C6` | `Hybrid` | `86.6 / 100.0 / 84.3 / 78.8 → 86 (Grade A)` | Siap Test run & Lock-In **04 Des 00:00 WIB** |

## Panduan Cepat Upload Lock-In (`04 Des 00:00 WIB`)

1. Buka [Submit SOKA Judge](https://soka.it-its.id/c/hybrid-2026/submit).
2. *(Opsional/Disarankan sebelum 00:00)* Uji 1× mode **Test run** pada `P-G-T` untuk melihat log `[MHS-CalHybrid-C6]` di `stderr` berjalan bersih.
3. Mulai **04 Des 2026 00:00 WIB**, upload [`v01_mhs_cal_hybrid_c6.py`](./v01_mhs_cal_hybrid_c6.py):
   - **Nama algoritma:** `MHS-CalHybrid-C6`
   - **Kategori:** `Hybrid`
   - **Mode:** `Graded`
   - **Strategy Card:** salin langsung teks dari [`v01_mhs_cal_hybrid_c6_strategy.md`](./v01_mhs_cal_hybrid_c6_strategy.md).
4. Setelah selesai dinilai, catat skor resmi server (`Q / S / E / K → Nilai`) ke tabel **Log Eksperimen Bersama** di [`../SSOT.md`](../SSOT.md).

## Checklist Sebelum Upload Graded (Mengacu `SSOT.md` §7)

- [x] Lulus 18 run lokal (`python3 tools/benchmark.py submissions/v01_mhs_cal_hybrid_c6.py --jobs 4`) — `Nilai 86 (Grade A)`, `S=100.0`, 100% FE terpakai.
- [x] Lulus stress-test hidden-instance (`n=1000/m=64/20k FE`, `cost_max` + `deadline_s` + RAM `512–8192 MB`, dan `deadline=None`) — `feasible=True`, `penalty=0.0`.
- [x] Ukuran berkas `68,926 B` (<< `1 MB`), pure Python stdlib, `stdout` steril (log hanya ke `sys.stderr`).
- [x] Strategy Card lengkap & jujur tersedia di [`v01_mhs_cal_hybrid_c6_strategy.md`](./v01_mhs_cal_hybrid_c6_strategy.md).
- [ ] Uji 1× **Test run** di server saat Chrome terbuka, lalu kirim **Graded Lock-In** mulai `04 Des 00:00 WIB`.
