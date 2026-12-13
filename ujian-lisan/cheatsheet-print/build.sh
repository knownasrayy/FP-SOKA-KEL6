#!/usr/bin/env bash
# Gabungkan cheatsheet .md menjadi 1 HTML siap print (butuh pandoc).
cd "$(dirname "$0")"
pandoc 0_singkatan_dan_istilah.md 0b_alur_algoritma_step_by_step.md 1_cheatsheet_utama.md 2_kartu_jawaban_20_soal.md 3_konsep_materi_dosen_dan_hasil.md 4_peta_kode_ringkas.md \
  -f gfm -t html5 -s --metadata title="Cheatsheet Ujian Lisan C-6 #203" \
  --css print.css --embed-resources -o CHEATSHEET_PRINT.html
echo "OK -> CHEATSHEET_PRINT.html"
