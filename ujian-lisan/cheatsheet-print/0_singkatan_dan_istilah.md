# DAFTAR SINGKATAN & ISTILAH — dengan bahasa sederhana

> Kalau dosen bertanya "maksudnya apa?", baca kolom **Arti sederhana**. Kalau masih diminta "jelaskan lagi", pakai **analogi** atau bagian **Penjelasan berlapis** di bawah.

## A. Singkatan

### Tentang soal / penjadwalan

| Singkatan | Kepanjangan | Arti sederhana |
|---|---|---|
| **VM** | Virtual Machine | "Komputer sewaan" di cloud yang menjalankan task |
| **PE** | Processing Element | Jumlah inti CPU (core) di satu VM. 1 PE = bisa 1 task sekaligus; 2 PE = 2 task sekaligus |
| **CPU** | Central Processing Unit | Prosesor; juga dipakai untuk "waktu hitung" solver kita |
| **RAM** | Random Access Memory | Memori VM. Task butuh RAM minimal tertentu, jadi tidak semua VM boleh dipakai |
| **MIPS** | Million Instructions Per Second | Kecepatan VM (juta instruksi per detik) |
| **MI** | Million Instructions | "Panjang" pekerjaan sebuah task. Durasi = MI ÷ MIPS |
| **SMALL / MEDIUM / LARGE / XLARGE** | Tipe VM | SMALL 1 core 500 MIPS 1 GB · MEDIUM 1 core 1000 MIPS 2 GB · LARGE 2 core 1000 MIPS 4 GB · XLARGE 2 core 2000 MIPS 8 GB |
| **M** | Makespan | Waktu selesai task yang paling terakhir, yaitu "kapan semua pekerjaan beres" |
| **Mn, Cn** | Makespan norm, Cost norm | Angka pembagi supaya makespan dan biaya punya skala yang sebanding |
| **C** | Cost | Total biaya sewa VM |
| **DI** | Degree of Imbalance | Seberapa timpang pembagian beban antar-VM (0 = rata sempurna) |
| **B** | Busy / beban per core | Total waktu kerja VM dibagi jumlah core-nya |
| **SLA** | Service Level Agreement | Janji waktu selesai (deadline) tiap task. Nilai SLA = seberapa banyak dan seberapa lama task telat |
| **λ (lambda)** | Pengali penalti | Bernilai 3: pelanggaran batas global (deadline total, plafon biaya) dihukum 3× |
| **est_length** | Estimated length | Perkiraan panjang task dari pengirim; **sering meleset** |

### Tentang judge / penilaian

| Singkatan | Kepanjangan | Arti sederhana |
|---|---|---|
| **FE** | Function Evaluation | **1 kali "bertanya" ke evaluator resmi** berapa nilai fitness sebuah jadwal. Jumlahnya dibatasi (budget) |
| **Budget** | Jatah FE | Misalnya 1.500–20.000 kali tanya per instance |
| **Fitness (F)** | Nilai kualitas jadwal | Makin **kecil** makin bagus |
| **Q** | Quality | Seberapa bagus fitness akhir dibanding patokan (bobot 60%) |
| **S** | Stability / Consistency | Seberapa mirip hasil antar-seed (bobot 10%) |
| **E** | Efficiency | Seberapa cepat solusi bagus didapat: dicek saat FE terpakai 10%, 25%, 50% (bobot 15%) |
| **K** | Kepatuhan / Compliance | Seberapa patuh pada deadline dan batas (bobot 15%) |
| **CV** | Coefficient of Variation | Simpangan ÷ rata-rata, dalam %. Kecil = hasil stabil |
| **CPMK** | Capaian Pembelajaran Mata Kuliah | CPMK-1 = K (metrik & batasan), CPMK-2 = E (pakai simulator), CPMK-3 = Q + S (optimasi) |
| **BKS / A0–A3** | Best Known Solution / patokan | Titik acuan nilai Q: A3 (terbaik diketahui) → 100, A2 (GA) → 80, A1 (heuristik) → 50, A0 (acak) → 10 |
| **Rbest / R1 / R0** | Patokan kepatuhan | Untuk K: paling patuh → 100, heuristik terbaik → 50, acak → 0 |
| **Seed** | Benih acak | Angka awal pengacak. Server menjalankan 3 seed per instance |
| **Instance** | Satu soal | Misalnya H-G1. Hidden (H) = soal rahasia server, Public (P) = soal latihan |
| **H-G / H-R / H-S** | Hidden GoCJ / Hidden R (sintetis) / Hidden SDSC | Keluarga data: GoCJ = Google Cloud Jobs, SDSC = San Diego Supercomputer Center (log superkomputer asli), R/SYN = data buatan (synthetic) |
| **P-G-N, P-G-T** | Public-GoCJ-Normal / Tight | Normal = budget FE longgar, Tight = budget FE ketat |
| **CloudSim Plus** | Simulator cloud | Simulator resmi yang memverifikasi hasil di server |
| **gVisor** | Sandbox server | "Kotak pengaman" tempat solver dijalankan; komunikasinya agak lambat |
| **JSON / IPC** | JavaScript Object Notation / Inter-Process Communication | Format teks pesan dan cara solver "mengobrol" dengan judge |
| **stdlib** | Standard library | Pustaka bawaan Python (tanpa install numpy dll.) |

