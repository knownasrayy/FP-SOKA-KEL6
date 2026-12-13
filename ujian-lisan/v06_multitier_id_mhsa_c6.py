"""MultiTierID-MHSA-C6 (v06) — Champion Hybrid Gabungan Track A (M1) + Track B (M2).

Kelompok C-6 · PIC Integrasi: Rayhan Agnan Kusuma (M1, 5027241102) + Anggota 2 (Track B)
Kategori: Hybrid · 1 berkas .py mandiri, 100% pure Python stdlib (tanpa numpy/eksternal).

Menggabungkan fondasi terbaik Track B (`MeasuredSA-LS` #161: 92/100) dengan seluruh senjata
Track A (`OP-CalHybrid-C6` / `TomoSLA-Hybrid-C6`) dan 5 peningkatan terverifikasi:

1. **Kalibrasi Empirical-Bayes 0-FE (Pure Stdlib, `soka-kit/calibration.json`):**
   - Menghitung posterior `(mean, var)` per task dari `est_length` + tabel kuantil publik
     `calibration.json` (seed deterministik) tanpa FE dan tanpa ketergantungan `numpy`.
2. **2-Wave, 3-Tier Cascade Ballast + Empty-Anchor VM (`min_B == 0.0` Mutlak, Error Median 0.25%–1.06%!):**
   - Mengidentifikasi durasi aktual task lintas **SELURUH tier RAM** secara bertingkat:
     `SMALL` (1-PE, `mips=500`, resolusi sinyal **2x lebih tajam** untuk task `<= 1024 MB`) →
     `MEDIUM` (1-PE, `mips=1000`, `1024–2048 MB`) → `LARGE` (2-PE ballast terukur simetris,
     `2048–4096 MB`) → `XLARGE` (2-PE ballast terukur simetris, `> 4096 MB`), dengan pra-filter
     0-FE untuk task mini di bawah 3.5x kuantum pembulatan.
   - **Empty-Anchor VM (`z_empty`, `queues[z_empty] = []`) + Reinversi 0-FE Konsisten-Diri:**
     mematok `min_B == 0.0` mutlak di `base` maupun setiap `probe` (menghilangkan total bias
     `DI` `-17%/+24%`) lalu menjalankan 2 pass reinversi Newton 0-FE lintas seluruh tier.
   - **Penjadwalan 2-Gelombang untuk Efficiency `E @ 10%` & `25%`:**
     - *Wave 1 (`<= 9.4%` FE)*: mengukur 100% task terukur di tier normal (`3%–7%` FE) atau top
       task terberat di tier tight, lalu langsung menjalankan Measured SA + evaluasi **SEBELUM `10% FE`**!
     - *Wave 2 (`10%–24%` FE pada tight)*: melengkapi pengukuran sisa task + reinversi silang-gelombang
       0-FE lalu menjalankan portofolio Digital-Twin penuh **SEBELUM `25% FE`**.
3. **Fast Incremental `DigitalTwin` ($O(n/m)$ + Total Inkremental) + Soft-Makespan SA + 2-Opt Polish:**
   - Memelihara total inkremental (`tot_B`, `tot_cost`, `tot_tard`, `tot_late`) dan top-3 extrema $O(1)$,
     diikuti **Exhaustive Deterministic Polish (`best_relocate` + `Hot<->Cold 2-Opt Swap`)** dan urutan
     optimal **Deadline-Anchored Moore-Hodgson ($1 \\|\\| \\sum U_j$)** di setiap VM + cushion `0.997*Cmax`.
4. **Two-Phase High-SLA SA → Rubric-Φ Polish + Seleksi Akhir Sadar-Rubrik (`Q` + `K`):**
   - Menjalankan 5 run Digital-Twin berdurasi penuh (`sa_exact`, `sa_det`, `2ph_2.8`, `2ph_4.5`, `sa_rob1`):
     varian Two-Phase mendaki barier SLA diskrit terlebih dahulu (`sla_mult = 2.8 / 4.5`) lalu
     dirapikan *makespan* & `DI`-nya di bawah objektif rubrik (`sla_mult = 1.75`) pada 0 FE!
   - Di akhir (setelah checkpoint `50%` terkunci), memilih solusi final berbasis `Φ = F + 0.26 * SLA_hat`
     dengan pagar aman ketat (`ΔF <= 1.05% F*`) dan deteksi otomatis `model_gap > 2.5%`
     (nonaktif & naikkan eksplorasi oracle ke 45% bila terdeteksi *hidden VM MIPS jitter*).
5. **Oracle Polish Berkecepatan Tinggi (Sisa FE) + Rank Compression + Combo Acceptance:**
   - Kompresi rank integer per-VM (`0..k-1`, -40% payload JSON di gVisor), saringan Digital-Twin
     + eksplorasi adaptif + *size-matched swap* + *per-VM Moore-Hodgson*, **Multi-Tier Combo
     Acceptance**, *plateau walk* sadar-`tie_score` pada 4 angka penting, dan pacing `batch_k` adaptif.
"""
from __future__ import annotations

import bisect
import math
import random
import sys
import time
from typing import Sequence

from soka_sdk import BudgetExhausted, run

ALGO = "MultiTierID-MHSA-C6"
LATE_TOL = 0.05
SQRT2 = math.sqrt(2.0)
SQRT2PI = math.sqrt(2.0 * math.pi)
CPU_STOP = 0.80
WALL_STOP = 0.90

