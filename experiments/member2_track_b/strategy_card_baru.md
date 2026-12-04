# Surrogate-Assisted + Simulated Annealing + Local Search
-Ide utama algoritma: heuristic/metaheuristic/hybrid apa, dan kenapa cocok untuk soal ini?
- ada 3 heuirstik yg digunakan karena SLA berbobot 30% dan vm heterogen, sehingga task yang mepet deadline didahulukan dan ditaruh di vm tercepat yang ram nya cukup. karena heuristik ini mengabaikan biaya dan keseimbangan beban, hasilnya kami perbaiki dengan simulated annealing. kenapa cocok karena FE terbatas jd memakai surrogate agar FE tidak terpotong.  karena fitness ada banyak jadi simulated annealing yang bikin pencarian tidak mudah terjebak. dan local search yang menggunakan evaluator asli memastikan  hasil yg bagus di durasi task asli.

-Bagaimana kalian memakai evaluation budget dan surrogate? (kapan memanggil evaluator, berapa FE per iterasi)
- memanggil evaluator sekali setelah hasil SA. lalu di local search baru dievaluasi berulang. berapa FE per iterasinya ...

-Bagaimana kalian menangani deadline (SLA), cost cap, dan constraint RAM?
-constraint ram menyesuaikan task, jadi task mesti ditempatkan di vm yang ram nya sesuai. SLA selalu dievaluasi artinya task dengan deadline ddekat akan masuk queue dulu surrogate menghitung keterlambatan dan SA menantisipasi jadwal yang membuat banyak task terlambat termasuk pas dengan deadline (jadi lebih baik yang punya sisa waktu). task yang diperkirakan terlambat ini akan didahulukan atau dipindah ke vm lain. kemudian cost cap ditambahkan sebagai penalti, kalau perkiraan task  mendekati cost max maka task dipindah ke vm yang lebih murah tapi tetap mencukupi



# v3 — MeasuredSA-LS-C6 (track_b_v3.py)
> Kategori: Hybrid. Penanda [SC-1], [SC-2], [SC-3] di komentar kode menunjuk ke jawaban di bawah.

-Ide utama algoritma: heuristic/metaheuristic/hybrid apa, dan kenapa cocok untuk soal ini?
- Hybrid: heuristik + pengukuran durasi task + Simulated Annealing + local search. Masalah utama soal ini adalah durasi task (est_length) yang meleset dari durasi asli, terutama task besar. Dari percobaan kami, kalau SA diberi durasi asli hasilnya hampir optimal, jadi yang membuat skor tertahan bukan algoritma pencariannya tapi durasi yang salah. Karena itu algoritma kami bekerja dalam tiga langkah. Pertama, kami membuat jadwal awal dari 3 heuristik (EDD+MCT: deadline terdekat dulu karena SLA berbobot 30%; SPT+MCT: task terpendek dulu ala Min-Min; LPT+MCT: task terpanjang dulu ala Max-Min). Yang terbaik menurut surrogate kami perbaiki sebentar dengan SA. Kedua, durasi asli task-task besar kami ukur lewat evaluator. Ketiga, SA dijalankan ulang memakai durasi yang sudah diukur, lalu hasilnya disempurnakan dengan local search memakai evaluator asli. Kenapa cocok: SA mencari dengan murah di surrogate (gratis) dan tidak mudah terjebak meskipun fitness punya banyak tujuan, pengukuran membuat surrogate akurat, dan local search memastikan hasil bagus di durasi asli.

-Bagaimana kalian memakai evaluation budget dan surrogate? (kapan memanggil evaluator, berapa FE per iterasi)
- Tahap 1 (0 FE): perkiraan durasi dikoreksi dengan tabel kalibrasi soka-kit, lalu 3 heuristik dan SA singkat berjalan di surrogate.
- Tahap 2 (ukur durasi, maksimal 20% budget di tier tight dan 10% di tier normal): jadwal awal dievaluasi dulu (1 FE) supaya sejak awal sudah ada solusi yang layak. Lalu kami membuat jadwal dasar dengan satu "VM pengukur" (VM 1 PE) yang diberi beban tambahan sampai pasti selesai paling akhir (1.3x VM lain), dievaluasi 1 FE. Untuk tiap task besar, task itu ditaruh di ujung antrean VM pengukur (atau dikeluarkan kalau sudah di sana), dievaluasi 1 FE per task. Karena makespan = waktu selesai VM pengukur, selisih fitness dengan jadwal dasar sebanding dengan durasi task itu. Selisih ini kami balik jadi durasi memakai surrogate (metode Newton). Hasil ukur hanya dipakai kalau selisihnya minimal 5 langkah pembulatan fitness (4 angka penting); kalau tidak, tetap memakai perkiraan lama.
- Tahap 3 (0 FE): 4 run SA dengan durasi hasil ukur, dari titik awal dan setelan surrogate yang berbeda.
- Tahap 4 (4 FE): evaluator dipanggil sekali untuk 4 kandidat SA, dan yang terbaik menjadi solusi utama.
- Tahap 5 (sisa FE): local search. Tiap iterasi 10k tetangga dinilai surrogate (gratis), lalu k kandidat dikirim ke evaluator: k = 6 FE per iterasi (tier tight) atau 12 FE per iterasi (tier normal), sekitar 30% dipilih acak karena surrogate bisa salah. Perubahan diterima hanya kalau fitness resmi membaik. Jadwal yang sama tidak pernah dievaluasi dua kali (disimpan hash-nya). Algoritma berhenti kalau FE habis atau waktu mencapai 75% batas CPU / 80% batas waktu total, lalu mengembalikan solusi terbaik yang pernah dievaluasi.

-Bagaimana kalian menangani deadline (SLA), cost cap, dan constraint RAM?
- RAM: setiap task hanya boleh ditaruh di VM yang RAM-nya cukup (problem.eligible_vms). Aturan ini dipakai di semua tahap: heuristik, SA, local search, dan pemilihan VM pengukur. Jadi semua jadwal pasti valid.
- SLA: task yang masuk ke antrean disisipkan menurut deadline (EDD). Surrogate menghitung peluang terlambat dan perkiraan keterlambatan, sehingga SA menghindari jadwal yang pas-pasan dengan deadline (lebih baik ada sisa waktu). Di local search, task yang diperkirakan terlambat didahulukan di antreannya atau dipindah ke VM lain yang lebih cepat/ringan.
- Cost cap (dan deadline global): pelanggaran dimasukkan sebagai penalti di surrogate (lambda = 3), jadi SA menjauhi jadwal yang melewati batas. Kalau perkiraan biaya melewati 98% cost_max, local search memindahkan task dari VM yang paling mahal per MI ke VM murah yang RAM-nya cukup.