### Tentang algoritma

| Singkatan | Kepanjangan | Arti sederhana |
|---|---|---|
| **SA** | Simulated Annealing | Pencarian yang kadang mau menerima langkah lebih jelek supaya tidak terjebak, lalu makin lama makin pilih-pilih |
| **LS** | Local Search | Perbaikan kecil-kecilan di sekitar solusi yang sudah ada (pindah atau tukar task) |
| **MH** | Moore-Hodgson | Cara mengurutkan antrean 1 VM supaya **jumlah task telat paling sedikit** |
| **EDD** | Earliest Due Date | Urutkan task dari deadline paling dekat |
| **MCT** | Minimum Completion Time | Taruh task di VM yang membuatnya **paling cepat selesai** |
| **LPT** | Longest Processing Time first | Task paling panjang dikerjakan/ditempatkan dulu |
| **SPT** | Shortest Processing Time first | Task paling pendek dulu |
| **CG** | Composite Greedy | Greedy yang skornya gabungan (makespan + biaya + beban + telat) |
| **Greedy** | Rakus | Selalu ambil pilihan terbaik saat itu, tanpa memikirkan efek ke belakang |
| **Heuristik** | Aturan praktis | Cara cepat menyusun 1 solusi tanpa revisi |
| **Metaheuristik** | Strategi pencarian umum | Mencoba banyak solusi berulang-ulang, biasanya ada unsur acak |
| **Hybrid** | Gabungan | Gabungan heuristik + metaheuristik + local search |
| **GA / PSO / ACO** | Genetic Algorithm / Particle Swarm Optimization / Ant Colony Optimization | Metaheuristik berbasis populasi (meniru evolusi, kawanan burung, semut) |
| **GWO / WOA / DE** | Grey Wolf Optimizer / Whale Optimization Algorithm / Differential Evolution | Metaheuristik populasi lain di materi |
| **VNS** | Variable Neighborhood Search | Local search yang berganti-ganti jenis langkah |
| **HRH / HTH / LRH / LTH** | High-level Relay / High-level Teamwork / Low-level Relay / Low-level Teamwork Hybrid | Taksonomi Talbi: cara menggabungkan algoritma (berurutan atau paralel; utuh atau disisipkan) |
| **ML / DRL** | Machine Learning / Deep Reinforcement Learning | Pembelajaran mesin / belajar dari coba-coba dengan jaringan saraf |
| **Digital Twin / Twin** | "Kembaran digital" | Model tiruan evaluator yang kita buat sendiri, untuk menilai jadwal **gratis tanpa FE** |
| **Surrogate** | Model pengganti | Sama dengan Digital Twin: penilai perkiraan yang murah |
| **Probe** | Jadwal uji | Jadwal khusus yang dikirim hanya untuk **mengukur** durasi task |
| **Ballast** | Pemberat | Task-task yang ditumpuk di 1 VM supaya VM itu pasti yang paling lama |
| **Newton** | Metode Newton-Raphson | Cara mencari angka yang cocok dengan menebak lalu membetulkan tebakan berulang-ulang |
| **Empirical-Bayes** | Perkiraan awal dari data | Tebakan awal durasi berdasarkan statistik data lama (tabel kalibrasi) |
| **Prior** | Tebakan awal | Perkiraan durasi sebelum diukur |
| **Quantum** | Satuan pembulatan | Langkah terkecil angka fitness setelah dibulatkan 4 angka penting (misalnya 0,001) |
| **2-opt swap** | Tukar 2 | Menukar 2 task antar 2 VM sekaligus |
| **Plateau walk** | Jalan di dataran | Tetap bergerak saat nilai evaluator sama persis karena pembulatan |
| **Combo** | Gabungan langkah | Beberapa langkah bagus digabung jadi 1 lompatan |
| **Pareto** | Pilihan seimbang | Memilih trade-off antara fitness dan keterlambatan |
| **Φ (Phi)** | Skor seleksi akhir | Φ = fitness + 0,26 × perkiraan SLA |
| **mgap** | model gap | Selisih % antara nilai model kita dan nilai evaluator asli |
| **O(1), O(n/m)** | Notasi kecepatan | O(1) = langsung, tidak tergantung jumlah data. O(n/m) = sebanding dengan isi 1 VM saja |
| **L123** | Line 123 | Baris ke-123 di file kode |

---

## B. Penjelasan berlapis (kalau dosen minta "jelaskan lagi")