# Placeholder — diisi otomatis dari soka-kit/calibration.json
RATIO_TABLE: tuple[tuple[float, ...], ...] = (
    (0.7558, 0.9166, 0.9256, 0.9351, 1.0926, 1.0926, 1.1015, 1.1015, 1.1107, 1.1205, 1.1306, 1.1306, 1.1306, 1.1413, 1.1413, 1.1413, 1.1413, 1.1525, 1.1525, 1.1525, 1.1525, 1.1605, 1.1643, 1.2896, 1.3001, 1.3111, 1.3345, 1.3471, 1.3603, 1.3695, 1.3743, 1.3875, 1.4210, 1.4887, 1.6057, 1.6909, 1.7521, 1.7874, 1.9798, 2.0681, 2.0884, 2.3559, 2.4619, 2.6119, 3.0444, 3.5876, 3.6228, 3.7126, 3.7843, 4.0161, 4.2125),
    (0.7266, 1.0679, 1.0679, 1.0679, 1.0679, 1.0679, 1.0679, 1.0758, 1.0758, 1.0758, 1.0758, 1.0758, 1.0840, 1.0840, 1.0840, 1.0840, 1.0840, 1.0871, 1.0926, 1.1167, 1.2606, 1.2606, 1.2699, 1.2699, 1.2699, 1.2795, 1.2795, 1.3168, 1.3265, 1.3890, 1.4099, 1.4841, 1.4879, 1.4989, 1.5103, 1.6395, 1.6516, 1.6642, 1.9352, 1.9352, 1.9495, 1.9495, 1.9643, 1.9643, 2.3011, 2.4839, 2.8211, 3.3571, 3.4035, 3.8882, 3.9530),
    (0.8577, 1.0391, 1.0459, 1.0459, 1.0459, 1.0459, 1.0459, 1.0530, 1.0530, 1.0530, 1.0530, 1.0530, 1.0530, 1.0603, 1.0603, 1.0603, 1.0603, 1.0603, 1.0679, 1.1603, 1.2346, 1.2346, 1.2429, 1.2516, 1.2516, 1.2606, 1.2983, 1.3515, 1.3695, 1.4331, 1.4492, 1.4573, 1.4671, 1.4773, 1.5583, 1.6057, 1.6166, 1.6278, 1.8829, 1.8953, 1.9081, 1.9214, 1.9214, 2.0332, 2.2636, 2.5297, 2.8010, 3.2879, 3.3332, 3.7165, 3.8639),
    (1.0081, 1.0081, 1.0139, 1.0139, 1.0199, 1.0199, 1.0199, 1.0261, 1.0261, 1.0261, 1.0325, 1.0325, 1.0325, 1.0391, 1.0391, 1.1377, 1.1899, 1.1968, 1.2039, 1.2039, 1.2112, 1.2187, 1.2265, 1.2501, 1.2575, 1.3037, 1.3345, 1.4037, 1.4045, 1.4126, 1.4296, 1.4385, 1.5357, 1.5657, 1.5952, 1.8003, 1.8373, 1.8481, 1.8481, 1.8594, 1.8710, 1.8829, 2.1178, 2.2107, 2.5598, 2.7193, 3.0344, 3.2209, 3.3049, 3.6684, 3.7596),
    (0.7964, 0.9669, 0.9669, 0.9716, 0.9764, 0.9764, 0.9813, 0.9864, 0.9864, 0.9916, 0.9916, 0.9969, 1.0024, 1.0024, 1.0024, 1.1413, 1.1468, 1.1525, 1.1583, 1.1643, 1.1704, 1.1767, 1.1767, 1.1832, 1.2162, 1.2699, 1.2966, 1.3471, 1.3603, 1.3672, 1.3796, 1.3890, 1.3890, 1.4773, 1.4915, 1.5065, 1.5222, 1.6057, 1.7521, 1.7693, 1.7874, 1.8065, 1.8164, 2.0781, 2.1870, 2.4651, 2.6981, 2.9873, 3.1170, 3.4936, 3.6268),
    (0.9081, 0.9149, 0.9220, 0.9256, 0.9331, 0.9410, 0.9451, 0.9492, 0.9535, 0.9578, 0.9623, 1.0718, 1.0799, 1.0884, 1.0971, 1.1061, 1.1107, 1.1155, 1.1255, 1.1279, 1.1324, 1.1368, 1.1810, 1.1944, 1.2187, 1.2346, 1.2516, 1.2795, 1.2896, 1.3055, 1.3285, 1.3408, 1.4210, 1.4509, 1.4705, 1.5542, 1.6455, 1.6642, 1.6909, 1.7126, 1.7278, 1.8131, 1.9798, 2.1401, 2.4442, 2.8243, 2.8982, 2.9709, 3.1430, 3.3755, 3.4818),
    (0.8446, 0.8492, 0.8540, 0.8565, 0.8615, 0.8693, 0.8775, 0.8890, 0.8983, 0.9047, 0.9996, 1.0081, 1.0139, 1.0293, 1.0362, 1.0459, 1.0566, 1.0603, 1.0665, 1.1045, 1.1115, 1.1272, 1.1449, 1.1577, 1.1725, 1.1899, 1.2149, 1.2305, 1.2472, 1.2606, 1.3225, 1.3559, 1.4428, 1.5346, 1.5565, 1.5752, 1.5912, 1.6111, 1.6278, 1.6631, 1.8090, 1.9694, 2.1947, 2.4183, 2.6643, 2.7243, 2.7763, 2.8140, 2.9165, 3.1641, 3.2735),
    (0.6611, 0.7796, 0.7941, 0.8078, 0.8231, 0.8378, 0.8482, 0.9097, 0.9202, 0.9275, 0.9382, 0.9535, 0.9669, 0.9788, 0.9889, 1.0024, 1.0303, 1.0660, 1.0819, 1.0948, 1.1061, 1.1205, 1.1386, 1.1576, 1.1755, 1.1991, 1.2292, 1.2625, 1.3281, 1.3890, 1.3987, 1.4182, 1.4296, 1.4477, 1.4612, 1.4773, 1.4879, 1.5065, 1.5263, 1.6349, 1.6909, 1.7983, 1.9645, 2.1735, 2.3993, 2.4495, 2.5061, 2.5812, 2.6839, 2.8612, 3.0558),
    (0.6844, 0.7175, 0.7342, 0.7495, 0.8096, 0.8201, 0.8292, 0.8382, 0.8516, 0.8622, 0.8761, 0.8861, 0.8921, 0.8994, 0.9196, 0.9524, 0.9669, 0.9813, 0.9970, 1.0216, 1.0376, 1.0554, 1.0785, 1.0940, 1.1123, 1.1306, 1.1506, 1.1678, 1.2049, 1.2426, 1.2560, 1.2699, 1.2779, 1.2948, 1.3092, 1.3208, 1.3366, 1.3559, 1.3672, 1.3791, 1.4455, 1.5252, 1.5842, 1.6701, 1.7335, 1.8684, 2.0978, 2.2965, 2.3881, 2.5632, 2.7268),
    (0.6138, 0.6555, 0.7008, 0.7309, 0.7382, 0.7448, 0.7522, 0.7672, 0.7830, 0.7944, 0.8060, 0.8436, 0.8619, 0.8686, 0.8720, 0.8774, 0.8851, 0.8913, 0.9048, 0.9211, 0.9358, 0.9438, 0.9516, 0.9778, 1.0008, 1.0203, 1.0382, 1.0737, 1.1053, 1.1178, 1.1272, 1.1352, 1.1459, 1.1515, 1.1602, 1.1714, 1.1790, 1.1922, 1.2015, 1.2087, 1.2200, 1.2319, 1.2966, 1.3634, 1.4219, 1.5412, 1.6833, 1.9265, 2.1246, 2.2637, 2.4678),
    (0.6202, 0.6459, 0.6563, 0.6760, 0.6859, 0.6919, 0.6952, 0.7068, 0.7214, 0.7375, 0.7545, 0.7640, 0.7764, 0.7866, 0.8041, 0.8299, 0.8419, 0.8565, 0.8734, 0.8918, 0.9081, 0.9190, 0.9325, 0.9749, 0.9872, 0.9967, 1.0076, 1.0204, 1.0287, 1.0391, 1.0489, 1.0640, 1.0778, 1.0861, 1.0960, 1.1163, 1.1714, 1.2110, 1.2458, 1.2702, 1.2908, 1.3240, 1.3573, 1.4358, 1.5220, 1.6707, 1.8333, 1.9626, 2.0110, 2.0882, 2.1993),
    (0.6106, 0.6515, 0.6725, 0.6862, 0.6940, 0.7008, 0.7146, 0.7246, 0.7309, 0.7390, 0.7477, 0.7613, 0.7686, 0.7754, 0.7841, 0.7927, 0.7982, 0.8033, 0.8094, 0.8172, 0.8355, 0.8580, 0.8667, 0.8762, 0.8832, 0.8918, 0.8999, 0.9099, 0.9229, 0.9343, 0.9436, 0.9515, 0.9612, 0.9745, 1.0127, 1.0253, 1.0377, 1.0531, 1.0805, 1.1071, 1.1281, 1.1550, 1.2139, 1.2757, 1.3191, 1.4174, 1.4963, 1.6434, 1.7148, 1.8318, 1.9498),
    (0.6277, 0.6581, 0.6736, 0.6821, 0.6886, 0.7049, 0.7199, 0.7290, 0.7478, 0.7730, 0.7753, 0.7767, 0.7870, 0.7946, 0.8040, 0.8129, 0.8228, 0.8371, 0.8482, 0.8842, 0.9194, 0.9357, 0.9523, 0.9667, 0.9801, 0.9969, 1.0020, 1.0056, 1.0103, 1.0158, 1.0212, 1.0242, 1.0273, 1.0312, 1.0350, 1.0369, 1.0397, 1.0423, 1.0446, 1.0473, 1.0523, 1.0581, 1.0623, 1.0692, 1.0893, 1.1329, 1.1991, 1.3415, 1.4671, 1.6086, 1.7012),
    (0.6223, 0.6438, 0.6614, 0.6687, 0.6761, 0.6837, 0.6889, 0.6978, 0.7052, 0.7156, 0.7200, 0.7292, 0.7401, 0.7490, 0.7551, 0.7653, 0.7789, 0.7895, 0.7985, 0.8096, 0.8227, 0.8354, 0.8470, 0.8583, 0.8677, 0.8758, 0.8828, 0.8887, 0.8989, 0.9090, 0.9235, 0.9291, 0.9406, 0.9483, 0.9568, 0.9631, 0.9718, 0.9782, 0.9843, 0.9896, 0.9946, 1.0002, 1.0422, 1.1051, 1.1365, 1.2185, 1.2772, 1.3388, 1.3818, 1.4496, 1.5342),
    (0.6297, 0.6425, 0.6522, 0.6669, 0.6886, 0.6959, 0.7017, 0.7094, 0.7153, 0.7215, 0.7287, 0.7376, 0.7441, 0.7501, 0.7553, 0.7615, 0.7646, 0.7705, 0.7748, 0.7770, 0.7962, 0.8143, 0.8201, 0.8250, 0.8317, 0.8384, 0.8464, 0.8527, 0.8618, 0.8696, 0.8760, 0.8830, 0.8892, 0.9002, 0.9151, 0.9588, 0.9830, 1.0281, 1.0938, 1.1302, 1.1319, 1.1326, 1.1332, 1.1337, 1.1342, 1.1348, 1.1423, 1.1767, 1.2071, 1.2554, 1.3109),
    (0.6292, 0.6358, 0.6448, 0.6478, 0.6511, 0.6539, 0.6578, 0.6609, 0.6661, 0.6733, 0.6763, 0.6788, 0.6831, 0.6836, 0.6876, 0.7013, 0.7051, 0.7071, 0.7175, 0.7209, 0.7234, 0.7271, 0.7335, 0.7419, 0.7493, 0.7550, 0.7626, 0.7680, 0.7753, 0.7834, 0.7888, 0.7935, 0.7986, 0.8027, 0.8074, 0.8157, 0.8294, 0.8355, 0.8483, 0.8634, 0.8719, 0.8800, 0.9053, 0.9354, 0.9611, 0.9854, 1.0018, 1.0403, 1.0669, 1.1028, 1.1624),
    (0.6299, 0.6389, 0.6466, 0.6524, 0.6553, 0.6586, 0.6608, 0.6641, 0.6660, 0.6679, 0.6730, 0.6766, 0.6811, 0.6843, 0.6888, 0.6919, 0.6961, 0.7005, 0.7048, 0.7076, 0.7121, 0.7148, 0.7196, 0.7289, 0.7316, 0.7358, 0.7415, 0.7477, 0.7556, 0.7591, 0.7637, 0.7703, 0.7782, 0.7882, 0.7953, 0.8062, 0.8075, 0.8093, 0.8167, 0.8236, 0.8282, 0.8296, 0.8347, 0.8490, 0.8669, 0.8987, 0.9144, 0.9318, 0.9560, 0.9920, 1.0314),
    (0.6298, 0.6356, 0.6393, 0.6424, 0.6446, 0.6467, 0.6500, 0.6513, 0.6529, 0.6546, 0.6562, 0.6583, 0.6613, 0.6636, 0.6649, 0.6689, 0.6720, 0.6750, 0.6795, 0.6842, 0.6882, 0.6916, 0.6934, 0.6957, 0.7009, 0.7045, 0.7111, 0.7170, 0.7212, 0.7247, 0.7273, 0.7290, 0.7302, 0.7312, 0.7330, 0.7354, 0.7385, 0.7461, 0.7559, 0.7701, 0.7752, 0.7765, 0.7781, 0.7878, 0.7962, 0.8048, 0.8150, 0.8284, 0.8466, 0.8665, 0.8944),
    (0.6297, 0.6323, 0.6335, 0.6356, 0.6376, 0.6419, 0.6448, 0.6470, 0.6486, 0.6498, 0.6513, 0.6533, 0.6556, 0.6578, 0.6591, 0.6610, 0.6636, 0.6656, 0.6684, 0.6710, 0.6743, 0.6769, 0.6781, 0.6798, 0.6819, 0.6826, 0.6845, 0.6858, 0.6875, 0.6901, 0.6918, 0.6933, 0.6947, 0.6975, 0.6994, 0.7025, 0.7055, 0.7086, 0.7113, 0.7139, 0.7162, 0.7201, 0.7267, 0.7294, 0.7361, 0.7428, 0.7506, 0.7578, 0.7662, 0.7759, 0.7889),
    (0.6298, 0.6307, 0.6319, 0.6333, 0.6344, 0.6356, 0.6364, 0.6371, 0.6376, 0.6388, 0.6399, 0.6404, 0.6409, 0.6417, 0.6425, 0.6431, 0.6434, 0.6437, 0.6438, 0.6440, 0.6442, 0.6443, 0.6445, 0.6446, 0.6448, 0.6450, 0.6451, 0.6452, 0.6459, 0.6465, 0.6473, 0.6485, 0.6495, 0.6504, 0.6520, 0.6536, 0.6553, 0.6571, 0.6589, 0.6604, 0.6621, 0.6640, 0.6660, 0.6683, 0.6703, 0.6730, 0.6758, 0.6773, 0.6780, 0.6794, 0.6892),
)


