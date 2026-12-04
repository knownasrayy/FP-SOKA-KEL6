"""Track B — Surrogate-Assisted Local Search (Anggota 2, Kelompok C-6) — `track_b_v1.py`.

Nama algoritma: MomentLS-C6 (Calibrated Moment-Surrogate Local Search).

Alur solve():
  1. KALIBRASI SURROGATE (0 FE): est_length meleset (rata-rata |log galat| ±0.3). Model galat resmi ada di
     soka-kit/calibration.json: est = length × r, distribusi r bergantung pada PERINGKAT panjang task di
     dalam instance. Generator itu disimulasikan pada est_length instance sendiri → posterior
     E[length | est] & Var[length | est] per task (tanpa data aktual, tanpa FE, berlaku untuk semua family).
  2. MOMENT SURROGATE + ADAPTIVE SA (0 FE): tiap task = (mean, variance). Waktu selesai di antrean VM
     dipropagasikan sebagai jumlah mean & variance → SLA dihitung sebagai PELUANG terlambat & EKSPEKTASI
     tardiness, dan completion VM = mean + κ·sd (makespan robust: E[max] > max E). Evaluasi delta O(n/m) (hanya VM yang berubah dihitung ulang). SA memakai suhu adaptif
     (target rasio penerimaan) + continuation "makespan halus" agar lepas dari plateau max (penting untuk
     instance heavy-tail SDSC/Synthetic). Empat run SA (varian model sd 1.0 / 0.5 / 0 dan bobot penghalus) + EDD-MCT jadi kandidat.
  3. LOCAL SEARCH PADA EVALUATOR (pemakai FE): warm start = evaluasi resmi 5 kandidat; lalu per batch
     bangkitkan tetangga (relocate, swap antar VM, geser urutan dalam VM, + operator terarah: task
     kritis di VM makespan, rescue task terlambat, repair cost_max), saring dengan moment surrogate,
     kirim top-k + sebagian kandidat acak ke evaluate(). FE dedup cache (hash assign+prio). Bila fitness
     resmi sama (pembulatan 4 angka penting) dipakai surrogate sebagai tie-break. Move membaik yang
     menyentuh VM berbeda digabung (1 FE). Saat macet: Thompson kick (sampel panjang dari posterior →
     optimasi ulang singkat dari incumbent → 1 FE).

Guard: CPU time 75% cpu_limit_s, wall-clock 80% time_limit_s, BudgetExhausted, log hanya ke stderr,
rng dari judge. Hanya stdlib + numpy, satu berkas.
"""
from __future__ import annotations

import math
from bisect import bisect_left
import sys
import time

import numpy as np

from soka_sdk import BudgetExhausted, run

ALGO = "MomentLS-C6"
LATE_TOL = 0.05
DIRECT_FRAC = 0.3   # porsi kandidat FE tanpa saringan surrogate
KICK_STALL = 25     # batch tanpa perbaikan sebelum Thompson kick
KICK_MAX_FAIL = 5   # kick dimatikan setelah gagal berturut-turut sebanyak ini
SMOOTH_THETA = 0.85
SMOOTH0 = 8.0       # bobot awal continuation makespan-halus pada SA 0-FE
SQRT2 = math.sqrt(2.0)
INV_SQRT2PI = 1.0 / math.sqrt(2.0 * math.pi)