**1. Kenapa harus mengukur durasi?**
- *Inti:* tebakan durasi (`est_length`) sering salah, jadi jadwal yang disusun dari tebakan juga salah.
- *Lebih jelas:* ibarat membagi pekerjaan ke 40 tukang tapi perkiraan lama kerjanya meleset 3×. Hasilnya ada tukang yang kelamaan dan ada yang menganggur.
- *Bukti:* waktu durasinya diganti durasi asli, kualitas (Q) langsung 96–99.

**2. Bagaimana mengukur kalau evaluator cuma memberi 1 angka?**
- *Inti:* kita sengaja membuat 1 VM jadi yang paling lama, lalu menaruh 1 task di situ. Kenaikan nilai fitness = efek task itu saja.
- *Analogi:* menimbang 1 apel dengan cara menimbang keranjang dulu, lalu keranjang + apel. Selisihnya = berat apel.
- *Detail:* VM uji diberi "pemberat" (ballast) supaya pasti paling lama. Dari selisih nilai, durasi dihitung balik dengan metode Newton (tebak → cek → betulkan, 5 kali).

**3. Apa itu Empty-Anchor (`z_empty`)?**
- *Inti:* satu VM sengaja dikosongkan saat mengukur.
- *Kenapa:* rumus ketimpangan (DI) memakai "VM paling ringan". Kalau VM paling ringan berganti-ganti saat diukur, hitungannya kacau. Kalau ada VM kosong, yang paling ringan **selalu** dia (beban 0), jadi hitungan stabil.
- *Analogi:* memakai titik nol yang tetap saat mengukur.
- *Catatan:* hanya dipakai di jadwal uji, **bukan** di jadwal akhir.

**4. Kenapa 3 tingkat VM uji (3-tier)?**
- Task yang butuh RAM besar tidak boleh masuk VM kecil, jadi perlu VM uji di setiap ukuran RAM.
- VM lambat (SMALL) membuat selisih nilai lebih besar, jadi pengukurannya lebih tajam.

**5. Apa itu Digital Twin?**
- *Inti:* kalkulator tiruan evaluator yang kita buat sendiri.
- *Kenapa:* tanya evaluator dibatasi (FE terbatas), sedangkan tanya kalkulator sendiri gratis dan cepat.
- *Kenapa cepat:* kalau hanya 1–2 VM yang berubah, hanya VM itu yang dihitung ulang. VM lain tetap memakai hasil sebelumnya.

**6. Apa itu Simulated Annealing?**
- *Inti:* coba ubah jadwal sedikit. Kalau lebih bagus, ambil. Kalau lebih jelek, **kadang** tetap diambil.
- *Kenapa mau menerima yang jelek:* supaya bisa keluar dari "lembah kecil" dan menemukan lembah yang lebih dalam.
- *Analogi:* logam dipanaskan lalu didinginkan pelan-pelan. Awalnya "panas" (bebas bergerak), lama-lama "dingin" (hanya menerima perbaikan).

**7. Apa itu Moore-Hodgson?**
- *Inti:* urutkan task menurut deadline. Kalau ada yang bakal telat, buang task **terlama** ke belakang antrean.
- *Kenapa task terlama:* satu task panjang yang dikorbankan bisa menyelamatkan beberapa task pendek, jadi jumlah yang telat paling sedikit.

**8. Apa itu Two-Phase SLA (2.8 / 4.5)?**
- *Inti:* tahap 1 "terlalu peduli deadline" (bobot SLA dibesarkan 2,8× atau 4,5×) supaya SA berani merombak demi mengurangi task telat. Tahap 2 bobot diturunkan lagi (1,75×) untuk merapikan makespan dan keseimbangan.
- *Kenapa:* jumlah task telat itu bilangan bulat (berubah meloncat). Dengan bobot normal, SA ragu melewati "anak tangga" itu.

**9. Kenapa E (Efficiency) tinggi?**
- *Inti:* E dicek saat FE terpakai 10%, 25%, 50%. Kita memastikan jadwal bagus **sudah dikirim sebelum titik 10%**.

**10. Apa itu seleksi akhir Φ?**
- *Inti:* di akhir kita boleh memilih jadwal yang fitness-nya sedikit lebih jelek (maks 1,05%) **asal** jumlah task telatnya jauh lebih sedikit.
- *Kenapa:* nilai K (kepatuhan, 15%) ikut naik. Pengorbanan Q-nya kecil.

**11. Apa itu plateau walk?**
- *Inti:* evaluator membulatkan nilai ke 4 angka. Jadi dua jadwal bisa tampak "sama" padahal yang satu sedikit lebih baik. Jika model kita bilang lebih baik, kita tetap pindah ke jadwal itu.

**12. Kenapa S = 100 (hasil stabil)?**
- Tebakan awal memakai seed tetap.
- Durasi hasil ukur sama di setiap run.
- Perbaikan akhir (polish) tidak memakai acak.

Jadi 3 seed berakhir di jadwal yang hampir sama, dengan selisih rata-rata cuma 0,12%.