# ---------------------------------------------------------------------------
# 1. Pure-Stdlib Empirical-Bayes 0-FE Prior Calibration (calibration.json)
# ---------------------------------------------------------------------------
def calibrate_prior(est: Sequence[float]) -> tuple[list[float], list[float]]:
    """Hitung posterior (mean, var) per task dari est_length + RATIO_TABLE (0 FE, deterministik)."""
    n = len(est)
    if n == 0 or not RATIO_TABLE:
        return [float(x) for x in est], [(0.30 * float(x)) ** 2 for x in est]
    rng = random.Random(20261204)
    reps = 24 if n >= 600 else 36
    est_sorted = sorted(float(x) for x in est)
    pairs: list[tuple[float, float]] = []
    for rank, tl in enumerate(est_sorted):
        grp = min(19, (rank * 20) // n)
        row = RATIO_TABLE[grp]
        for _ in range(reps):
            u = rng.random() * 50.0
            lo = int(u)
            hi = 50 if lo >= 50 else lo + 1
            frac = u - lo
            r = row[lo] * (1.0 - frac) + row[hi] * frac
            lfe = math.log(max(1.0, tl * r))
            lc = math.log(max(1.0, tl)) - lfe
            pairs.append((lfe, lc))
    pairs.sort(key=lambda x: x[0])
    n_bins = max(8, min(36, n // 8))
    chunk = max(1, len(pairs) // n_bins)
    xs: list[float] = []
    ms: list[float] = []
    sds: list[float] = []
    for b in range(n_bins):
        seg = pairs[b * chunk : (b + 1) * chunk if b < n_bins - 1 else len(pairs)]
        if not seg:
            continue
        xm = seg[len(seg) // 2][0] + b * 1e-9
        mc = sum(y for _, y in seg) / len(seg)
        vc = sum((y - mc) ** 2 for _, y in seg) / len(seg)
        xs.append(xm)
        ms.append(mc)
        sds.append(math.sqrt(vc))

    def _interp(xv: float, ys: list[float]) -> float:
        if xv <= xs[0]:
            return ys[0]
        if xv >= xs[-1]:
            return ys[-1]
        idx = bisect.bisect_right(xs, xv) - 1
        idx = max(0, min(len(xs) - 2, idx))
        t = (xv - xs[idx]) / max(1e-12, xs[idx + 1] - xs[idx])
        return ys[idx] * (1.0 - t) + ys[idx + 1] * t

    mean_out: list[float] = []
    var_out: list[float] = []
    for e in est:
        ef = float(e)
        le = math.log(max(1.0, ef))
        cm = _interp(le, ms)
        cs = _interp(le, sds)
        mu = ef * math.exp(cm + 0.5 * cs * cs)
        va = (mu * mu) * max(0.0, math.exp(cs * cs) - 1.0)
        mean_out.append(mu)
        var_out.append(va)
    return mean_out, var_out


# ---------------------------------------------------------------------------
# 2. Fast Incremental Moment Digital Twin (O(n/m) per VM + Incremental Totals)
# ---------------------------------------------------------------------------
def _lateness_gauss(t: float, v: float, d: float) -> tuple[float, float]:
    """Untuk waktu selesai ~ Normal(t, v): (E[tardiness], P[late > LATE_TOL])."""
    if v <= 1e-18:
        lat = t - d
        return (lat if lat > 0.0 else 0.0), (1.0 if lat > LATE_TOL else 0.0)
    s = math.sqrt(v)
    z = (t - d) / s
    if z < -6.5:
        return 0.0, 0.0
    if z > 6.5:
        return t - d, 1.0
    inv_s2 = 1.0 / SQRT2
    cdf = 0.5 * (1.0 + math.erf(z * inv_s2))
    tard = s * math.exp(-0.5 * z * z) / SQRT2PI + (t - d) * cdf
    p_late = 0.5 * (1.0 + math.erf((z - LATE_TOL / s) * inv_s2))
    return tard, p_late


class DigitalTwin:
    """Model surrogate / Digital Twin moment-aware dengan bobot SLA & smooth makespan opsional."""

    def __init__(
        self,
        problem,
        mean: Sequence[float],
        var: Sequence[float],
        safety: float = 0.25,
        var_scale: float = 1.0,
        sla_mult: float = 1.0,
        di_mult: float = 1.0,
    ):
        self.n = problem.n
        self.m = problem.m
        self.mips = [float(x) for x in problem.mips]
        self.inv_mips = [1.0 / float(x) for x in problem.mips]
        self.pes = [int(x) for x in problem.pes]
        self.rate = [float(x) for x in problem.rate]
        self.deadline = [float(x) for x in problem.deadline] if problem.deadline is not None else None
        self.mean = [float(x) for x in mean]
        self.var = [float(v) * var_scale for v in var]
        self.safety = safety
        self.smooth = 0.0

        w = problem.weights
        self.wM = float(w["makespan"])
        self.wC = float(w["cost"])
        self.wI = float(w["imbalance"]) * di_mult
        self.wS = (float(w.get("sla", 0.0)) * sla_mult) if self.deadline is not None else 0.0
        self.wS_raw = float(w.get("sla", 0.0)) if self.deadline is not None else 0.0
        self.wR = float(w.get("response", 0.0))
        self.lam = float(w.get("lambda", 3.0))
        self.Mn = float(problem.bounds["makespan_norm"])
        self.Cn = float(problem.bounds["cost_norm"])
        self.D = problem.constraints.get("deadline_s") or None
        self.Cmax = problem.constraints.get("cost_max") or None
        self.is_det = (safety == 0.0 and var_scale == 0.0) or all(v <= 1e-18 for v in self.var)

    def vm_stats(self, j: int, queue: Sequence[int]) -> tuple[float, float, float, float, float, float]:
        """Hitung satu VM: (completion, load_B, cost, tard, late, fin_sum)."""
        inv = self.inv_mips[j]
        inv2 = inv * inv
        mean = self.mean
        var = self.var
        dl = self.deadline
        use_sla = self.wS > 0.0
        use_rt = self.wR > 0.0
        n_pe = self.pes[j]
        rate = self.rate[j]
        safety = self.safety
        is_det = self.is_det

        busy = 0.0
        tard = 0.0
        late = 0.0
        fin_sum = 0.0

        if n_pe == 1:
            t = 0.0
            if is_det:
                for i in queue:
                    t += mean[i] * inv
                    if use_rt:
                        fin_sum += t
                    if use_sla:
                        lat = t - dl[i]
                        if lat > 0.0:
                            tard += lat
                        if lat > LATE_TOL:
                            late += 1.0
                return t, t, t * rate, tard, late, fin_sum
            v = 0.0
            for i in queue:
                t += mean[i] * inv
                v += var[i] * inv2
                if use_rt:
                    fin_sum += t
                if use_sla:
                    a, b = _lateness_gauss(t, v, dl[i])
                    tard += a
                    late += b
            return t + safety * math.sqrt(v), t, t * rate, tard, late, fin_sum

        if n_pe == 2:
            t0 = t1 = 0.0
            if is_det:
                for i in queue:
                    et = mean[i] * inv
                    busy += et
                    if t0 <= t1:
                        t0 += et
                        ft = t0
                    else:
                        t1 += et
                        ft = t1
                    if use_rt:
                        fin_sum += ft
                    if use_sla:
                        lat = ft - dl[i]
                        if lat > 0.0:
                            tard += lat
                        if lat > LATE_TOL:
                            late += 1.0
                return (t0 if t0 >= t1 else t1), busy * 0.5, busy * rate, tard, late, fin_sum
            v0 = v1 = 0.0
            for i in queue:
                et = mean[i] * inv
                ev = var[i] * inv2
                busy += et
                if t0 <= t1:
                    t0 += et
                    v0 += ev
                    ft, fv = t0, v0
                else:
                    t1 += et
                    v1 += ev
                    ft, fv = t1, v1
                if use_rt:
                    fin_sum += ft
                if use_sla:
                    a, b = _lateness_gauss(ft, fv, dl[i])
                    tard += a
                    late += b
            c0 = t0 + safety * math.sqrt(v0)
            c1 = t1 + safety * math.sqrt(v1)
            return (c0 if c0 >= c1 else c1), busy * 0.5, busy * rate, tard, late, fin_sum

        pe_t = [0.0] * n_pe
        pe_v = [0.0] * n_pe
        for i in queue:
            k = pe_t.index(min(pe_t))
            et = mean[i] * inv
            ev = var[i] * inv2
            pe_t[k] += et
            pe_v[k] += ev
            busy += et
            if use_rt:
                fin_sum += pe_t[k]
            if use_sla:
                a, b = _lateness_gauss(pe_t[k], pe_v[k], dl[i])
                tard += a
                late += b
        comp = max(pt if is_det else (pt + safety * math.sqrt(pv)) for pt, pv in zip(pe_t, pe_v))
        return comp, busy / n_pe, busy * rate, tard, late, fin_sum

    def compose(
        self,
        M: float,
        max_B: float,
        min_B: float,
        tot_B: float,
        tot_cost: float,
        tot_tard: float,
        tot_late: float,
        tot_fin: float,
        C_all: Sequence[float] | None = None,
    ) -> float:
        mean_B = tot_B / self.m
        di = (max_B - min_B) / mean_B if mean_B > 0.0 else 0.0
        F = self.wM * M / self.Mn + self.wC * tot_cost / self.Cn + self.wI * di
        if self.wR > 0.0:
            F += self.wR * (tot_fin / self.n) / self.Mn
        if self.wS > 0.0:
            F += self.wS * ((tot_tard / self.n) / self.Mn + tot_late / self.n)
        pen = 0.0
        if self.D and M > self.D:
            pen += (M - self.D) / self.D
        if self.Cmax:
            c_eff = 0.997 * self.Cmax
            if tot_cost > c_eff:
                pen += (tot_cost - c_eff) / self.Cmax
        F += self.lam * pen
        if self.smooth and C_all is not None:
            thr = 0.85 * M
            exc = sum(c - thr for c in C_all if c > thr)
            F += self.smooth * self.wM * exc / (self.m * self.Mn)
        return F


class FastSchedule:
    """Jadwal inkremental super cepat (O(n/m) per delta + total inkremental + top-3 extrema cache!)."""

    def __init__(self, twin: DigitalTwin, queues: Sequence[Sequence[int]]):
        self.twin = twin
        self.m = twin.m
        self.queues = [list(q) for q in queues]
        self.vm_of = [0] * twin.n
        for j, q in enumerate(self.queues):
            for i in q:
                self.vm_of[i] = j
        self.stats = [twin.vm_stats(j, self.queues[j]) for j in range(self.m)]
        self.C = [s[0] for s in self.stats]
        self.B = [s[1] for s in self.stats]
        self.tot_B = sum(self.B)
        self.tot_cost = sum(s[2] for s in self.stats)
        self.tot_tard = sum(s[3] for s in self.stats)
        self.tot_late = sum(s[4] for s in self.stats)
        self.tot_fin = sum(s[5] for s in self.stats)
        self._refresh_extrema()
        self.F = self._eval_current()

    def _refresh_extrema(self) -> None:
        m = self.m
        c_s = sorted(((self.C[j], j) for j in range(m)), reverse=True)
        b_s = sorted((self.B[j], j) for j in range(m))
        self.c_top3 = c_s[:3]
        self.b_top3 = b_s[-3:][::-1]
        self.b_bot3 = b_s[:3]

    def _eval_current(self) -> float:
        return self.twin.compose(
            self.c_top3[0][0],
            self.b_top3[0][0],
            self.b_bot3[0][0],
            self.tot_B,
            self.tot_cost,
            self.tot_tard,
            self.tot_late,
            self.tot_fin,
            self.C if self.twin.smooth else None,
        )

    def refresh(self) -> None:
        self.F = self._eval_current()

    def sla_metric(self) -> float:
        tw = self.twin
        sla = ((self.tot_tard / tw.n) / tw.Mn + self.tot_late / tw.n) if tw.deadline is not None else 0.0
        pen = 0.0
        M = self.c_top3[0][0]
        if tw.D and M > tw.D:
            pen += (M - tw.D) / tw.D
        if tw.Cmax and self.tot_cost > tw.Cmax:
            pen += (self.tot_cost - tw.Cmax) / tw.Cmax
        return sla + tw.lam * pen

    def try_change(self, change: dict[int, list[int]]) -> tuple[float, dict[int, tuple]]:
        """Nilai perubahan 1-2 VM dalam O(n/m) tanpa copy/zip seluruh m VM!"""
        tw = self.twin
        new_st: dict[int, tuple] = {}
        dB = dC = dT = dL = dF = 0.0
        for j, q in change.items():
            ns = tw.vm_stats(j, q)
            os = self.stats[j]
            new_st[j] = ns
            dB += ns[1] - os[1]
            dC += ns[2] - os[2]
            dT += ns[3] - os[3]
            dL += ns[4] - os[4]
            dF += ns[5] - os[5]

        # Extrema O(1) untuk 1-2 VM terdampak!
        keys = tuple(new_st.keys())
        if len(keys) == 1:
            u = keys[0]
            cu, bu = new_st[u][0], new_st[u][1]
            M = cu
            for val, j in self.c_top3:
                if j != u:
                    if val > M:
                        M = val
                    break
            max_B = bu
            for val, j in self.b_top3:
                if j != u:
                    if val > max_B:
                        max_B = val
                    break
            min_B = bu
            for val, j in self.b_bot3:
                if j != u:
                    if val < min_B:
                        min_B = val
                    break
        elif len(keys) == 2:
            u, v = keys
            cu, bu = new_st[u][0], new_st[u][1]
            cv, bv = new_st[v][0], new_st[v][1]
            M = cu if cu >= cv else cv
            for val, j in self.c_top3:
                if j != u and j != v:
                    if val > M:
                        M = val
                    break
            max_B = bu if bu >= bv else bv
            for val, j in self.b_top3:
                if j != u and j != v:
                    if val > max_B:
                        max_B = val
                    break
            min_B = bu if bu <= bv else bv
            for val, j in self.b_bot3:
                if j != u and j != v:
                    if val < min_B:
                        min_B = val
                    break
        else:
            C_tmp = list(self.C)
            B_tmp = list(self.B)
            for j, ns in new_st.items():
                C_tmp[j], B_tmp[j] = ns[0], ns[1]
            M, max_B, min_B = max(C_tmp), max(B_tmp), min(B_tmp)

        C_all = None
        if tw.smooth:
            C_all = list(self.C)
            for j, ns in new_st.items():
                C_all[j] = ns[0]

        F_new = tw.compose(
            M,
            max_B,
            min_B,
            self.tot_B + dB,
            self.tot_cost + dC,
            self.tot_tard + dT,
            self.tot_late + dL,
            self.tot_fin + dF,
            C_all,
        )
        return F_new, new_st

    def apply(self, change: dict[int, list[int]], new_st: dict[int, tuple], F_new: float) -> None:
        for j, q in change.items():
            ns = new_st[j]
            os = self.stats[j]
            self.tot_B += ns[1] - os[1]
            self.tot_cost += ns[2] - os[2]
            self.tot_tard += ns[3] - os[3]
            self.tot_late += ns[4] - os[4]
            self.tot_fin += ns[5] - os[5]
            self.stats[j] = ns
            self.C[j] = ns[0]
            self.B[j] = ns[1]
            self.queues[j] = q
            for i in q:
                self.vm_of[i] = j
        self._refresh_extrema()
        self.F = F_new

    def copy(self) -> "FastSchedule":
        cp = FastSchedule.__new__(FastSchedule)
        cp.twin = self.twin
        cp.m = self.m
        cp.queues = [list(q) for q in self.queues]
        cp.vm_of = list(self.vm_of)
        cp.stats = list(self.stats)
        cp.C = list(self.C)
        cp.B = list(self.B)
        cp.tot_B = self.tot_B
        cp.tot_cost = self.tot_cost
        cp.tot_tard = self.tot_tard
        cp.tot_late = self.tot_late
        cp.tot_fin = self.tot_fin
        cp.c_top3 = list(self.c_top3)
        cp.b_top3 = list(self.b_top3)
        cp.b_bot3 = list(self.b_bot3)
        cp.F = self.F
        return cp

    def to_solution(self, change: dict[int, list[int]] | None = None) -> tuple[list[int], list[int]]:
        """Konversi langsung ke (assign, dense_integer_ranks 0..k-1) -> hemat 40% JSON wire!"""
        return queues_to_solution(self.queues, self.twin.n, change)


def queues_to_solution(
    queues: Sequence[Sequence[int]], n: int, change: dict[int, list[int]] | None = None
) -> tuple[list[int], list[int]]:
    assign = [0] * n
    prio = [0] * n
    for j, q in enumerate(queues):
        q_use = change[j] if (change and j in change) else q
        for pos, i in enumerate(q_use):
            assign[i] = j
            prio[i] = pos
    return assign, prio


# ---------------------------------------------------------------------------
# 3. Exact Per-VM Moore-Hodgson (M1 Track A) + Multi-Heuristic Constructors
# ---------------------------------------------------------------------------
def moore_hodgson_queue(
    tasks: Sequence[int], dl: Sequence[float], L: Sequence[float], mips_j: float, pe_j: int, margin: float = 1.0
) -> list[int]:
    """Urutan intra-VM optimal Moore-Hodgson (1||sum U_j + ekstensi 2-PE)."""
    if len(tasks) <= 1:
        return list(tasks)
    ordered = sorted(tasks, key=lambda i: (dl[i], L[i], i))
    on_time: list[int] = []
    ejected: list[int] = []
    inv = 1.0 / mips_j
    if pe_j == 1:
        t = 0.0
        for i in ordered:
            et = L[i] * inv
            on_time.append(i)
            t += et
            if t > dl[i] * margin + LATE_TOL:
                wp = max(range(len(on_time)), key=lambda k: L[on_time[k]])
                rem = on_time.pop(wp)
                t -= L[rem] * inv
                ejected.append(rem)
        ejected.sort(key=lambda i: (L[i], dl[i]))
    else:
        free = [0.0] * pe_j
        for i in ordered:
            et = L[i] * inv
            k = free.index(min(free))
            if free[k] + et <= dl[i] * margin + LATE_TOL:
                free[k] += et
                on_time.append(i)
            else:
                cand_ot = on_time + [i]
                wp = max(range(len(cand_ot)), key=lambda idx: L[cand_ot[idx]])
                rem = cand_ot.pop(wp)
                ft = [0.0] * pe_j
                ok = True
                for tid in cand_ot:
                    ck = ft.index(min(ft))
                    ft[ck] += L[tid] * inv
                    if ft[ck] > dl[tid] * margin + LATE_TOL:
                        ok = False
                        break
                if ok:
                    on_time = cand_ot
                    free = ft
                    ejected.append(rem)
                else:
                    ejected.append(i)
        ejected.sort(key=lambda i: (-L[i], dl[i]))
    return on_time + ejected


def apply_moore_hodgson_all(sch: FastSchedule, margin: float = 1.0) -> FastSchedule:
    """Terapkan Moore-Hodgson per-VM hanya pada VM yang membaik menurut DigitalTwin."""
    tw = sch.twin
    if tw.deadline is None:
        return sch
    dl = tw.deadline
    L = tw.mean
    for j in range(sch.m):
        q = sch.queues[j]
        if len(q) >= 2:
            q_mh = moore_hodgson_queue(q, dl, L, tw.mips[j], tw.pes[j], margin)
            if q_mh != q:
                f_new, st_new = sch.try_change({j: q_mh})
                if f_new < sch.F - 1e-12:
                    sch.apply({j: q_mh}, st_new, f_new)
    return sch


def _edd_pos(queue: Sequence[int], i: int, dl: Sequence[float] | None) -> int:
    if dl is not None:
        di = dl[i]
        for p, k in enumerate(queue):
            if dl[k] > di:
                return p
    return len(queue)


def _build_mct_queues(problem, L: Sequence[float], allowed: list[list[int]], order: Sequence[int]) -> list[list[int]]:
    pe_free = [[0.0] * int(p) for p in problem.pes]
    queues: list[list[int]] = [[] for _ in range(problem.m)]
    mips = problem.mips
    for i in order:
        li = L[i]
        best_j = allowed[i][0]
        best_t = math.inf
        best_k = 0
        for j in allowed[i]:
            f = pe_free[j]
            k = 0 if len(f) == 1 else (0 if (len(f) == 2 and f[0] <= f[1]) else (1 if len(f) == 2 else f.index(min(f))))
            t = f[k] + li / mips[j]
            if t < best_t:
                best_t, best_j, best_k = t, j, k
        pe_free[best_j][best_k] = best_t
        queues[best_j].append(i)
    if problem.deadline is not None:
        dl = problem.deadline
        for j, q in enumerate(queues):
            queues[j] = moore_hodgson_queue(q, dl, L, mips[j], int(problem.pes[j]), 1.0)
    return queues


def _build_composite_queues(
    problem, L: Sequence[float], allowed: list[list[int]], order: Sequence[int], cost_w: float, sla_w: float
) -> list[list[int]]:
    n, m = problem.n, problem.m
    mips, pes, rate, dl = problem.mips, problem.pes, problem.rate, problem.deadline
    Mn = float(problem.bounds["makespan_norm"])
    Cn = float(problem.bounds["cost_norm"])
    D = problem.constraints.get("deadline_s")
    Cmax = problem.constraints.get("cost_max")
    lam = float(problem.weights.get("lambda", 3.0))
    pe_free = [[0.0] * int(p) for p in pes]
    busy = [0.0] * m
    cur_mk = 0.0
    cur_cost = 0.0
    queues: list[list[int]] = [[] for _ in range(m)]
    inv_n = 1.0 / max(1, n)
    for i in order:
        li = L[i]
        di = dl[i] if dl is not None else None
        best_j, best_k, best_t, best_et, best_sc = allowed[i][0], 0, 0.0, 0.0, math.inf
        for j in allowed[i]:
            f = pe_free[j]
            k = 0 if len(f) == 1 else (0 if (len(f) == 2 and f[0] <= f[1]) else (1 if len(f) == 2 else f.index(min(f))))
            et = li / mips[j]
            fin = f[k] + et
            dc = et * rate[j]
            mk_inc = (fin - cur_mk) / Mn if fin > cur_mk else 0.0
            sc = 0.50 * mk_inc + 0.10 * (fin / Mn) + cost_w * (dc / Cn) + 0.16 * ((busy[j] + et) / (pes[j] * Mn))
            if di is not None and sla_w > 0.0:
                lat = fin - di
                if lat > 0.0:
                    sc += sla_w * ((lat / Mn) * inv_n * 8.0)
                if lat > LATE_TOL:
                    sc += sla_w * (inv_n * 5.0)
            if D and fin > D:
                sc += lam * (fin - D) / D
            if Cmax and (cur_cost + dc) > Cmax:
                sc += lam * ((cur_cost + dc - Cmax) / Cmax) * 2.5
            if sc < best_sc:
                best_sc, best_j, best_k, best_t, best_et = sc, j, k, fin, et
        pe_free[best_j][best_k] = best_t
        busy[best_j] += best_et
        cur_cost += best_et * rate[best_j]
        if best_t > cur_mk:
            cur_mk = best_t
        queues[best_j].append(i)
    if dl is not None:
        for j, q in enumerate(queues):
            queues[j] = moore_hodgson_queue(q, dl, L, mips[j], int(pes[j]), 1.0)
    return queues


def build_initial_starts(problem, L: Sequence[float], allowed: list[list[int]]) -> dict[str, list[list[int]]]:
    n, m = problem.n, problem.m
    dl = problem.deadline
    edd = sorted(range(n), key=lambda i: (dl[i], -L[i]) if dl is not None else (i, -L[i]))
    lpt = sorted(range(n), key=lambda i: (-L[i], dl[i] if dl is not None else i))
    spt = lpt[::-1]
    starts = {
        "edd_mct": _build_mct_queues(problem, L, allowed, edd),
        "lpt_mct": _build_mct_queues(problem, L, allowed, lpt),
        "spt_mct": _build_mct_queues(problem, L, allowed, spt),
        "cg_bal": _build_composite_queues(problem, L, allowed, edd, 0.70, 0.85),
        "cg_cost": _build_composite_queues(problem, L, allowed, lpt, 1.35, 0.65),
    }
    # Jangkar zero-penalty cost_max
    if problem.constraints.get("cost_max"):
        cpmi = [problem.rate[j] / problem.mips[j] for j in range(m)]
        q_mc: list[list[int]] = [[] for _ in range(m)]
        ld = [0.0] * m
        for i in edd:
            mc = min(cpmi[j] for j in allowed[i])
            bt = [j for j in allowed[i] if cpmi[j] <= mc * 1.001]
            pj = min(bt, key=lambda j: ld[j])
            q_mc[pj].append(i)
            ld[pj] += L[i] / (problem.mips[pj] * problem.pes[pj])
        if dl is not None:
            for j, q in enumerate(q_mc):
                q_mc[j] = moore_hodgson_queue(q, dl, L, problem.mips[j], int(problem.pes[j]), 1.0)
        starts["min_cost"] = q_mc
    return starts


# ---------------------------------------------------------------------------
# 4. 3-Tier Cascade Ballast Duration Identification (SMALL -> MEDIUM -> LARGE/XLARGE)
# ---------------------------------------------------------------------------
def _invert_tier(
    problem,
    mean: list[float],
    var: list[float],
    measured_set: set[int],
    queues: list[list[int]],
    probes: list[tuple[int, int, dict[int, list[int]]]],
    res_map: dict[object, float],
    f_base: float,
    quantum: float,
    count_new: bool = True,
) -> int:
    """Inversi Newton vektor-snapshot (0 FE) untuk satu tier ballast terukur."""
    n, m = problem.n, problem.m
    det = DigitalTwin(problem, mean, [0.0] * n, safety=0.0, var_scale=0.0)
    base_stats = [det.vm_stats(j, queues[j]) for j in range(m)]
    new_mean_t = list(mean)
    new_var_t = list(var)
    added = 0

    def _pred_df(i_t: int, a_src_t: int, ch_t: dict[int, list[int]], x_val: float) -> float:
        old = det.mean[i_t]
        det.mean[i_t] = x_val
        st = list(base_stats)
        st[a_src_t] = det.vm_stats(a_src_t, queues[a_src_t])
        fb = det.compose(
            max(s[0] for s in st),
            max(s[1] for s in st),
            min(s[1] for s in st),
            sum(s[1] for s in st),
            sum(s[2] for s in st),
            sum(s[3] for s in st),
            sum(s[4] for s in st),
            sum(s[5] for s in st),
        )
        for jj, qn in ch_t.items():
            st[jj] = det.vm_stats(jj, qn)
        fn = det.compose(
            max(s[0] for s in st),
            max(s[1] for s in st),
            min(s[1] for s in st),
            sum(s[1] for s in st),
            sum(s[2] for s in st),
            sum(s[3] for s in st),
            sum(s[4] for s in st),
            sum(s[5] for s in st),
        )
        det.mean[i_t] = old
        return fn - fb

    for k, (i_t, a_src_t, ch_t) in enumerate(probes):
        if k not in res_map:
            continue
        obs = res_map[k] - f_base
        x = mean[i_t]
        slope = 0.0
        for _ in range(5):
            g = _pred_df(i_t, a_src_t, ch_t, x)
            dx = max(1.0, 0.01 * x)
            slope = (_pred_df(i_t, a_src_t, ch_t, x + dx) - g) / dx
            if abs(slope) < 1e-12:
                break
            x = min(7.0 * mean[i_t], max(0.12 * mean[i_t], x + (obs - g) / slope))
        if abs(slope) * x >= 3.5 * quantum:
            new_mean_t[i_t] = x
            new_var_t[i_t] = (quantum / abs(slope)) ** 2 + (0.012 * x) ** 2
            if count_new and i_t not in measured_set:
                added += 1
            measured_set.add(i_t)

    mean[:] = new_mean_t
    var[:] = new_var_t
    return added


def measure_tier_batch(
    problem,
    mean: list[float],
    var: list[float],
    allowed: list[list[int]],
    allowed_sets: list[set[int]],
    measured_set: set[int],
    max_fe_budget: int,
    evaluate_batch,
    saved_tiers: list | None = None,
) -> int:
    """Ukur durasi asli task lintas seluruh tier RAM (SMALL 500 -> MEDIUM 1000 -> LARGE/XLARGE 2-PE)
    dengan Empty-Anchor VM (`min_B == 0.0` mutlak!) + reinversi konsisten-diri 0-FE!"""
    n, m = problem.n, problem.m
    if max_fe_budget < 4:
        return 0

    ram_levels = sorted(set(problem.ram))
    probe_vms: list[tuple[int, int]] = []
    for rcap in ram_levels:
        cands = [j for j in range(m) if problem.ram[j] == rcap]
        z = min(cands, key=lambda j: (problem.pes[j], problem.mips[j]))
        probe_vms.append((rcap, z))

    tier_tasks: dict[int, list[int]] = {z: [] for _, z in probe_vms}
    for i in range(n):
        if i in measured_set or len(allowed[i]) <= 1:
            continue
        for _, z in probe_vms:
            if z in allowed_sets[i]:
                tier_tasks[z].append(i)
                break

    wM = float(problem.weights["makespan"])
    Mn = float(problem.bounds["makespan_norm"])
    all_cands: list[tuple[float, float, int, int]] = []
    for _, z in probe_vms:
        inv_m = 1.0 / problem.mips[z]
        for i in tier_tasks[z]:
            sig_est = (wM * mean[i] * inv_m) / Mn
            all_cands.append((mean[i], sig_est, z, i))

    all_cands.sort(key=lambda x: -x[0])
    chosen_by_z: dict[int, list[int]] = {z: [] for _, z in probe_vms}
    active_tiers: set[int] = set()
    budget_left = max_fe_budget
    for _, sig_est, z, i in all_cands:
        if sig_est < 0.0018:
            continue
        extra_base = 0 if z in active_tiers else 1
        if budget_left < 1 + extra_base:
            continue
        active_tiers.add(z)
        chosen_by_z[z].append(i)
        budget_left -= 1 + extra_base

    dl = problem.deadline
    total_new_measured = 0
    local_saved: list = []

    for _, z in probe_vms:
        targets = chosen_by_z[z]
        if not targets or evaluate_batch is None:
            continue

        # Pilih 1 Empty-Anchor VM `z_empty != z` agar `min_B == 0.0` mutlak di base & semua probe!
        # (Menghilangkan bias `min_B` -17% / +24% secara total!)
        cand_empty = [
            j
            for j in range(m)
            if j != z and all(any(v != z and v != j for v in allowed[i]) for i in range(n))
        ]
        z_empty = (
            min(cand_empty, key=lambda j: (problem.ram[j], problem.pes[j], problem.mips[j]))
            if cand_empty
            else None
        )

        det = DigitalTwin(problem, mean, [0.0] * n, safety=0.0, var_scale=0.0)
        queues: list[list[int]] = [[] for _ in range(m)]
        pe_free = [[0.0] * int(p) for p in problem.pes]
        order_init = sorted(range(n), key=lambda i: dl[i] if dl is not None else i)
        for i in order_init:
            alts = [j for j in allowed[i] if j != z and j != z_empty]
            if not alts:
                alts = [j for j in allowed[i] if j != z] or allowed[i]
            jp = min(alts, key=lambda j: min(pe_free[j]) + mean[i] / problem.mips[j])
            f = pe_free[jp]
            f[f.index(min(f))] += mean[i] / problem.mips[jp]
            queues[jp].append(i)
        if dl is not None:
            for j in range(m):
                queues[j].sort(key=lambda i: dl[i])

        vm_of = [0] * n
        for j, q in enumerate(queues):
            for idx in q:
                vm_of[idx] = j

        target_set = set(targets)
        ballast_pool = sorted(
            [i for i in range(n) if z in allowed_sets[i] and len(allowed[i]) > 1],
            key=lambda i: (0 if i in measured_set else 1, 0 if i not in target_set else 1, -mean[i]),
        )
        max_targ_dt = max(mean[i] for i in targets) / problem.mips[z]
        max_other_init = max(det.vm_stats(j, queues[j])[0] for j in range(m) if j != z)
        pe_z = [0.0] * int(problem.pes[z])
        for i in ballast_pool:
            if min(pe_z) >= 1.85 * max_other_init + max_targ_dt:
                break
            if vm_of[i] == z:
                continue
            queues[vm_of[i]].remove(i)
            queues[z].append(i)
            vm_of[i] = z
            k = pe_z.index(min(pe_z))
            pe_z[k] += mean[i] / problem.mips[z]
        if problem.pes[z] > 1:
            queues[z].sort(key=lambda i: -mean[i])

        base_stats = [det.vm_stats(j, queues[j]) for j in range(m)]
        C_base = [s[0] for s in base_stats]

        probes: list[tuple[int, int, dict[int, list[int]]]] = []
        for i in targets:
            a_src = vm_of[i]
            if a_src == z:
                alts = [j for j in allowed[i] if j != z and j != z_empty] or [j for j in allowed[i] if j != z]
                if not alts:
                    continue
                b_dst = min(alts, key=lambda j: C_base[j])
                ch = {z: [x for x in queues[z] if x != i], b_dst: queues[b_dst] + [i]}
            else:
                ch = {a_src: [x for x in queues[a_src] if x != i], z: queues[z] + [i]}
            probes.append((i, a_src, ch))

        items = [queues_to_solution(queues, n) + ("base",)]
        items += [queues_to_solution(queues, n, ch) + (k,) for k, (_, _, ch) in enumerate(probes)]
        res_map = {info: f for f, info in evaluate_batch(items)}
        if "base" not in res_map:
            continue
        f_base = res_map["base"]
        quantum = 10.0 ** (math.floor(math.log10(max(1e-6, f_base))) - 3)
        rec = (queues, probes, res_map, f_base, quantum)
        local_saved.append(rec)
        if saved_tiers is not None:
            saved_tiers.append(rec)
        total_new_measured += _invert_tier(
            problem, mean, var, measured_set, queues, probes, res_map, f_base, quantum, count_new=True
        )

    # Reinversi konsisten-diri (0 FE!) lintas seluruh tier tersimpan agar `mean_B` & `dSLA` konvergen!
    reinvert_list = saved_tiers if saved_tiers is not None else local_saved
    if reinvert_list and total_new_measured > 0:
        for _ in range(2):
            for queues, probes, res_map, f_base, quantum in reinvert_list:
                _invert_tier(
                    problem, mean, var, measured_set, queues, probes, res_map, f_base, quantum, count_new=False
                )

    return total_new_measured


# ---------------------------------------------------------------------------
# 5. Move Generators (Relocate + Size-Matched Swap + Targeted SLA/Cost/DI)
# ---------------------------------------------------------------------------
def _move_task(sch: FastSchedule, i: int, v: int, dl: Sequence[float] | None) -> dict[int, list[int]] | None:
    a = sch.vm_of[i]
    if v == a:
        return None
    qa = [k for k in sch.queues[a] if k != i]
    qv = list(sch.queues[v])
    qv.insert(_edd_pos(qv, i, dl), i)
    return {a: qa, v: qv}


def _late_tasks_vm(sch: FastSchedule, j: int) -> list[int]:
    tw = sch.twin
    if tw.deadline is None:
        return []
    dl = tw.deadline
    inv = tw.inv_mips[j]
    mean = tw.mean
    pe_t = [0.0] * tw.pes[j]
    late: list[int] = []
    for i in sch.queues[j]:
        k = 0 if len(pe_t) == 1 else pe_t.index(min(pe_t))
        pe_t[k] += mean[i] * inv
        if pe_t[k] > dl[i] + LATE_TOL:
            late.append(i)
    return late


def _random_change(sch: FastSchedule, rng: random.Random, ctx: dict) -> dict[int, list[int]] | None:
    dl = ctx["dl"]
    r = rng.random()
    if r < 0.44 or (dl is None and r >= 0.76):
        i = ctx["pick"](rng)
        al = ctx["allowed"][i]
        return _move_task(sch, i, al[int(rng.random() * len(al))], dl)
    if r < 0.76:
        i1 = ctx["pick"](rng)
        # 50% size-matched swap (0.5x..2.0x length), 50% bebas!
        if rng.random() < 0.50:
            mov_by_len = ctx["mov_by_len"]
            pos1 = ctx["len_pos"][i1]
            span = max(8, len(mov_by_len) // 6)
            lo = max(0, pos1 - span)
            hi = min(len(mov_by_len) - 1, pos1 + span)
            i2 = mov_by_len[rng.randint(lo, hi)]
        else:
            mov = ctx["movable"]
            i2 = mov[int(rng.random() * len(mov))]
        a, b = sch.vm_of[i1], sch.vm_of[i2]
        if a == b or b not in ctx["allowed_set"][i1] or a not in ctx["allowed_set"][i2]:
            return None
        qa = [k for k in sch.queues[a] if k != i1]
        qb = [k for k in sch.queues[b] if k != i2]
        qa.insert(_edd_pos(qa, i2, dl), i2)
        qb.insert(_edd_pos(qb, i1, dl), i1)
        return {a: qa, b: qb}
    # Intra-VM priority move (eject ke belakang atau geser acak)
    i = int(rng.random() * sch.twin.n)
    a = sch.vm_of[i]
    q = sch.queues[a]
    if len(q) <= 1:
        return None
    qn = [k for k in q if k != i]
    qn.insert(len(qn) if rng.random() < 0.35 else int(rng.random() * (len(qn) + 1)), i)
    return None if qn == q else {a: qn}


def _targeted_change(sch: FastSchedule, rng: random.Random, ctx: dict) -> dict[int, list[int]] | None:
    tw = sch.twin
    dl = ctx["dl"]
    al = ctx["allowed"]
    r = rng.random()
    if tw.Cmax and sch.tot_cost > 0.98 * tw.Cmax and r < 0.50:
        exp_j = max((j for j in range(sch.m) if sch.queues[j]), key=lambda j: tw.rate[j] * tw.inv_mips[j])
        tks = [t for t in sch.queues[exp_j] if len(al[t]) > 1]
        if tks:
            i = tks[int(rng.random() * len(tks))]
            cheap = sorted(al[i], key=lambda j: tw.rate[j] * tw.inv_mips[j])[:3]
            return _move_task(sch, i, cheap[int(rng.random() * len(cheap))], dl)
    if r < 0.42 or dl is None:
        # Pindah dari VM makespan/DI tertinggi ke VM teringan
        busiest = sch.c_top3[0][1] if rng.random() < 0.70 else sch.b_top3[0][1]
        tks = [t for t in sch.queues[busiest] if len(al[t]) > 1]
        if tks:
            i = tks[int(rng.random() * len(tks))]
            light = sorted((v for v in al[i] if v != busiest), key=lambda v: sch.C[v])[:4]
            if light:
                return _move_task(sch, i, light[int(rng.random() * len(light))], dl)
    elif r < 0.62:
        # Size-matched swap antara VM panas & VM dingin (sangat tajam untuk memecah plateau!)
        busiest = sch.c_top3[0][1]
        coldest = sch.b_bot3[int(rng.random() * min(3, len(sch.b_bot3)))][1]
        if busiest != coldest and sch.queues[busiest] and sch.queues[coldest]:
            t1s = [t for t in sch.queues[busiest] if coldest in ctx["allowed_set"][t]]
            t2s = [t for t in sch.queues[coldest] if busiest in ctx["allowed_set"][t]]
            if t1s and t2s:
                i1 = t1s[int(rng.random() * len(t1s))]
                i2 = min(t2s, key=lambda x: abs(tw.mean[x] - 0.75 * tw.mean[i1]))
                qa = [k for k in sch.queues[busiest] if k != i1]
                qb = [k for k in sch.queues[coldest] if k != i2]
                qa.insert(_edd_pos(qa, i2, dl), i2)
                qb.insert(_edd_pos(qb, i1, dl), i1)
                return {busiest: qa, coldest: qb}
    else:
        late_vms = [j for j in range(sch.m) if sch.stats[j][3] > 0.0 or sch.stats[j][4] > 0.25]
        if late_vms:
            j = late_vms[int(rng.random() * len(late_vms))]
            sr = rng.random()
            if sr < 0.25 and len(sch.queues[j]) >= 2:
                # Per-VM Moore-Hodgson repair!
                mg = (0.85, 0.95, 1.00, 1.10)[int(rng.random() * 4)]
                q_mh = moore_hodgson_queue(sch.queues[j], dl, tw.mean, tw.mips[j], tw.pes[j], mg)
                if q_mh != sch.queues[j]:
                    return {j: q_mh}
            lt = _late_tasks_vm(sch, j)
            if lt:
                i = lt[int(rng.random() * len(lt))]
                q = sch.queues[j]
                if (sr < 0.55 or len(al[i]) == 1) and q.index(i) > 0:
                    q2 = [k for k in q if k != i]
                    q2.insert(int(rng.random() * q.index(i)), i)
                    return {j: q2}
                faster = sorted((v for v in al[i] if v != j), key=lambda v: sch.C[v] * tw.inv_mips[v])[:4]
                if faster:
                    return _move_task(sch, i, faster[int(rng.random() * len(faster))], dl)
    return _random_change(sch, rng, ctx)


# ---------------------------------------------------------------------------
# 6. Fast Soft-Makespan Simulated Annealing + Exhaustive Digital-Twin Polish
# ---------------------------------------------------------------------------
def run_sa(
    sch: FastSchedule, rng: random.Random, ctx: dict, t_end: float, smooth0: float = 5.0, t0_scale: float = 1e-3
) -> FastSchedule:
    if not ctx["movable"]:
        return sch
    tw = sch.twin
    t_start = time.process_time()
    span = max(1e-6, t_end - t_start)
    T = t0_scale * max(0.1, abs(sch.F))
    best: FastSchedule | None = None
    tried = accepted = step = 0
    progress = 0.0
    tw.smooth = smooth0
    sch.refresh()
    while True:
        step += 1
        if (step & 255) == 0:
            progress = (time.process_time() - t_start) / span
            if progress >= 1.0:
                break
            if tw.smooth:
                tw.smooth = smooth0 * max(0.0, 1.0 - progress / 0.55) ** 2
                sch.refresh()
            target = 0.28 * (0.0015 / 0.28) ** progress
            if tried:
                T *= 1.25 if (accepted / tried) < target else 0.80
            tried = accepted = 0
        if progress > 0.35 and (step & 3) == 0:
            change = _targeted_change(sch, rng, ctx)
        else:
            change = _random_change(sch, rng, ctx)
        if change is None:
            continue
        F_new, st_new = sch.try_change(change)
        delta = F_new - sch.F
        if delta > 0.0:
            tried += 1
            if rng.random() >= math.exp(-delta / max(1e-12, T)):
                continue
            accepted += 1
        sch.apply(change, st_new, F_new)
        if tw.smooth == 0.0 and (best is None or F_new < best.F):
            best = sch.copy()
    tw.smooth = 0.0
    sch.refresh()
    return best if (best is not None and best.F < sch.F) else sch


def deterministic_twin_polish(sch: FastSchedule, ctx: dict, t_end: float, max_passes: int = 4) -> FastSchedule:
    """Coordinate-descent deterministik (best_relocate + hot/cold 2-opt swap + Moore-Hodgson) di Digital Twin (0 FE!)."""
    tw = sch.twin
    dl = ctx["dl"]
    al = ctx["allowed"]
    al_set = ctx["allowed_set"]
    mov = ctx["movable"]
    if not mov:
        return sch
    for _ in range(max_passes):
        if time.process_time() >= t_end:
            break
        improved = False
        # 1) Best-relocate (prioritaskan VM terpanas & task terlambat lebih dulu)
        hot_vms = {j for _, j in sch.c_top3}
        order = sorted(mov, key=lambda i: (0 if sch.vm_of[i] in hot_vms else 1, -tw.mean[i]))
        for idx_o, i in enumerate(order):
            if (idx_o & 31) == 0 and time.process_time() >= t_end:
                break
            u = sch.vm_of[i]
            qa = [k for k in sch.queues[u] if k != i]
            best_f = sch.F - 1e-11
            best_ch = None
            best_st = None
            for v in al[i]:
                if v == u:
                    continue
                qv = list(sch.queues[v])
                qv.insert(_edd_pos(qv, i, dl), i)
                ch = {u: qa, v: qv}
                f_n, st_n = sch.try_change(ch)
                if f_n < best_f:
                    best_f, best_ch, best_st = f_n, ch, st_n
            if best_ch is not None:
                sch.apply(best_ch, best_st, best_f)
                improved = True

        # 2) Hot <-> Cold 2-opt Swap Pass (memecah local optimum relocate tunggal untuk MS & DI!)
        if time.process_time() < t_end:
            hot_list = [j for _, j in sorted(((sch.C[j], j) for j in range(sch.m)), reverse=True)[:4]]
            cold_list = [j for _, j in sorted((sch.B[j], j) for j in range(sch.m))[:6]]
            for u in hot_list:
                if time.process_time() >= t_end:
                    break
                for v in cold_list:
                    if v == u or not sch.queues[u] or not sch.queues[v]:
                        continue
                    best_f = sch.F - 1e-11
                    best_ch = None
                    best_st = None
                    qu = sch.queues[u]
                    qv = sch.queues[v]
                    # Cek pasangan task yang saling kompatibel RAM
                    for i1 in qu:
                        if v not in al_set[i1]:
                            continue
                        qa = [k for k in qu if k != i1]
                        l1 = tw.mean[i1]
                        for i2 in qv:
                            if u not in al_set[i2]:
                                continue
                            l2 = tw.mean[i2]
                            if l2 >= 1.15 * l1:
                                continue
                            qa2 = list(qa)
                            qa2.insert(_edd_pos(qa2, i2, dl), i2)
                            qb2 = [k for k in qv if k != i2]
                            qb2.insert(_edd_pos(qb2, i1, dl), i1)
                            ch = {u: qa2, v: qb2}
                            f_n, st_n = sch.try_change(ch)
                            if f_n < best_f:
                                best_f, best_ch, best_st = f_n, ch, st_n
                    if best_ch is not None:
                        sch.apply(best_ch, best_st, best_f)
                        improved = True

        # 3) Exact Per-VM Moore-Hodgson Sweep
        if tw.deadline is not None and time.process_time() < t_end:
            prev_f = sch.F
            apply_moore_hodgson_all(sch, 1.0)
            if sch.F < prev_f - 1e-11:
                improved = True
        if not improved:
            break
    return sch


def make_ctx(problem, allowed: list[list[int]], mean: Sequence[float]) -> dict:
    movable = [i for i in range(problem.n) if len(allowed[i]) > 1]
    mov_by_len = sorted(movable, key=lambda i: mean[i])
    len_pos = {i: idx for idx, i in enumerate(mov_by_len)}
    cum: list[float] = []
    tot = 0.0
    for i in movable:
        tot += max(1.0, mean[i])
        cum.append(tot)

    def pick(r: random.Random) -> int:
        if r.random() < 0.45:
            return movable[int(r.random() * len(movable))]
        target = r.random() * tot
        idx = bisect.bisect_left(cum, target)
        return movable[min(len(movable) - 1, idx)]

    return {
        "allowed": allowed,
        "allowed_set": [set(a) for a in allowed],
        "movable": movable,
        "mov_by_len": mov_by_len,
        "len_pos": len_pos,
        "pick": pick,
        "dl": [float(x) for x in problem.deadline] if problem.deadline is not None else None,
    }


# ---------------------------------------------------------------------------
# 7. Main Solve Entrypoint
# ---------------------------------------------------------------------------
def solve(problem, evaluate, rng):
    t0 = time.process_time()
    w0 = time.monotonic()
    cpu_lim = problem.cpu_limit_s
    wall_lim = problem.time_limit_s
    cpu_end = t0 + CPU_STOP * cpu_lim
    wall_end = w0 + WALL_STOP * wall_lim
    n, m = problem.n, problem.m
    tight = (problem.budget / max(1, n)) <= 8.0

    def time_left(frac: float = 1.0) -> bool:
        return (time.process_time() - t0) < CPU_STOP * cpu_lim * frac and (time.monotonic() - w0) < WALL_STOP * wall_lim * frac

    allowed = [problem.eligible_vms(i) for i in range(n)]
    allowed_sets = [set(a) for a in allowed]

    seen: set[int] = set()
    best: dict = {"F": math.inf, "tie_score": math.inf, "sol": None}
    pareto_pool: list[tuple[float, float, tuple[list[int], list[int]]]] = []  # (F_oracle, sla_est, sol)

    def _update_best(fit: float, sol: tuple[list[int], list[int]], tie_score: float = math.inf) -> None:
        if fit < best["F"]:
            best["F"] = fit
            best["tie_score"] = tie_score
            best["sol"] = sol
        elif fit == best["F"] and tie_score < best["tie_score"] - 1e-9:
            best["tie_score"] = tie_score
            best["sol"] = sol

    def evaluate_batch(items: list[tuple[list[int], list[int], object]]) -> list[tuple[float, object]]:
        fresh = []
        for a, p, info in items:
            key = hash((tuple(a), tuple(p)))
            if key not in seen:
                seen.add(key)
                fresh.append((a, p, info))
        if not fresh or evaluate.remaining <= 0:
            return []
        fresh = fresh[: evaluate.remaining]
        results = evaluate([(a, p) for a, p, _ in fresh])
        out = []
        for (a, p, info), r in zip(fresh, results):
            if r.feasible and r.fitness is not None:
                out.append((r.fitness, info))
                if r.fitness < best["F"]:
                    _update_best(r.fitness, (list(a), list(p)), math.inf)
        return out

    # ------------------------------------------------------------------
    # TAHAP 1 (0 FE -> 1 FE): Kalibrasi 0-FE + Warm-Start Singkat
    # ------------------------------------------------------------------
    mean, var = calibrate_prior(problem.est_length)
    ctx = make_ctx(problem, allowed, mean)
    starts0 = build_initial_starts(problem, mean, allowed)
    tw0 = DigitalTwin(problem, mean, var, safety=0.85, var_scale=1.0, sla_mult=1.10)
    best_st0 = min(starts0, key=lambda k: FastSchedule(tw0, starts0[k]).F)
    first = run_sa(FastSchedule(tw0, starts0[best_st0]), rng, ctx, time.process_time() + 0.024 * cpu_lim)
    first = deterministic_twin_polish(first, ctx, time.process_time() + 0.008 * cpu_lim, max_passes=1)

    measured_set: set[int] = set()
    saved_tiers: list = []
    log: dict = {"start": best_st0}

    try:
        f_first = evaluate_batch([first.to_solution() + ("first",)])

        # ------------------------------------------------------------------
        # TAHAP 2A (Wave 1, STRICTLY < 9.4% FE!): 3-Tier Cascade + Empty-Anchor VM
        # ------------------------------------------------------------------
        fe_10_cap = int(0.094 * problem.budget)
        wave1_budget = max(0, fe_10_cap - evaluate.used - 6)
        n_m1 = measure_tier_batch(
            problem, mean, var, allowed, allowed_sets, measured_set, wave1_budget, evaluate_batch, saved_tiers
        )
        log["m1"] = n_m1

        wM = float(problem.weights["makespan"])
        Mn = float(problem.bounds["makespan_norm"])
        min_mips = min(problem.mips)
        unmeas_sig = sum(
            1 for i in range(n) if i not in measured_set and len(allowed[i]) > 1 and (wM * mean[i] / (min_mips * Mn)) >= 0.0022
        )
        need_wave2 = tight and unmeas_sig >= 12 and evaluate.remaining > int(0.18 * problem.budget)
        w1_kept: list[tuple[float, list[list[int]]]] = []

        if need_wave2 and time_left(0.50):
            # Wave 1: 2 SA tajam berdurasi penuh SEBELUM 10% FE (memaksimalkan E @ 10% di P-G-T & P-R-T!)
            ctx1 = make_ctx(problem, allowed, mean)
            tw1_a = DigitalTwin(problem, mean, var, safety=0.35, var_scale=0.65, sla_mult=1.08)
            tw1_b = DigitalTwin(problem, mean, var, safety=0.80, var_scale=1.00, sla_mult=1.20)
            st1 = build_initial_starts(problem, mean, allowed)
            b1 = min(st1, key=lambda k: FastSchedule(tw1_a, st1[k]).F)
            s1a = run_sa(FastSchedule(tw1_a, st1[b1]), rng, ctx1, time.process_time() + 0.085 * cpu_lim)
            s1a = deterministic_twin_polish(s1a, ctx1, time.process_time() + 0.025 * cpu_lim, max_passes=2)
            s1b = run_sa(FastSchedule(tw1_b, st1["lpt_mct"]), rng, ctx1, time.process_time() + 0.050 * cpu_lim)
            s1b = deterministic_twin_polish(s1b, ctx1, time.process_time() + 0.015 * cpu_lim, max_passes=2)
            w1_out = evaluate_batch(
                [
                    s1a.to_solution() + (s1a.queues,),
                    s1b.to_solution() + (s1b.queues,),
                ]
            )
            for fw1, qw1 in w1_out:
                w1_kept.append((fw1, qw1))
            log["fe_w1"] = evaluate.used

            # TAHAP 2B (Wave 2: 10%..23.5% FE pada tight) + cross-wave 0-FE reinversi!
            fe_25_cap = math.ceil(0.25 * problem.budget) - 8
            wave2_budget = max(0, fe_25_cap - evaluate.used)
            n_m2 = measure_tier_batch(
                problem, mean, var, allowed, allowed_sets, measured_set, wave2_budget, evaluate_batch, saved_tiers
            )
            log["m2"] = n_m2
        log["meas_tot"] = len(measured_set)
        log["fe_post_id"] = evaluate.used

        # ------------------------------------------------------------------
        # TAHAP 3 (0 FE -> 5 FE): Full Measured Digital-Twin Portfolio
        # (3 jangkar pure-F berdurasi penuh + 2 Two-Phase High-SLA SA -> Rubric-Phi Polish!)
        # ------------------------------------------------------------------
        ctx = make_ctx(problem, allowed, mean)
        tw_exact = DigitalTwin(problem, mean, var, safety=0.15, var_scale=0.35, sla_mult=1.00)
        tw_det = DigitalTwin(problem, mean, [0.0] * n, safety=0.0, var_scale=0.0, sla_mult=1.00)
        tw_rob1 = DigitalTwin(problem, mean, var, safety=0.55, var_scale=0.85, sla_mult=1.00)
        tw_phi = DigitalTwin(problem, mean, var, safety=0.15, var_scale=0.35, sla_mult=1.75)
        tw_hi1 = DigitalTwin(problem, mean, var, safety=0.16, var_scale=0.38, sla_mult=2.80)
        tw_hi2 = DigitalTwin(problem, mean, var, safety=0.16, var_scale=0.38, sla_mult=4.50)

        starts = build_initial_starts(problem, mean, allowed)
        b_ex = min(starts, key=lambda k: FastSchedule(tw_exact, starts[k]).F)
        b_hi = min(starts, key=lambda k: FastSchedule(tw_hi1, starts[k]).F)

        s3_scale = 0.72 if need_wave2 else 0.84
        # (name, tw_sa, tw_polish, q0, sa_share, polish_share)
        sa_plan = [
            ("sa_exact", tw_exact, tw_exact, starts[b_ex], 0.098 * s3_scale, 0.025 * s3_scale),
            ("sa_det", tw_det, tw_det, starts["lpt_mct"], 0.088 * s3_scale, 0.023 * s3_scale),
            ("2ph_2.8", tw_hi1, tw_phi, starts[b_hi], 0.095 * s3_scale, 0.028 * s3_scale),
            ("2ph_4.5", tw_hi2, tw_phi, starts["edd_mct"], 0.095 * s3_scale, 0.028 * s3_scale),
            ("sa_rob1", tw_rob1, tw_rob1, starts["cg_bal"], 0.060 * s3_scale, 0.018 * s3_scale),
        ]
        cands: list[tuple[str, FastSchedule]] = [("first", first)]
        for fw1, qw1 in w1_kept:
            sc_w1d = FastSchedule(tw_det, qw1)
            sla_w1 = sc_w1d.sla_metric()
            sol_w1 = queues_to_solution(qw1, n)
            _update_best(fw1, sol_w1, sc_w1d.F + 0.23 * sla_w1)
            pareto_pool.append((fw1, sla_w1, sol_w1))
        for nm, tw_sa, tw_pl, q0, sa_sh, pol_sh in sa_plan:
            if not time_left(0.84):
                break
            sc = run_sa(FastSchedule(tw_sa, q0), rng, ctx, time.process_time() + sa_sh * cpu_lim)
            if tw_pl is not tw_sa:
                sc = FastSchedule(tw_pl, sc.queues)
            sc = deterministic_twin_polish(sc, ctx, time.process_time() + pol_sh * cpu_lim, max_passes=4)
            cands.append((nm, sc))

        eval_items = [sc.to_solution() + (idx,) for idx, (_, sc) in enumerate(cands[1:], 1)]
        out = evaluate_batch(eval_items)
        out += [(f, 0) for f, _ in f_first]
        best_phi_queues: list[list[int]] | None = None
        best_phi_val = math.inf
        if out:
            scored_s3 = []
            for f_val, idx in out:
                sc_det = FastSchedule(tw_det, cands[idx][1].queues)
                sla_v = sc_det.sla_metric()
                tie_s = sc_det.F + 0.20 * sla_v
                phi_v = f_val + 0.20 * sla_v
                sol_v = cands[idx][1].to_solution()
                _update_best(f_val, sol_v, tie_s)
                pareto_pool.append((f_val, sla_v, sol_v))
                scored_s3.append((f_val, tie_s, idx))
                if phi_v < best_phi_val:
                    best_phi_val = phi_v
                    best_phi_queues = [list(q) for q in cands[idx][1].queues]
            scored_s3.sort(key=lambda x: (x[0], x[1]))
            f_cur, _, win_idx = scored_s3[0]
            cur = FastSchedule(tw_exact, cands[win_idx][1].queues)
            log["warm"] = (cands[win_idx][0], f_cur)
        else:
            f_cur = best["F"]
            cur = FastSchedule(tw_exact, first.queues)

        # ------------------------------------------------------------------
        # TAHAP 4 (Sisa FE): Digital-Twin-Guided Oracle Local Search
        # + Multi-Tier Combo Acceptance + Rank Compression + gVisor Pacing!
        # ------------------------------------------------------------------
        base_k = 10 if tight else (28 if n >= 800 else 20)
        t_p4_w0 = time.monotonic()
        fe_p4_0 = evaluate.used
        n_accept = 0
        final_sla_switched = False
        final_pareto_done = False

        def _sync_best_cur(f_val: float, sch_cur: FastSchedule) -> None:
            sc_d = FastSchedule(tw_det, sch_cur.queues)
            sla_d = sc_d.sla_metric()
            sol_d = sch_cur.to_solution()
            _update_best(f_val, sol_d, sc_d.F + 0.24 * sla_d)
            pareto_pool.append((f_val, sla_d, sol_d))

        # Deteksi model-mismatch (mis. hidden VM MIPS jitter): bila error prediksi > 2.5%,
        # tingkatkan eksplorasi oracle di Stage 4 & nonaktifkan Pareto override berbasis SLA_hat!
        model_gap = abs(f_cur - FastSchedule(tw_det, cur.queues).F) / max(1e-6, f_cur) if math.isfinite(f_cur) else 0.0
        n_rand_frac = 0.45 if model_gap > 0.025 else 0.22
        log["mgap"] = round(model_gap, 4)

        while evaluate.remaining > 0 and time_left(1.0) and ctx["movable"]:
            fe_frac = evaluate.used / max(1, problem.budget)
            wall_frac = (time.monotonic() - w0) / max(0.1, WALL_STOP * wall_lim)
            cpu_frac = (time.process_time() - t0) / max(0.1, CPU_STOP * cpu_lim)
            eff_prog = max(fe_frac, wall_frac, cpu_frac)

            # Adaptive Pure Phase-4 gVisor wall-time pacing
            k_fe = base_k
            p4_fe = evaluate.used - fe_p4_0
            p4_w = time.monotonic() - t_p4_w0
            if p4_fe >= 200 and p4_w >= 2.0:
                rate = p4_fe / p4_w
                rem_w = max(0.1, WALL_STOP * wall_lim - (time.monotonic() - w0))
                proj_w = evaluate.remaining / max(1.0, rate)
                if proj_w > rem_w * 2.0:
                    k_fe = min(96, base_k * 4)
                elif proj_w > rem_w * 1.45:
                    k_fe = min(64, int(base_k * 2.5))
                elif proj_w > rem_w * 1.12:
                    k_fe = min(40, int(base_k * 1.6))
            k_fe = max(4, min(k_fe, evaluate.remaining))

            # Final 12% progress: fokus SLA tie-break lebih tajam di surrogate
            if not final_sla_switched and eff_prog >= 0.88 and problem.deadline is not None:
                final_sla_switched = True
                tw_end = DigitalTwin(problem, mean, var, safety=0.15, var_scale=0.30, sla_mult=1.85)
                cur = FastSchedule(tw_end, cur.queues)

            # Sapuan Final Pareto + Moore-Hodgson (8 FE @ eff_prog >= 0.86, SESUDAH checkpoint 50% FE!)
            if (
                not final_pareto_done
                and ((eff_prog >= 0.86 and fe_frac >= 0.51) or max(wall_frac, cpu_frac) >= 0.90)
                and problem.deadline is not None
                and evaluate.remaining >= 8
            ):
                final_pareto_done = True
                p_cands: list[tuple[list[int], list[int], list[list[int]]]] = []
                # 1) 4 varian margin Moore-Hodgson pada jadwal pure-F terbaik saat ini
                for mg in (0.86, 0.95, 1.00, 1.12):
                    qs_m = [
                        moore_hodgson_queue(cur.queues[j], cur.twin.deadline, mean, problem.mips[j], int(problem.pes[j]), mg)
                        for j in range(m)
                    ]
                    p_cands.append(queues_to_solution(qs_m, n) + (qs_m,))
                # 2) Polish 2-opt tambahan pada juara Phi Stage 3 (memeras sisa fitness & SLA!)
                if best_phi_queues is not None and time_left(0.96):
                    for tw_ref in (tw_phi, tw_exact):
                        sc_r = deterministic_twin_polish(
                            FastSchedule(tw_ref, best_phi_queues), ctx, time.process_time() + 0.022 * cpu_lim, max_passes=3
                        )
                        p_cands.append(sc_r.to_solution() + (sc_r.queues,))
                # 3) Two-Phase singkat dari cur.queues (SA sla=3.8 -> Polish tw_phi) bila masih ada CPU
                if time_left(0.95):
                    tw_hi_f = DigitalTwin(problem, mean, var, safety=0.16, var_scale=0.38, sla_mult=3.80)
                    sc_p = run_sa(
                        FastSchedule(tw_hi_f, cur.queues), rng, ctx, time.process_time() + 0.045 * cpu_lim, smooth0=2.5
                    )
                    sc_p = deterministic_twin_polish(
                        FastSchedule(tw_phi, sc_p.queues), ctx, time.process_time() + 0.020 * cpu_lim, max_passes=3
                    )
                    p_cands.append(sc_p.to_solution() + (sc_p.queues,))
                p_out = evaluate_batch(p_cands)
                for pf, qs_p in p_out:
                    sc_pd = FastSchedule(tw_det, qs_p)
                    sla_pd = sc_pd.sla_metric()
                    sol_pd = queues_to_solution(qs_p, n)
                    _update_best(pf, sol_pd, sc_pd.F + 0.24 * sla_pd)
                    pareto_pool.append((pf, sla_pd, sol_pd))
                    if pf < f_cur:
                        cur = FastSchedule(cur.twin, qs_p)
                        f_cur = pf
                        n_accept += 1

            pool_sz = max(k_fe * 3, min(84, k_fe * 4))
            neighbours: list[tuple[float, dict[int, tuple], dict[int, list[int]]]] = []
            for q_idx in range(pool_sz):
                ch = _targeted_change(cur, rng, ctx) if (q_idx % 2 == 0) else _random_change(cur, rng, ctx)
                if ch is not None:
                    f_t, st_t = cur.try_change(ch)
                    neighbours.append((f_t, st_t, ch))
            if not neighbours:
                continue
            neighbours.sort(key=lambda x: x[0])
            n_rand = max(1, round(n_rand_frac * k_fe))
            chosen = neighbours[: max(1, k_fe - n_rand)]
            rest = neighbours[max(1, k_fe - n_rand) :]
            if rest and n_rand > 0:
                chosen += rng.sample(rest, min(n_rand, len(rest)))

            out = evaluate_batch([cur.to_solution(nb[2]) + (nb,) for nb in chosen])
            if not out:
                continue

            improving = [(fn, nb) for fn, nb in out if fn < f_cur]
            if improving:
                improving.sort(key=lambda x: (x[0], x[1][0]))
                best_fn, best_nb = improving[0]
                applied_combo = False
                if len(improving) >= 2 and evaluate.remaining > 0 and time_left(1.0):
                    combo_items = []
                    for cap in (2, 4, min(8, len(improving))):
                        if cap > len(improving):
                            continue
                        merged: dict[int, list[int]] = {}
                        used_vms: set[int] = set()
                        cnt = 0
                        for _, (_, _, ch_m) in improving[:cap]:
                            if not (used_vms & set(ch_m.keys())):
                                merged.update(ch_m)
                                used_vms.update(ch_m.keys())
                                cnt += 1
                        if cnt >= 2:
                            combo_items.append(cur.to_solution(merged) + (merged,))
                    if combo_items:
                        c_out = evaluate_batch(combo_items)
                        if c_out:
                            c_best_f, c_merged = min(c_out, key=lambda x: x[0])
                            if c_best_f < best_fn:
                                f_m, st_m = cur.try_change(c_merged)
                                cur.apply(c_merged, st_m, f_m)
                                f_cur = c_best_f
                                _sync_best_cur(f_cur, cur)
                                n_accept += 1
                                applied_combo = True
                if not applied_combo:
                    cur.apply(best_nb[2], best_nb[1], best_nb[0])
                    f_cur = best_fn
                    _sync_best_cur(f_cur, cur)
                    n_accept += 1
            else:
                # Plateau walk aman pada 4 angka penting: perbarui juga best["sol"] saat DigitalTwin membaik!
                ties = [(fn, nb) for fn, nb in out if fn == f_cur]
                if ties:
                    ties.sort(key=lambda x: x[1][0])
                    fn, (F_tw, st_tw, ch_tw) = ties[0]
                    if F_tw < cur.F - 1e-9:
                        cur.apply(ch_tw, st_tw, F_tw)
                        _sync_best_cur(f_cur, cur)
                        n_accept += 1
        log["ls_acc"] = n_accept
    except BudgetExhausted:
        pass

    # Seleksi Akhir Sadar-Rubrik (0.60 Q + 0.15 K) berbasis Two-Phase Pareto Frontier:
    # Phi = F_oracle + 0.26 * SLA_hat dengan pagar aman dF <= 1.05% F* (nonaktif bila model_gap > 2.5%)!
    final_sol = best["sol"] if best["sol"] is not None else first.to_solution()
    if (
        problem.deadline is not None
        and pareto_pool
        and len(measured_set) >= int(0.35 * n)
        and log.get("mgap", 0.0) <= 0.025
    ):
        f_star = best["F"]
        max_trade = 0.0105 * f_star
        beta_k = 0.26
        eligible = [(f_v + beta_k * s_v, f_v, s_v, sol_v) for f_v, s_v, sol_v in pareto_pool if f_v <= f_star + max_trade]
        if eligible:
            eligible.sort(key=lambda x: (x[0], x[1]))
            pick_phi, pick_f, pick_s, pick_sol = eligible[0]
            final_sol = pick_sol
            log["pareto"] = (round(f_star, 4), round(pick_f, 4), round(pick_s, 4))

    print(
        f"[{ALGO}] {log} FE={evaluate.used}/{problem.budget} best={best['F']:.5g} "
        f"cpu={time.process_time() - t0:.2f}s/{cpu_lim:.0f}s wall={time.monotonic() - w0:.2f}s/{wall_lim:.0f}s",
        file=sys.stderr,
    )
    return final_sol


if __name__ == "__main__":
    run(solve)