# Tabel kuantil rasio r = est/length per bin peringkat panjang (20 bin × 51 kuantil),
# disalin dari soka-kit/calibration.json → estimate_error.conditional_table.values (data publik kit).
RATIO_TABLE = (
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


# =============================================================================== 1. model panjang
def build_length_model(est, reps=40, seed=20261204):
    """Posterior mean & variance panjang aktual tiap task, hanya dari est_length + tabel kalibrasi.

    Simulasi: anggap populasi panjang aktual ≈ sebaran est, beri tiap panjang bin peringkat (20 bin),
    tarik r dari kuantil bin itu, hitung est sintetis = length × r. Lalu regresi non-parametrik
    log(length/est) terhadap log(est) → mean & sd koreksi per task. Seed internal tetap agar model
    identik di semua seed judge (menjaga Consistency).
    """
    g = np.random.default_rng(seed)
    est = np.asarray(est, dtype=float)
    n = est.size
    T = np.asarray(RATIO_TABLE, dtype=float)
    base = np.sort(est)
    Ls = np.repeat(base, reps)
    b = np.repeat(np.minimum(19, (np.arange(n) * 20) // n), reps)
    u = g.random(Ls.size) * 50.0
    lo = u.astype(int)
    fr = u - lo
    r = T[b, lo] * (1.0 - fr) + T[b, np.minimum(lo + 1, 50)] * fr
    Es = Ls * r
    le = np.log(Es)
    lr = np.log(Ls) - le
    order = np.argsort(le, kind="stable")
    nb = int(max(8, min(40, n // 8)))
    chunks = np.array_split(order, nb)
    cen = np.array([np.median(le[c]) for c in chunks]) + np.arange(nb) * 1e-9
    mf = np.array([lr[c].mean() for c in chunks])
    sf = np.array([lr[c].std() for c in chunks])
    x = np.log(np.maximum(est, 1.0))
    mlog = np.interp(x, cen, mf)
    slog = np.interp(x, cen, sf)
    mean = est * np.exp(mlog + 0.5 * slog * slog)
    var = mean * mean * (np.exp(slog * slog) - 1.0)
    return mean.tolist(), var.tolist()


# =============================================================================== 2. moment surrogate
class MomentModel:
    """Surrogate fitness dengan panjang task acak (mean, variance). sd_scale=0 → deterministik."""

    def __init__(self, problem, mean, var, sd_scale=1.0, kappa=0.0, smooth=0.0):
        self.n, self.m = problem.n, problem.m
        self.mips = [float(x) for x in problem.mips]
        self.pes = [int(x) for x in problem.pes]
        self.rate = [float(x) for x in problem.rate]
        self.dl = list(problem.deadline) if problem.deadline is not None else None
        self.mean = list(mean)
        s2 = sd_scale * sd_scale
        self.var = [v * s2 for v in var]
        self.smooth = smooth  # bobot penghalus makespan (hanya untuk pencarian, bukan fitness resmi)
        self.kappa = kappa  # makespan robust: completion VM = mean + kappa·sd (≈ E[max] > max E)
        w = problem.weights
        self.wM, self.wC, self.wI = w["makespan"], w["cost"], w["imbalance"]
        self.wS = w.get("sla", 0.0) if self.dl is not None else 0.0
        self.lam = w.get("lambda", 3.0)
        self.Mn = problem.bounds["makespan_norm"]
        self.Cn = problem.bounds["cost_norm"]
        self.D = problem.constraints.get("deadline_s") or None
        self.Cmax = problem.constraints.get("cost_max") or None

    def vm_stats(self, j, seq):
        """(completion, busy/pes, cost, Σ E[tardiness], Σ P[late]) satu VM untuk urutan `seq`."""
        inv = 1.0 / self.mips[j]
        inv2 = inv * inv
        mean, var, dl = self.mean, self.var, self.dl
        use_sla = self.wS > 0.0
        tard = late = busy = 0.0
        k = self.pes[j]
        if k == 1:
            t = v = 0.0
            for i in seq:
                e = mean[i] * inv
                t += e
                v += var[i] * inv2
                if use_sla:
                    a, b = _risk(t, v, dl[i])
                    tard += a
                    late += b
            busy = t
            C = t + self.kappa * math.sqrt(v)
        else:
            ft = [0.0] * k
            fv = [0.0] * k
            for i in seq:
                x = 0
                for y in range(1, k):
                    if ft[y] < ft[x]:
                        x = y
                e = mean[i] * inv
                busy += e
                t = ft[x] + e
                v = fv[x] + var[i] * inv2
                ft[x] = t
                fv[x] = v
                if use_sla:
                    a, b = _risk(t, v, dl[i])
                    tard += a
                    late += b
            kp = self.kappa
            C = max(ft[x] + kp * math.sqrt(fv[x]) for x in range(k))
        return C, busy / k, busy * self.rate[j], tard, late

    def compose(self, Cmax, cost, Bmax, Bmin, Bsum, tard, late):
        meanB = Bsum / self.m
        di = (Bmax - Bmin) / meanB if meanB > 0 else 0.0
        F = self.wM * Cmax / self.Mn + self.wC * cost / self.Cn + self.wI * di
        if self.wS:
            F += self.wS * (tard / self.n / self.Mn + late / self.n)
        pen = 0.0
        if self.D:
            pen += max(0.0, Cmax - self.D) / self.D
        if self.Cmax:
            pen += max(0.0, cost - self.Cmax) / self.Cmax
        return F + self.lam * pen


def _risk(t, v, d):
    """E[max(0, X-d)] dan P[X > d + tol] untuk X ~ Normal(t, v)."""
    if v <= 1e-18:
        g = t - d
        return (g if g > 0.0 else 0.0), (1.0 if g > LATE_TOL else 0.0)
    s = math.sqrt(v)
    z = (t - d) / s
    if z < -7.0:
        return 0.0, 0.0
    if z > 7.0:
        return t - d, 1.0
    Phi = 0.5 * (1.0 + math.erf(z / SQRT2))
    tard = s * INV_SQRT2PI * math.exp(-0.5 * z * z) + (t - d) * Phi
    zl = z - LATE_TOL / s
    return tard, 0.5 * (1.0 + math.erf(zl / SQRT2))


# =============================================================================== 3. state + moves
class Ctx:
    """Data statis untuk pencarian: eligibility RAM, task yang bisa dipindah, sampler berbasis ukuran."""

    def __init__(self, problem, size):
        n = problem.n
        self.n, self.m = n, problem.m
        self.dl = list(problem.deadline) if problem.deadline is not None else None
        self.elig = [problem.eligible_vms(i) for i in range(n)]
        self.elig_sets = [set(e) for e in self.elig]
        self.movable = [i for i in range(n) if len(self.elig[i]) > 1]
        self.size = list(size)
        cum, tot = [], 0.0
        for i in self.movable:
            tot += size[i]
            cum.append(tot)
        self.cum, self.tot = cum, tot

    def pick(self, rng):
        """50% task acak seragam, 50% proporsional panjang (task besar lebih sering dipindah)."""
        mv = self.movable
        if rng.random() < 0.5 or self.tot <= 0.0:
            return mv[int(rng.random() * len(mv))]
        k = bisect_left(self.cum, rng.random() * self.tot)
        return mv[min(k, len(mv) - 1)]


class State:
    """Jadwal sebagai urutan task per VM + statistik per VM untuk evaluasi delta O(n/m)."""

    def __init__(self, model, seqs):
        self.md = model
        self.m = model.m
        self.seqs = [list(s) for s in seqs]
        self.where = [0] * model.n
        for j, s in enumerate(self.seqs):
            for i in s:
                self.where[i] = j
        self.C = [0.0] * self.m
        self.B = [0.0] * self.m
        self.cost = [0.0] * self.m
        self.tard = [0.0] * self.m
        self.late = [0.0] * self.m
        for j in range(self.m):
            self._set(j, model.vm_stats(j, self.seqs[j]))
        self.F = self.full_obj()

    def _set(self, j, st):
        self.C[j], self.B[j], self.cost[j], self.tard[j], self.late[j] = st

    def full_obj(self):
        C = self.C
        Cmax = max(C)
        F = self.md.compose(Cmax, sum(self.cost), max(self.B), min(self.B), sum(self.B),
                            sum(self.tard), sum(self.late))
        sm = self.md.smooth
        if sm > 0.0:  # makespan halus: VM yang hampir maksimum ikut "didorong" turun (hindari plateau max)
            th = SMOOTH_THETA * Cmax
            ex = 0.0
            for c in C:
                if c > th:
                    ex += c - th
            F += sm * self.md.wM * ex / (self.m * self.md.Mn)
        return F

    def trial(self, changes):
        """Objective bila VM di `changes` ({j: seq_baru}) diganti, tanpa mengubah state."""
        old = {}
        stats = {}
        for j, s in changes.items():
            old[j] = (self.C[j], self.B[j], self.cost[j], self.tard[j], self.late[j])
            st = self.md.vm_stats(j, s)
            stats[j] = st
            self._set(j, st)
        F = self.full_obj()
        for j, o in old.items():
            self._set(j, o)
        return F, stats

    def commit(self, changes, stats, F):
        for j, s in changes.items():
            self.seqs[j] = s
            for i in s:
                self.where[i] = j
            self._set(j, stats[j])
        self.F = F

    def snapshot(self):
        return ([list(s) for s in self.seqs], self.C[:], self.B[:], self.cost[:], self.tard[:],
                self.late[:], self.F)

    def restore(self, snap):
        seqs, self.C, self.B, self.cost, self.tard, self.late, self.F = snap
        self.seqs = seqs
        for j, s in enumerate(seqs):
            for i in s:
                self.where[i] = j

    def copy(self):
        st = State.__new__(State)
        st.md, st.m = self.md, self.m
        st.seqs = [list(s) for s in self.seqs]
        st.where = self.where[:]
        st.C, st.B, st.cost, st.tard, st.late = self.C[:], self.B[:], self.cost[:], self.tard[:], self.late[:]
        st.F = self.F
        return st

    def solution(self):
        n = self.md.n
        assign = [0] * n
        prio = [0.0] * n
        for j, s in enumerate(self.seqs):
            for p, i in enumerate(s):
                assign[i] = j
                prio[i] = float(p)
        return assign, prio


def insert_pos(seq, i, dl):
    """Posisi sisip EDD: sebelum task pertama yang deadline-nya lebih besar."""
    if dl is None:
        return len(seq)
    d = dl[i]
    for p, k in enumerate(seq):
        if dl[k] > d:
            return p
    return len(seq)


def propose(st, rng, cx):
    """Satu move acak (relocate / swap antar VM / geser urutan dalam VM) → {vm: seq_baru} atau None."""
    r = rng.random()
    seqs, where, dl = st.seqs, st.where, cx.dl
    if r < 0.45 or (r >= 0.75 and dl is None):  # relocate
        i = cx.pick(rng)
        e = cx.elig[i]
        v = e[int(rng.random() * len(e))]
        a = where[i]
        if v == a:
            return None
        sa = [k for k in seqs[a] if k != i]
        sv = list(seqs[v])
        sv.insert(insert_pos(sv, i, dl), i)
        return {a: sa, v: sv}
    if r < 0.75:  # swap antar VM
        i1 = cx.pick(rng)
        i2 = cx.movable[int(rng.random() * len(cx.movable))]
        a, b = where[i1], where[i2]
        if a == b or b not in cx.elig_sets[i1] or a not in cx.elig_sets[i2]:
            return None
        sa = [k for k in seqs[a] if k != i1]
        sb = [k for k in seqs[b] if k != i2]
        sa.insert(insert_pos(sa, i2, dl), i2)
        sb.insert(insert_pos(sb, i1, dl), i1)
        return {a: sa, b: sb}
    # geser posisi satu task di dalam VM-nya (mengatur SLA)
    i = int(rng.random() * cx.n)
    a = where[i]
    s = seqs[a]
    if len(s) < 2:
        return None
    p_old = s.index(i)
    s2 = s[:p_old] + s[p_old + 1:]
    p = len(s2) if rng.random() < 0.3 else int(rng.random() * (len(s2) + 1))
    if p == p_old:
        return None
    s2.insert(p, i)
    return {a: s2}


def mean_late_tasks(st, j, dl):
    """Task di VM j yang (menurut mean model) selesai melewati deadline."""
    md = st.md
    inv = 1.0 / md.mips[j]
    k = md.pes[j]
    ft = [0.0] * k
    late = []
    for i in st.seqs[j]:
        x = ft.index(min(ft))
        ft[x] += md.mean[i] * inv
        if ft[x] > dl[i] + LATE_TOL:
            late.append(i)
    return late


def propose_targeted(st, rng, cx):
    """Operator Track B yang terarah:
    - critical : pindahkan task dari VM dengan completion terbesar (penentu makespan) ke VM ringan;
    - late     : selamatkan task yang diprediksi terlambat ke VM lain yang lebih cepat/ringan;
    - cost     : bila estimasi biaya melewati cost_max, pindahkan task dari VM mahal ke VM murah."""
    md = st.md
    seqs, where, dl = st.seqs, st.where, cx.dl
    r = rng.random()
    i = -1
    if md.Cmax and sum(st.cost) > 0.98 * md.Cmax and r < 0.5:
        hi = max(range(st.m), key=lambda j: (md.rate[j] / md.mips[j]) if seqs[j] else -1.0)
        cand = [t for t in seqs[hi] if len(cx.elig[t]) > 1]
        if cand:
            i = cand[int(rng.random() * len(cand))]
            cpm = sorted(cx.elig[i], key=lambda j: md.rate[j] / md.mips[j])
            v = cpm[int(rng.random() * min(3, len(cpm)))]
    elif r < 0.55 or dl is None:
        j = max(range(st.m), key=lambda x: st.C[x])
        cand = [t for t in seqs[j] if len(cx.elig[t]) > 1]
        if cand:
            i = cand[int(rng.random() * len(cand))]
            e = [v for v in cx.elig[i] if v != j]
            e.sort(key=lambda v: st.C[v])
            v = e[int(rng.random() * min(4, len(e)))]
    else:
        js = [x for x in range(st.m) if st.tard[x] > 0.0]
        if js:
            j = js[int(rng.random() * len(js))]
            late = [t for t in mean_late_tasks(st, j, dl) if len(cx.elig[t]) > 1]
            if late:
                i = late[int(rng.random() * len(late))]
                e = [v for v in cx.elig[i] if v != j]
                e.sort(key=lambda v: st.C[v] / md.mips[v])
                v = e[int(rng.random() * min(4, len(e)))]
    if i < 0:
        return propose(st, rng, cx)
    a = where[i]
    if v == a:
        return None
    sa = [k for k in seqs[a] if k != i]
    sv = list(seqs[v])
    sv.insert(insert_pos(sv, i, dl), i)
    return {a: sa, v: sv}


def ruin_recreate(st, rng, cx, k):
    """Ruin & Recreate: cabut k task (bias task besar, kadang seluruh VM tersibuk), lalu sisipkan ulang
    dari yang terbesar ke VM dengan objective terbaik. Mengubah state; kembalikan snapshot lama."""
    snap = st.snapshot()
    rem = set()
    if rng.random() < 0.3:
        j = max(range(st.m), key=lambda x: st.C[x]) if rng.random() < 0.5 else int(rng.random() * st.m)
        for t in st.seqs[j]:
            if len(cx.elig[t]) > 1:
                rem.add(t)
                if len(rem) >= 2 * k:
                    break
    guard = 0
    while len(rem) < k and guard < 4 * k:
        guard += 1
        rem.add(cx.pick(rng))
    touched = {st.where[i] for i in rem}
    changes = {j: [t for t in st.seqs[j] if t not in rem] for j in touched}
    F, stats = st.trial(changes)
    st.commit(changes, stats, F)
    dl = cx.dl
    size = cx.size
    for i in sorted(rem, key=lambda x: -size[x]):
        e = cx.elig[i]
        if len(e) > 24:
            e = rng.sample(e, 24)
        best = None
        for v in e:
            s = list(st.seqs[v])
            s.insert(insert_pos(s, i, dl), i)
            F, stats = st.trial({v: s})
            if best is None or F < best[0]:
                best = (F, v, s, stats)
        st.commit({best[1]: best[2]}, best[3], best[0])
    return snap


def optimize(st, rng, cx, t_end, rr_share=0.0, acc0=0.3, acc1=0.002, check_every=200, smooth0=0.0,
             smooth_until=0.75):
    """Adaptive SA + Ruin&Recreate berbasis waktu CPU.

    Suhu disetel otomatis supaya rasio penerimaan move memburuk mengikuti target yang turun geometris
    acc0 → acc1 (bebas skala fitness, sama untuk semua family). Sekitar `rr_share` waktu dipakai untuk
    move Ruin&Recreate (penting untuk instance heavy-tail SDSC/Synthetic)."""
    if not cx.movable:
        return st
    t_start = time.process_time()
    span = max(1e-6, t_end - t_start)
    T = 1e-3 * abs(st.F)
    best_F = st.F
    best = st.snapshot()
    up = acc = 0
    it = 0
    rr_time = 0.0
    k_max = max(4, min(40, cx.n // 25))
    now = t_start
    md = st.md
    sm_base = md.smooth
    smoothing = smooth0 > 0.0
    if smoothing:  # continuation: mulai dengan makespan halus, turunkan ke 0 sebelum akhir
        md.smooth = smooth0
        st.F = st.full_obj()
    while True:
        it += 1
        if it % check_every == 0:
            now = time.process_time()
            if now >= t_end:
                break
            frac = (now - t_start) / span
            if smoothing:
                md.smooth = smooth0 * max(0.0, 1.0 - frac / smooth_until) ** 2
                st.F = st.full_obj()
                if md.smooth == 0.0:
                    smoothing = False
                    best_F = st.F
                    best = st.snapshot()
            target = acc0 * (acc1 / acc0) ** frac
            if up:
                T *= 1.25 if acc / up < target else 0.8
            up = acc = 0
            # Ruin & Recreate secara berkala, dijaga porsinya terhadap total waktu
            while rr_time < rr_share * (now - t_start) and now < t_end:
                t_rr = time.process_time()
                F0 = st.F
                snap = ruin_recreate(st, rng, cx, 3 + int(rng.random() * (k_max - 2)))
                d = st.F - F0
                if d <= 0.0 or rng.random() < math.exp(-d / T):
                    if st.F < best_F - 1e-12:
                        best_F = st.F
                        best = st.snapshot()
                else:
                    st.restore(snap)
                now = time.process_time()
                rr_time += now - t_rr
        ch = propose(st, rng, cx)
        if ch is None:
            continue
        F, stats = st.trial(ch)
        d = F - st.F
        if d <= 0.0:
            st.commit(ch, stats, F)
            if F < best_F - 1e-12:
                best_F = F
                best = st.snapshot()
        else:
            up += 1
            if rng.random() < math.exp(-d / T):
                acc += 1
                st.commit(ch, stats, F)
    if smoothing:  # waktu habis sebelum fase halus selesai: bandingkan dengan objective asli
        md.smooth = sm_base
        st.F = st.full_obj()
        if st.F < best_F:
            return st
    md.smooth = sm_base
    st.restore(best)
    return st


# =============================================================================== 4. konstruksi awal
def greedy_seqs(problem, mean, elig):
    """EDD-MCT pada panjang model: task urut deadline, ke VM dengan completion time terkecil."""
    n, m = problem.n, problem.m
    dl = problem.deadline
    order = sorted(range(n), key=lambda i: (dl[i] if dl is not None else 0.0, i))
    free = [[0.0] * int(problem.pes[j]) for j in range(m)]
    seqs = [[] for _ in range(m)]
    for i in order:
        best_j, best_t = -1, math.inf
        for j in elig[i]:
            t = min(free[j]) + mean[i] / problem.mips[j]
            if t < best_t:
                best_j, best_t = j, t
        f = free[best_j]
        f[f.index(min(f))] = best_t
        seqs[best_j].append(i)
    return seqs


# =============================================================================== 5. solve
def solve(problem, evaluate, rng):
    t0 = time.process_time()
    cpu = problem.cpu_limit_s
    t_stop = t0 + 0.75 * cpu  # sisakan ruang untuk mengirim jadwal final
    w0 = time.monotonic()
    w_stop = w0 + 0.80 * problem.time_limit_s  # batas wall-clock juga dijaga (harness memakai keduanya)

    def has_time():
        return time.process_time() < t_stop and time.monotonic() < w_stop
    n = problem.n

    # ---- tahap 1: model panjang task (0 FE) -------------------------------------------------
    mean_p, var_p = build_length_model(problem.est_length)
    raw = [float(x) for x in problem.est_length]
    cx = Ctx(problem, mean_p)
    # kappa > 0: completion VM = mean + kappa·sd → makespan robust (E[max] > max E akibat galat estimasi)
    models = [
        ("post", MomentModel(problem, mean_p, var_p, 1.0, 1.0)),
        ("post_half", MomentModel(problem, mean_p, var_p, 0.5, 2.0)),
        ("post0", MomentModel(problem, mean_p, var_p, 0.0, 0.0)),
    ]

    # ---- tahap 2: optimasi moment-surrogate per model (0 FE, ±36% CPU) ----------------------
    # (nama kandidat, model, porsi CPU, bobot continuation makespan-halus)
    plan = [
        ("post", models[0][1], 0.11, SMOOTH0),
        ("post_s4", models[0][1], 0.09, 0.5 * SMOOTH0),
        ("post_half", models[1][1], 0.09, SMOOTH0),
        ("post0", models[2][1], 0.07, SMOOTH0),
    ]
    cands = []
    for key, md, share, sm in plan:
        st = State(md, greedy_seqs(problem, md.mean, cx.elig))
        st = optimize(st, rng, cx, time.process_time() + share * cpu, smooth0=sm)
        cands.append((key, st))
    cands.append(("edd_mct_raw", State(models[0][1], greedy_seqs(problem, raw, cx.elig))))

    seen = set()
    best = {"F": math.inf, "sol": None, "tag": None}

    def keyof(a, p):
        return hash((tuple(a), tuple(p)))

    def run_batch(items):
        """items: list (assign, prio, payload). Evaluasi resmi hanya solusi unik → [(fitness, payload)]."""
        uniq = []
        for a, p, pl in items:
            k = keyof(a, p)
            if k in seen:
                continue
            seen.add(k)
            uniq.append((a, p, pl))
        if not uniq or evaluate.remaining <= 0:
            return []
        uniq = uniq[: evaluate.remaining]
        res = evaluate([(a, p) for a, p, _ in uniq])
        out = []
        for (a, p, pl), r in zip(uniq, res):
            if r.feasible and r.fitness is not None:
                out.append((r.fitness, a, p, pl))
                if r.fitness < best["F"]:
                    best.update(F=r.fitness, sol=(a, p), tag=pl if isinstance(pl, str) else "ls")
        return out

    warm = None
    ls_acc = 0
    kicks = kick_ok = kick_fail = 0
    t_fe = 0.0
    try:
        # ---- tahap 3a: warm start — evaluasi resmi kandidat dari tiap model ------------------
        res = run_batch([st.solution() + (key,) for key, st in cands])
        res.sort(key=lambda x: x[0])
        win_key = res[0][3]
        win_state = dict(cands)[win_key]
        md_main = dict(models).get(win_key, models[0][1])
        inc = State(md_main, win_state.seqs)
        inc_true = res[0][0]
        warm = (evaluate.used, inc_true, win_key)
        t_fe = time.process_time()

        # ---- tahap 3b: local search pada fitness resmi -------------------------------------
        # Kandidat = move dari incumbent: sebagian besar peringkat teratas moment-surrogate, sisanya
        # acak tanpa saringan (menembus titik buta model). Bila macet, "Thompson kick": tarik satu
        # skenario panjang task dari posterior, optimasi ulang singkat dari incumbent, evaluasi resmi.
        tight = problem.budget / max(1, n) <= 8
        k_batch = 6 if tight else 12
        n_direct = max(1, int(round(DIRECT_FRAC * k_batch)))
        pool = 10 * k_batch
        stall = 0
        kick_burst = (0.008 if tight else 0.005) * cpu
        log_sd = [math.sqrt(math.log1p(v / (mu * mu))) if mu > 0 else 0.0 for mu, v in zip(mean_p, var_p)]

        def to_solution(base_a, base_p, ch):
            a, p = list(base_a), list(base_p)
            for j, s in ch.items():
                for pos, i in enumerate(s):
                    a[i] = j
                    p[i] = float(pos)
            return a, p

        while evaluate.remaining > 0 and has_time() and cx.movable:
            if stall >= KICK_STALL and kick_fail < KICK_MAX_FAIL:
                stall = 0
                L = [mu * math.exp(rng.gauss(0.0, s) - 0.5 * s * s) for mu, s in zip(mean_p, log_sd)]
                st = State(MomentModel(problem, L, var_p, 0.5, md_main.kappa), inc.seqs)
                st = optimize(st, rng, cx, time.process_time() + kick_burst, acc0=0.05)
                a, p = st.solution()
                oc = run_batch([(a, p, "kick")])
                kicks += 1
                if oc and oc[0][0] < inc_true:
                    inc = State(md_main, st.seqs)
                    inc_true = oc[0][0]
                    kick_ok += 1
                    kick_fail = 0
                else:
                    kick_fail += 1
                continue
            base_a, base_p = inc.solution()
            moves = []
            for q in range(pool):
                ch = propose_targeted(inc, rng, cx) if q % 3 == 0 else propose(inc, rng, cx)
                if ch is None:
                    continue
                F, stats = inc.trial(ch)
                moves.append((F, ch, stats))
            if not moves:
                stall += 1
                continue
            moves.sort(key=lambda x: x[0])
            chosen = moves[: k_batch - n_direct]
            rest = moves[k_batch - n_direct:]
            if rest:
                chosen += rng.sample(rest, min(n_direct, len(rest)))
            items = [to_solution(base_a, base_p, ch) + ((F, ch, stats),) for F, ch, stats in chosen]
            out = run_batch(items)
            if not out:
                stall += 1
                continue
            # terima: fitness resmi lebih kecil; bila sama (pembulatan 4 angka penting) pakai model
            out.sort(key=lambda x: (x[0], x[3][0]))
            f_new, _, _, (F, ch, stats) = out[0]
            improving = [o for o in out if o[0] < inc_true]
            if f_new < inc_true or (f_new == inc_true and F < inc.F):
                stall = 0 if f_new < inc_true else stall + 1
                inc.commit(ch, stats, F)
                inc_true = f_new
                ls_acc += 1
                # gabungkan move lain yang juga membaik & menyentuh VM berbeda (1 FE ekstra)
                if len(improving) >= 2:
                    used_vm = set(ch.keys())
                    comb = {}
                    for _, _, _, (F2, ch2, _) in improving[1:]:
                        if used_vm.isdisjoint(ch2.keys()):
                            comb.update(ch2)
                            used_vm.update(ch2.keys())
                    if comb:
                        Fc, stc = inc.trial(comb)
                        a, p = to_solution(*inc.solution(), comb)
                        oc = run_batch([(a, p, "comb")])
                        if oc and oc[0][0] <= inc_true:
                            inc.commit(comb, stc, Fc)
                            inc_true = oc[0][0]
            else:
                stall += 1
    except BudgetExhausted:
        pass

    print(f"[{ALGO}] warm={warm} final=({evaluate.used}/{problem.budget} FE, best={best['F']:.5g}, "
          f"ls_acc={ls_acc}, kicks={kick_ok}/{kicks}, cpu={time.process_time() - t0:.1f}s/{cpu:.0f}s, wall={time.monotonic() - w0:.1f}s, "
          f"t_fe_phase={t_fe:.1f}s)", file=sys.stderr)
    if best["sol"] is None:
        return cands[0][1].solution()
    return best["sol"]


if __name__ == "__main__":
    run(solve)
