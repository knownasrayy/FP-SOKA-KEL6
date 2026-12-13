# Submissions — Arsip Solver Siap Upload & Strategy Card (Kelompok C-6)

Folder ini menyimpan seluruh berkas solver `.py` mandiri (maks. `1 MB`, 1 berkas, pure Python stdlib, log hanya ke `sys.stderr`) beserta **Strategy Card** pendampingnya untuk upload ke **SOKA Judge** (`https://soka.it-its.id/c/hybrid-2026/submit`) dan kelengkapan portofolio **Compare Minggu 15** lintas 3 kategori (*Heuristic*, *Metaheuristic*, *Hybrid*).

## Daftar Paket Submission (`v01`–`v06`)

| Versi | Slot `Compare` | Berkas Solver | Strategy Card | Nama Algoritma (Form) | Kategori | Skor Lokal 18 Run (`Q / S / E / K → Nilai`) | Stress-Test (5 Skenario) | Status Server |
| :--- | :---: | :--- | :--- | :--- | :--- | :--- | :---: | :--- |
| **`v01`** *(Lock-In)* | Slot #3 | [`v01_mhs_cal_hybrid_c6.py`](./v01_mhs_cal_hybrid_c6.py) *(67.3 KB)* | [`v01_mhs_cal_hybrid_c6_strategy.md`](./v01_mhs_cal_hybrid_c6_strategy.md) | `MHS-CalHybrid-C6` | `Hybrid` | `86.6 / 100.0 / 84.3 / 78.8 → 86 (A)` | `3/3 OK, pen=0.0` | **`DONE` · Submission #61 (`04 Des 00:50 WIB`) · `83/100 (AB)` (`27/27 ✓ match`)** |
| **`v02`** *(Sub #66)* | Arsip | [`v02_oracle_probe_hybrid_c6.py`](./v02_oracle_probe_hybrid_c6.py) *(97.1 KB)* | [`v02_oracle_probe_hybrid_c6_strategy.md`](./v02_oracle_probe_hybrid_c6_strategy.md) | `OP-CalHybrid-C6` | `Hybrid` | `89.6 / 100.0 / 85.8 / 78.7 → 88 (A)` | `5/5 OK, 100% FE, pen=0.0` | **`DONE` · Submission #66 (`04 Des 03:26 WIB`) · `85/100 (AB)` (`27/27 ✓ match`)** |
| **`v03`** *(Track C)* | Slot #2 | [`v03_sama_ga_c6.py`](./v03_sama_ga_c6.py) *(31.0 KB)* | [`v03_sama_ga_c6_strategy.md`](./v03_sama_ga_c6_strategy.md) | `SAMA-GA-C6` | `Metaheuristic` | **`86.9 / 98.6 / 83.1 / 76.5 → 86 (A)`** *(`CPMK-3=88.6`)* | **`5/5 OK, pen=0.0`** | **Siap Graded Upload** *(tersimpan lokal)* |
| **`v04`** *(Baseline)* | Slot #1 | [`v04_mhs_portfolio_heur_c6.py`](./v04_mhs_portfolio_heur_c6.py) *(31.7 KB)* | [`v04_mhs_portfolio_heur_c6_strategy.md`](./v04_mhs_portfolio_heur_c6_strategy.md) | `MHS-Portfolio-Heur-C6` | `Heuristic` | **`72.9 / 100.0 / 72.9 / 74.5 → 76 (AB)`** *(`52 FE`, `CV=0.00%`)* | **`5/5 OK, 31–53 FE`** | **Siap Graded Upload** *(tersimpan lokal)* |
| **`v05`** *(Track A)* | Arsip | [`v05_tomo_sla_hybrid_c6.py`](./v05_tomo_sla_hybrid_c6.py) *(104.9 KB)* | [`v05_tomo_sla_hybrid_c6_strategy.md`](./v05_tomo_sla_hybrid_c6_strategy.md) | `TomoSLA-Hybrid-C6` | `Hybrid` | `89.8 / 99.7 / 86.4 / 78.2 → 89 (A)` *(`CPMK-3=91.2`)* | `5/5 OK, 100% FE, pen=0.0` | Arsip lokal *(disalip `v06`)* |
| **`v06`** *(Sub #203 — Final `★` 🏆)* | **Slot #5 (`★`)** | [`v06_multitier_id_mhsa_c6.py`](./v06_multitier_id_mhsa_c6.py) *(75.6 KB)* | [`v06_multitier_id_mhsa_c6_strategy.md`](./v06_multitier_id_mhsa_c6_strategy.md) | **`MultiTierID-MHSA-C6`** | **`Hybrid`** | `99.1 / 100.0 / 98.5 / 82.2 → 97 (A)` | **`5/5 PASS, pen=0.0000`** | **`DONE` · Submission #203 (`05 Des`) · `96/100 (A)` (`Q 98.13 / S 100.0 / E 97.63 / K 82.60`, menang 9/9 hidden atas `#161`!)** |

*(Catatan: Slot #4 `Compare` sudah terisi di server oleh Submission `#161` `MeasuredSA-LS` dari M2 Track B = `92/100 · Grade A`.)*

---

## Urutan Upload yang Disarankan

1. **Prioritas #1 — `Graded` Upload `v06` (`MultiTierID-MHSA-C6`, Kategori: `Hybrid`):**
   - Upload [`v06_multitier_id_mhsa_c6.py`](./v06_multitier_id_mhsa_c6.py) + salin Strategy Card dari [`v06_multitier_id_mhsa_c6_strategy.md`](./v06_multitier_id_mhsa_c6_strategy.md).
   - Menargetkan lonjakan dari `#161` (`92/A`) menembus **`96–97+ / 100` (bersaing #1 Leaderboard Gabungan)**; jika tembus, langsung klik **"Jadikan submission final" (`★`)**!
2. **Prioritas #2 — `Graded` Upload `v04` (`MHS-Portfolio-Heur-C6`, Kategori: `Heuristic`) untuk `Compare` Slot #1:**
   - Salin Strategy Card dari [`v04_mhs_portfolio_heur_c6_strategy.md`](./v04_mhs_portfolio_heur_c6_strategy.md) (selesai sangat cepat di queue karena ~52 FE).
3. **Prioritas #3 — `Graded` Upload `v03` (`SAMA-GA-C6`, Kategori: `Metaheuristic`) untuk `Compare` Slot #2:**
   - Salin Strategy Card dari [`v03_sama_ga_c6_strategy.md`](./v03_sama_ga_c6_strategy.md) — langsung melengkapi 5-slot `Compare` lintas seluruh 3 kategori (*Heuristic*, *Metaheuristic*, *Hybrid*)!

---

## Checklist Verifikasi Sebelum Upload (`SSOT.md` §7)

- [x] **`v01` (`MHS-CalHybrid-C6`):** Lulus 18 run lokal (`86/A`) + stress-test + **Graded Submission #61 (`83/AB`, 27/27 CloudSim `✓ match`)**.
- [x] **`v02` (`OP-CalHybrid-C6`):** Lulus 18 run lokal (**`88/A`**, `Q=89.6`, **`S=100.0` di 6/6 instance**, `E=85.8`, `K=78.7`, `CPMK-3=91.1`) + 5/5 stress-test (`100% FE`, `pen=0.0`, termasuk `20,000/20,000 FE` di `S-1000-G` & `DI=0.140` di `S-MipsJit`) + hygiene 100% (`97.1 KB`, pure stdlib, stderr-only).
- [x] **`v03` (`SAMA-GA-C6`):** Lulus 18 run lokal (**`86/A`**, `Q=86.9`, `S=98.6`, `E=83.1`, `K=76.5`) + 5/5 stress-test (`pen=0.0` di semua skenario) + hygiene 100% (`31.0 KB`, pure stdlib, stderr-only).
- [x] **`v04` (`MHS-Portfolio-Heur-C6`):** Lulus 18 run lokal (**`76/AB`**, `S=100.0`, `CV=0.00%`, `52 FE`) + 5/5 stress-test (`31–53 FE`, `< 8s`) + hygiene 100% (`31.7 KB`, pure stdlib, stderr-only).
- [x] **`v05` (`TomoSLA-Hybrid-C6`):** Lulus 18 run lokal (**`89/A`**) + 5/5 stress-test (`100% FE`, `pen=0.0`).
- [x] **`v06` (`MultiTierID-MHSA-C6` — Champion Fusion M1+M2 🏆):** Lulus 18 run lokal (**`97/A`**, `Q=99.1`, **`S=100.0` di 6/6 instance (`CV 0.12%`)**, `E=98.5`, `K=82.2`, `CPMK-3=99.2`) + 5/5 stress-test (**`5/5 PASS`, `pen=0.0000`**, termasuk `S-1000-G` `52.18s / DI=0.010`, `S-CostCap` `pen=0.0`, & `S-MipsJit` auto-guard `mgap`) + hygiene 100% (`75.6 KB`, pure stdlib tanpa `numpy`, stderr-only, bebas warning).
- [x] Seluruh Strategy Card siap salin & konsisten 100% dengan kode aktual dan deklarasi penggunaan AI.
