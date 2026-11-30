# Datasets Mentah & Kalibrasi — Hybrid Task Scheduling 2026

Folder ini berisi dataset workload mentah resmi yang dirujuk oleh [`soka-kit/calibration.json`](../soka-kit/calibration.json) sebagai sumber pembentukan instance pada contest **Hybrid Task Scheduling 2026**.

## Daftar Berkas

| Berkas | Family Contest | Sumber Resmi | Ukuran | SHA-256 (Terverifikasi `calibration.json`) |
| :--- | :--- | :--- | :---: | :--- |
| [`GoCJ_Dataset_1000.txt`](./GoCJ_Dataset_1000.txt) | **GoCJ** (`P-G-*`, `H-G*`) | [Mendeley Data (DOI: 10.17632/b7bp6xhrcd)](https://data.mendeley.com/datasets/b7bp6xhrcd/1) — Altaf Hussain & Muhammad Aleem | 7,413 B | `a4a3fa564c4407a950360650103883434de88234fc51de39ac46e85ebbd98628` |
| [`SDSC-SP2-1998-4.2-cln.swf.gz`](./SDSC-SP2-1998-4.2-cln.swf.gz) | **SDSC** (`P-S-*`, `H-S*`) | [Parallel Workloads Archive (HUJI)](https://www.cs.huji.ac.il/labs/parallel/workload/l_sdsc_sp2/index.html) — SDSC IBM SP2 1998 (`4.2-cln`, 43.087 usable jobs) | 1,205,570 B | `e03fe48be50c4ab04d6bb2285296d9c3399e9c1f27ee79b754ad32a14abd9bac` |
| *(Tidak ada file mentah)* | **Synthetic** (`P-R-*`, `H-R*`) | Dibangkitkan secara prosedural oleh generator SOKA | — | — |

## Kegunaan untuk Tim (EDA & Strategi Tanpa Overfitting)

1. **Analisis Distribusi Beban Kerja (EDA):**
   - `GoCJ_Dataset_1000.txt` berisi 1.000 panjang job (MI) berpola *heavy-tailed* ala Google cluster.
   - `SDSC-SP2-1998-4.2-cln.swf.gz` (format Standard Workload Format / SWF) menyimpan kolom **`Run Time` (aktual)** vs **`Requested Time` (estimasi user)** sehingga sangat berguna untuk mempelajari pola *walltime overestimation/underestimation* secara umum tanpa overfitting ke 6 public instance.
2. **Menjalankan Local Judge (`judge.py`):**
   - Untuk menjalankan simulasi lokal, **gunakan file instance di [`../soka-kit/instances/`](../soka-kit/instances/)** (`P-G-N.json`, `P-G-T.json`, `P-R-N.json`, `P-R-T.json`, `P-S-N.json`, `P-S-T.json`) karena `judge.py` memerlukan pasangan file `*.oracle.json` di folder yang sama.
   - Folder [`../Public Instance Untuk Latihan/`](../Public%20Instance%20Untuk%20Latihan/) berisi salinan JSON publik murni (tanpa `.oracle.json`), identik dengan bagian publik di `soka-kit/instances/`.
