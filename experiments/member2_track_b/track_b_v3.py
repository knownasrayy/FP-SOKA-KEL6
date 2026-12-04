"""Track B (Anggota 2, Kelompok C-6) — track_b_v3.py

Nama algoritma : MeasuredSA-LS-C6 (Measured-Duration Simulated Annealing + Local Search)
Kategori       : Hybrid

Penanda [SC-1], [SC-2], [SC-3] di komentar menunjuk ke pertanyaan Strategy Card:
  [SC-1] Ide utama algoritma (heuristik awal + Simulated Annealing + local search)
  [SC-2] Pemakaian evaluation budget (FE) dan surrogate (termasuk tahap ukur durasi)
  [SC-3] Penanganan deadline (SLA), cost cap, dan constraint RAM

Alur solve() (dibaca dari atas ke bawah):
  TAHAP 1 (0 FE)        perkiraan durasi dari tabel kalibrasi -> 3 heuristik -> SA singkat (jadwal awal)
  TAHAP 2 (10-20% FE)   jadwal awal dievaluasi (1 FE), lalu durasi task besar DIUKUR lewat evaluator
                        memakai "VM pengukur" (1 FE per task)
  TAHAP 3 (0 FE)        Simulated Annealing ulang dengan durasi hasil ukur (4 run)
  TAHAP 4 (4 FE)        evaluator dipanggil SEKALI untuk 4 kandidat SA
  TAHAP 5 (sisa FE)     local search: tiap iterasi k kandidat dikirim ke evaluator
"""
import math
import sys
import time

import numpy as np

from soka_sdk import BudgetExhausted, run

ALGO = "MeasuredSA-LS-C6"

# ----------------------------------------------------------------------------- parameter
CPU_STOP = 0.75        # berhenti di 75% batas CPU  (sisakan waktu mengirim jawaban)
WALL_STOP = 0.80       # berhenti di 80% batas waktu total (wall-clock)
LATE_TOL = 0.05        # task dianggap terlambat bila selesai > deadline + 0.05 detik (sama dengan judge)
SQRT2, SQRT2PI = math.sqrt(2.0), math.sqrt(2.0 * math.pi)
SAFETY = 1.0           # "jarak aman": completion VM = rata-rata + SAFETY x simpangan baku
SMOOTH0 = 8.0          # bobot awal "makespan halus" di SA
K_TIGHT, K_NORMAL = 6, 12  # FE per iterasi local search (tier tight / normal)
RANDOM_SHARE = 0.3     # porsi kandidat FE yang dipilih acak (bukan peringkat surrogate)

# Tabel kalibrasi dari soka-kit/calibration.json (estimate_error.conditional_table): untuk 20 kelompok
# task (diurutkan dari yang terpendek), 51 kuantil rasio r = est_length / durasi_asli.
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


# ============================================================================= 1. koreksi durasi
def estimate_lengths(est):
    """[SC-1] Koreksi est_length (0 FE). Hasil: perkiraan durasi (mean) dan ketidakpastiannya (var).

    Caranya: tiru proses pembuatan est_length memakai tabel kalibrasi publik. Ambil durasi 'pura-pura'
    (sebaran est), tarik galatnya dari tabel, lalu catat untuk tiap besar est berapa rata-rata dan
    sebaran rasio durasi_asli / est. Hanya memakai est_length + tabel, tidak memakai FE.
    """
    rng = np.random.default_rng(20261204)  # seed tetap: hasil sama di semua seed judge
    est = np.asarray(est, dtype=float)
    n, reps = est.size, 40
    table = np.asarray(RATIO_TABLE, dtype=float)
    true_len = np.repeat(np.sort(est), reps)                         # durasi 'pura-pura'
    group = np.repeat(np.minimum(19, (np.arange(n) * 20) // n), reps)  # kelompok 0..19 (pendek->panjang)
    u = rng.random(true_len.size) * 50.0
    lo = u.astype(int)
    ratio = table[group, lo] * (1 - (u - lo)) + table[group, np.minimum(lo + 1, 50)] * (u - lo)
    fake_est = true_len * ratio
    log_est = np.log(fake_est)
    log_corr = np.log(true_len) - log_est                            # log(durasi_asli / est)
    chunks = np.array_split(np.argsort(log_est), int(max(8, min(40, n // 8))))
    x = np.array([np.median(log_est[c]) for c in chunks]) + np.arange(len(chunks)) * 1e-9
    corr_mean = np.interp(np.log(np.maximum(est, 1.0)), x, [log_corr[c].mean() for c in chunks])
    corr_sd = np.interp(np.log(np.maximum(est, 1.0)), x, [log_corr[c].std() for c in chunks])
    mean = est * np.exp(corr_mean + 0.5 * corr_sd ** 2)
    var = mean ** 2 * (np.exp(corr_sd ** 2) - 1.0)
    return mean.tolist(), var.tolist()


# ============================================================================= 2. surrogate
class Surrogate:
    """Penilai jadwal gratis (0 FE) dengan durasi task = (mean, var).

    Rumus sama dengan fitness resmi: 0.35 makespan + 0.25 biaya + 0.10 imbalance + 0.30 SLA + penalti.
    Bedanya, durasi tidak pasti, sehingga:
      - completion VM = rata-rata + SAFETY x simpangan baku         (makespan dengan jarak aman)
      - SLA = ekspektasi keterlambatan + PELUANG terlambat per task  [SC-3]
    """

    def __init__(self, problem, mean, var, safety=SAFETY, var_scale=1.0):
        self.n, self.m = problem.n, problem.m
        self.mips = [float(x) for x in problem.mips]
        self.pes = [int(x) for x in problem.pes]
        self.rate = [float(x) for x in problem.rate]
        self.deadline = list(problem.deadline) if problem.deadline is not None else None
        self.mean = list(mean)
        self.var = [v * var_scale for v in var]
        self.safety = safety
        self.smooth = 0.0  # bobot "makespan halus" (hanya dipakai SA)
        w = problem.weights
        self.wM, self.wC, self.wI, self.lam = w["makespan"], w["cost"], w["imbalance"], w.get("lambda", 3.0)
        self.wS = w.get("sla", 0.0) if self.deadline is not None else 0.0
        self.M_norm = problem.bounds["makespan_norm"]
        self.C_norm = problem.bounds["cost_norm"]
        self.deadline_s = problem.constraints.get("deadline_s") or None
        self.cost_max = problem.constraints.get("cost_max") or None

    def vm_stats(self, j, queue):
        """Hitung satu VM untuk antrean `queue`: (completion, busy, cost, keterlambatan, jumlah_terlambat)."""
        inv = 1.0 / self.mips[j]
        inv2 = inv * inv
        mean, var, dl, use_sla = self.mean, self.var, self.deadline, self.wS > 0.0
        n_pe = self.pes[j]
        busy = tard = late = 0.0
        if n_pe == 1:  # VM 1 PE (paling sering): task dijalankan berurutan
            t = v = 0.0
            for i in queue:
                t += mean[i] * inv
                v += var[i] * inv2
                if use_sla:  # [SC-3] SLA: risiko task i melewati deadline-nya
                    a, b = lateness(t, v, dl[i])
                    tard += a
                    late += b
            return t + self.safety * math.sqrt(v), t, t * self.rate[j], tard, late
        pe_t = [0.0] * n_pe  # VM 2 PE: waktu selesai (rata-rata) tiap PE
        pe_v = [0.0] * n_pe  # variance waktu selesai tiap PE
        for i in queue:  # task diambil PE yang paling cepat kosong (sama dengan CloudSim)
            x = pe_t.index(min(pe_t))
            pe_t[x] += mean[i] * inv
            pe_v[x] += var[i] * inv2
            busy += mean[i] * inv
            if use_sla:  # [SC-3] SLA: risiko task i melewati deadline-nya
                a, b = lateness(pe_t[x], pe_v[x], dl[i])
                tard += a
                late += b
        completion = max(t + self.safety * math.sqrt(v) for t, v in zip(pe_t, pe_v))
        return completion, busy / n_pe, busy * self.rate[j], tard, late

    def total(self, C, B, cost, tard, late):
        """Gabungkan statistik semua VM menjadi satu nilai fitness (makin kecil makin baik)."""
        makespan, total_cost = max(C), sum(cost)
        mean_busy = sum(B) / self.m
        imbalance = (max(B) - min(B)) / mean_busy if mean_busy > 0 else 0.0
        F = self.wM * makespan / self.M_norm + self.wC * total_cost / self.C_norm + self.wI * imbalance
        if self.wS:
            F += self.wS * (sum(tard) / self.n / self.M_norm + sum(late) / self.n)
        penalty = 0.0  # [SC-3] cost cap & deadline global sebagai penalti (lambda = 3)
        if self.deadline_s:
            penalty += max(0.0, makespan - self.deadline_s) / self.deadline_s
        if self.cost_max:
            penalty += max(0.0, total_cost - self.cost_max) / self.cost_max
        F += self.lam * penalty
        if self.smooth:  # makespan halus: VM yang hampir menyentuh makespan ikut 'didorong' turun
            excess = sum(c - 0.85 * makespan for c in C if c > 0.85 * makespan)
            F += self.smooth * self.wM * excess / (self.m * self.M_norm)
        return F


def lateness(t, v, d):
    """Untuk waktu selesai ~ Normal(t, v): (ekspektasi keterlambatan, peluang terlambat)."""
    if v <= 1e-18:
        return max(0.0, t - d), (1.0 if t - d > LATE_TOL else 0.0)
    s = math.sqrt(v)
    z = (t - d) / s
    if z < -7.0:
        return 0.0, 0.0
    if z > 7.0:
        return t - d, 1.0
    cdf = 0.5 * (1.0 + math.erf(z / SQRT2))
    tard = s * math.exp(-0.5 * z * z) / SQRT2PI + (t - d) * cdf
    p_late = 0.5 * (1.0 + math.erf((z - LATE_TOL / s) / SQRT2))
    return tard, p_late


# ============================================================================= 3. jadwal
class Schedule:
    """Jadwal = antrean task per VM. Menyimpan statistik per VM supaya menilai satu perubahan
    hanya perlu menghitung ulang VM yang berubah (cepat)."""

    def __init__(self, sur, queues):
        self.sur = sur
        self.queues = [list(q) for q in queues]
        self.vm_of = [0] * sur.n
        for j, q in enumerate(self.queues):
            for i in q:
                self.vm_of[i] = j
        self.stats = [sur.vm_stats(j, q) for j, q in enumerate(self.queues)]
        self.F = self.fitness(self.stats)

    def fitness(self, stats):
        return self.sur.total(*zip(*stats))

    def try_change(self, change):
        """Nilai jadwal bila antrean VM di `change` ({vm: antrean_baru}) diganti. Jadwal tidak diubah."""
        stats = list(self.stats)
        for j, q in change.items():
            stats[j] = self.sur.vm_stats(j, q)
        return self.fitness(stats), stats

    def apply(self, change, stats, F):
        for j, q in change.items():
            self.queues[j] = q
            for i in q:
                self.vm_of[i] = j
        self.stats, self.F = stats, F

    def refresh(self):
        """Hitung ulang nilai setelah bobot surrogate (mis. makespan halus) berubah."""
        self.F = self.fitness(self.stats)

    def copy(self):
        twin = Schedule.__new__(Schedule)
        twin.sur, twin.F = self.sur, self.F
        twin.queues = [list(q) for q in self.queues]
        twin.vm_of, twin.stats = list(self.vm_of), list(self.stats)
        return twin

    def to_solution(self, change=None):
        return as_solution(self.queues, change)


def as_solution(queues, change=None):
    """Ubah antrean per VM ke format judge: assign[i] = VM, prio[i] = posisi di antrean.
    `change` ({vm: antrean_baru}) opsional: antrean VM itu diganti dulu."""
    queues = list(queues)
    for j, q in (change or {}).items():
        queues[j] = q
    n = sum(len(q) for q in queues)
    assign, prio = [0] * n, [0.0] * n
    for j, q in enumerate(queues):
        for pos, i in enumerate(q):
            assign[i], prio[i] = j, float(pos)
    return assign, prio


# ============================================================================= 4. heuristik awal
def build_mct(problem, length, allowed, order):
    """[SC-1] Taruh task satu per satu (urutan `order`) di VM yang menyelesaikannya paling cepat (MCT).
    [SC-3] RAM: hanya VM di `allowed[i]` (= problem.eligible_vms(i)) yang boleh dipilih.
    Setelah itu antrean tiap VM diurutkan menurut deadline (EDD)."""
    pe_free = [[0.0] * int(p) for p in problem.pes]
    queues = [[] for _ in range(problem.m)]
    for i in order:
        j = min(allowed[i], key=lambda v: min(pe_free[v]) + length[i] / problem.mips[v])
        f = pe_free[j]
        f[f.index(min(f))] += length[i] / problem.mips[j]
        queues[j].append(i)
    if problem.deadline is not None:
        for q in queues:
            q.sort(key=lambda i: problem.deadline[i])
    return queues


def initial_schedules(problem, length, allowed):
    """[SC-1] Tiga heuristik: EDD+MCT (deadline terdekat dulu), SPT+MCT (terpendek dulu, gaya Min-Min),
    LPT+MCT (terpanjang dulu, gaya Max-Min)."""
    n, dl = problem.n, problem.deadline
    edd = sorted(range(n), key=lambda i: dl[i] if dl is not None else i)
    spt = sorted(range(n), key=lambda i: length[i])
    return {"edd_mct": build_mct(problem, length, allowed, edd),
            "spt_mct": build_mct(problem, length, allowed, spt),
            "lpt_mct": build_mct(problem, length, allowed, spt[::-1])}


# ============================================================================= 5. perubahan (move)
def edd_position(queue, i, deadline):
    """[SC-3] Posisi sisip menurut deadline (EDD): sebelum task pertama yang deadline-nya lebih lambat."""
    if deadline is not None:
        for p, k in enumerate(queue):
            if deadline[k] > deadline[i]:
                return p
    return len(queue)


def move_task(sch, i, v, deadline):
    """Pindahkan task i ke VM v (disisipkan di posisi EDD) -> {vm: antrean_baru}."""
    a = sch.vm_of[i]
    if v == a:
        return None
    qa = [k for k in sch.queues[a] if k != i]
    qv = list(sch.queues[v])
    qv.insert(edd_position(qv, i, deadline), i)
    return {a: qa, v: qv}


def random_change(sch, rng, ctx):
    """Satu perubahan acak: pindah task (45%), tukar dua task antar VM (30%), atau geser urutan (25%).
    [SC-3] RAM: VM tujuan selalu diambil dari daftar VM yang boleh (eligible)."""
    dl, r = ctx["deadline"], rng.random()
    if r < 0.45 or (dl is None and r >= 0.75):  # pindah
        i = ctx["pick"](rng)
        allowed = ctx["allowed"][i]
        return move_task(sch, i, allowed[int(rng.random() * len(allowed))], dl)
    if r < 0.75:  # tukar
        i1, i2 = ctx["pick"](rng), ctx["movable"][int(rng.random() * len(ctx["movable"]))]
        a, b = sch.vm_of[i1], sch.vm_of[i2]
        if a == b or b not in ctx["allowed_set"][i1] or a not in ctx["allowed_set"][i2]:
            return None
        qa = [k for k in sch.queues[a] if k != i1]
        qb = [k for k in sch.queues[b] if k != i2]
        qa.insert(edd_position(qa, i2, dl), i2)
        qb.insert(edd_position(qb, i1, dl), i1)
        return {a: qa, b: qb}
    # geser urutan satu task di antreannya sendiri (mengatur SLA)
    i = int(rng.random() * len(sch.vm_of))
    a = sch.vm_of[i]
    q = [k for k in sch.queues[a] if k != i]
    if not q:
        return None
    q.insert(len(q) if rng.random() < 0.3 else int(rng.random() * (len(q) + 1)), i)
    return None if q == sch.queues[a] else {a: q}


def targeted_change(sch, rng, ctx):
    """Perubahan terarah untuk local search:
      - cost cap [SC-3]: bila perkiraan biaya > 98% cost_max, pindahkan task dari VM termahal ke VM murah
      - makespan       : pindahkan task dari VM paling sibuk ke VM yang ringan
      - SLA [SC-3]     : task yang diperkirakan terlambat DIDAHULUKAN di antreannya, atau DIPINDAH ke VM
                         lain yang lebih cepat/ringan"""
    sur, dl, allowed = sch.sur, ctx["deadline"], ctx["allowed"]
    C = [s[0] for s in sch.stats]
    r = rng.random()
    if sur.cost_max and sum(s[2] for s in sch.stats) > 0.98 * sur.cost_max and r < 0.5:
        price = lambda j: sur.rate[j] / sur.mips[j]  # noqa: E731  biaya per MI
        expensive = max((j for j in range(sur.m) if sch.queues[j]), key=price)
        tasks = [t for t in sch.queues[expensive] if len(allowed[t]) > 1]
        if tasks:
            i = tasks[int(rng.random() * len(tasks))]
            cheap = sorted(allowed[i], key=price)[:3]
            return move_task(sch, i, cheap[int(rng.random() * len(cheap))], dl)
    elif r < 0.55 or dl is None:
        busiest = C.index(max(C))
        tasks = [t for t in sch.queues[busiest] if len(allowed[t]) > 1]
        if tasks:
            i = tasks[int(rng.random() * len(tasks))]
            light = sorted((v for v in allowed[i] if v != busiest), key=lambda v: C[v])[:4]
            return move_task(sch, i, light[int(rng.random() * len(light))], dl)
    else:
        late_vms = [j for j in range(sur.m) if sch.stats[j][3] > 0.0]
        if late_vms:
            j = late_vms[int(rng.random() * len(late_vms))]
            late = late_tasks(sch, j)
            if late:
                i = late[int(rng.random() * len(late))]
                q = sch.queues[j]
                if (rng.random() < 0.35 or len(allowed[i]) == 1) and q.index(i) > 0:  # didahulukan
                    q2 = [k for k in q if k != i]
                    q2.insert(int(rng.random() * q.index(i)), i)
                    return {j: q2}
                faster = sorted((v for v in allowed[i] if v != j), key=lambda v: C[v] / sur.mips[v])[:4]
                if faster:  # dipindah ke VM lain
                    return move_task(sch, i, faster[int(rng.random() * len(faster))], dl)
    return random_change(sch, rng, ctx)


def late_tasks(sch, j):
    """Task di VM j yang (menurut perkiraan durasi rata-rata) selesai melewati deadline."""
    sur = sch.sur
    pe_t = [0.0] * sur.pes[j]
    late = []
    for i in sch.queues[j]:
        x = pe_t.index(min(pe_t))
        pe_t[x] += sur.mean[i] / sur.mips[j]
        if pe_t[x] > sur.deadline[i] + LATE_TOL:
            late.append(i)
    return late


# ============================================================================= 6. ukur durasi task
def measure_lengths(problem, sch, mean, var, allowed, max_tasks, evaluate_batch):
    """[SC-2] TAHAP UKUR: pakai sebagian FE untuk mengukur durasi asli task besar.

    Ide: buat satu "VM pengukur" z (1 PE) yang PASTI selesai paling akhir dengan memberinya beban
    tambahan. Maka makespan = waktu selesai z, dan:
      - task i dari VM lain ditaruh di UJUNG antrean z  -> makespan naik  durasi_i / MIPS_z
      - task i yang sudah ada di z dikeluarkan          -> makespan turun durasi_i / MIPS_z
    Selisih fitness (jadwal ukur - jadwal dasar) dari evaluator lalu dibalik menjadi durasi_i memakai
    surrogate (efek kecil pada biaya, imbalance, dan SLA ikut diperhitungkan). 1 FE per task.
    Hasil ukur hanya dipakai bila sinyalnya cukup besar dibanding pembulatan fitness (4 angka penting).
    Kembalikan (mean_baru, var_baru, jumlah_task_terukur).
    """
    n = problem.n
    det = Surrogate(problem, mean, [0.0] * n, safety=0.0)  # surrogate tanpa ketidakpastian
    one_pe = [j for j in range(problem.m) if problem.pes[j] == 1]
    if not one_pe:
        return mean, var, 0
    z = max(one_pe, key=lambda j: (problem.ram[j], -problem.mips[j]))  # [SC-3] RAM terbesar
    can_measure = [i for i in range(n) if z in allowed[i] and len(allowed[i]) > 1]
    if not can_measure:
        return mean, var, 0
    by_size = sorted(can_measure, key=lambda i: -mean[i])
    queues = [list(q) for q in sch.queues]

    def completions():
        return [det.vm_stats(j, q)[0] for j, q in enumerate(queues)]

    # jadwal dasar: tambah beban ke z sampai z jelas paling akhir (1.3x VM lain + task terpanjang)
    longest = mean[by_size[0]] / problem.mips[z]
    for i in by_size:
        C = completions()
        if C[z] >= 1.3 * max(c for j, c in enumerate(C) if j != z) + longest:
            break
        if i not in queues[z]:
            queues[sch.vm_of[i]].remove(i)
            queues[z].append(i)
    C = completions()
    vm_of = {i: j for j, q in enumerate(queues) for i in q}

    probes = []  # (task, vm_asal, perubahan)
    for i in by_size[:max_tasks]:
        a = vm_of[i]
        rest = [k for k in queues[a] if k != i]
        if a == z:  # keluarkan dari z, taruh di ujung VM yang paling cepat selesai
            b = min((j for j in allowed[i] if j != z), key=lambda j: C[j])
            probes.append((i, a, {z: rest, b: queues[b] + [i]}))
        else:  # taruh di ujung antrean z
            probes.append((i, a, {a: rest, z: queues[z] + [i]}))
    items = [as_solution(queues) + ("base",)]
    items += [as_solution(queues, change) + (k,) for k, (_, _, change) in enumerate(probes)]
    results = {info: f for f, info in evaluate_batch(items)}
    if "base" not in results:
        return mean, var, 0
    f_base = results["base"]
    quantum = 10.0 ** (math.floor(math.log10(f_base)) - 3)  # langkah pembulatan 4 angka penting
    base_stats = [det.vm_stats(j, q) for j, q in enumerate(queues)]

    def predicted_change(i, a, change, length):
        """Selisih fitness (jadwal ukur - jadwal dasar) menurut surrogate bila durasi_i = length."""
        old = det.mean[i]
        det.mean[i] = length
        stats = list(base_stats)
        stats[a] = det.vm_stats(a, queues[a])
        F_base = det.total(*zip(*stats))
        for j, q in change.items():
            stats[j] = det.vm_stats(j, q)
        det.mean[i] = old
        return det.total(*zip(*stats)) - F_base

    new_mean, new_var, n_measured = list(mean), list(var), 0
    for k, (i, a, change) in enumerate(probes):
        if k not in results:
            continue
        observed = results[k] - f_base
        x, slope = mean[i], 0.0
        for _ in range(4):  # metode Newton: cari durasi x dengan predicted_change(x) = observed
            g = predicted_change(i, a, change, x)
            slope = (predicted_change(i, a, change, 1.01 * x) - g) / (0.01 * x)
            if slope <= 0.0:
                break
            x = min(10.0 * mean[i], max(0.1 * mean[i], x + (observed - g) / slope))
        if slope * x >= 5.0 * quantum:  # sinyal >= 5 langkah pembulatan -> hasil ukur dipercaya
            new_mean[i] = x
            new_var[i] = (quantum / slope) ** 2 + (0.02 * x) ** 2
            n_measured += 1
    return new_mean, new_var, n_measured


# ============================================================================= 7. Simulated Annealing
def simulated_annealing(sch, rng, ctx, t_end, smooth0=SMOOTH0):
    """[SC-1][SC-2] Simulated Annealing pada surrogate: 0 FE, dibatasi waktu CPU.

    - Perubahan yang membaik selalu diterima; yang memburuk kadang diterima (peluang exp(-selisih/T))
      supaya tidak terjebak.
    - Suhu T disetel otomatis: target porsi 'langkah memburuk yang diterima' turun dari 30% ke 0.2%.
    - Makespan halus: di awal, VM yang hampir menyentuh makespan ikut dihukum (bobot smooth0 -> 0
      di 75% waktu) supaya SA tidak macet saat banyak VM berimpit di makespan.
    """
    if not ctx["movable"]:
        return sch
    sur = sch.sur
    t_start = time.process_time()
    span = max(1e-6, t_end - t_start)
    T = 1e-3 * abs(sch.F)
    best = None
    tried = accepted = step = 0
    sur.smooth = smooth0
    sch.refresh()
    while True:
        step += 1
        if step % 200 == 0:  # tiap 200 langkah: cek waktu, turunkan makespan halus, atur suhu
            progress = (time.process_time() - t_start) / span
            if progress >= 1.0:
                break
            if sur.smooth:
                sur.smooth = smooth0 * max(0.0, 1.0 - progress / 0.75) ** 2
                sch.refresh()
            target = 0.3 * (0.002 / 0.3) ** progress
            if tried:
                T *= 1.25 if accepted / tried < target else 0.8
            tried = accepted = 0
        change = random_change(sch, rng, ctx)
        if change is None:
            continue
        F, stats = sch.try_change(change)
        delta = F - sch.F
        if delta > 0:
            tried += 1
            if rng.random() >= math.exp(-delta / T):
                continue
            accepted += 1
        sch.apply(change, stats, F)
        if sur.smooth == 0.0 and (best is None or F < best.F):
            best = sch.copy()  # simpan yang terbaik setelah makespan halus selesai
    sur.smooth = 0.0
    sch.refresh()
    return best if best is not None and best.F < sch.F else sch


def make_context(problem, allowed, mean):
    """Data bantu untuk pencarian: VM yang boleh per task [SC-3], task yang bisa dipindah, dan cara
    memilih task (50% acak, 50% sebanding durasi, jadi task besar lebih sering dipindah)."""
    movable = [i for i in range(problem.n) if len(allowed[i]) > 1]
    cum = np.cumsum([mean[i] for i in movable]) if movable else np.zeros(1)

    def pick(r):
        if r.random() < 0.5:
            return movable[int(r.random() * len(movable))]
        return movable[min(len(movable) - 1, int(np.searchsorted(cum, r.random() * cum[-1])))]

    return {"allowed": allowed, "allowed_set": [set(a) for a in allowed], "movable": movable, "pick": pick,
            "deadline": list(problem.deadline) if problem.deadline is not None else None}


# ============================================================================= 8. solve
def solve(problem, evaluate, rng):
    t0, w0 = time.process_time(), time.monotonic()
    cpu = problem.cpu_limit_s
    cpu_end = t0 + CPU_STOP * cpu
    wall_end = w0 + WALL_STOP * problem.time_limit_s
    tight = problem.budget / problem.n <= 8

    def time_left():
        return time.process_time() < cpu_end and time.monotonic() < wall_end

    # ---------------------------------------------------------------- pemanggil evaluator
    seen = set()  # [SC-2] sidik jari (hash) jadwal yang sudah dievaluasi (duplikat tetap memotong FE)
    best = {"F": math.inf, "sol": None}

    def evaluate_batch(items):
        """[SC-2] Kirim jadwal yang BELUM pernah dievaluasi ke evaluator dalam satu batch.
        items: [(assign, prio, info)] -> [(fitness_resmi, info)]"""
        fresh = []
        for a, p, info in items:
            key = hash((tuple(a), tuple(p)))  # simpan hash saja, bukan seluruh jadwal (hemat memori)
            if key not in seen:
                seen.add(key)
                fresh.append((a, p, info))
        fresh = fresh[:evaluate.remaining]
        if not fresh:
            return []
        results = evaluate([(a, p) for a, p, _ in fresh])
        out = []
        for (a, p, info), r in zip(fresh, results):
            if r.feasible and r.fitness is not None:
                out.append((r.fitness, info))
                if r.fitness < best["F"]:
                    best.update(F=r.fitness, sol=(a, p))
        return out

    # ---------------------------------------------------------------- TAHAP 1 (0 FE)
    # [SC-1] perkiraan awal durasi dari tabel kalibrasi (est_length sering meleset)
    mean, var = estimate_lengths(problem.est_length)
    # [SC-3] RAM: daftar VM yang boleh untuk tiap task; hanya ini yang dipakai di seluruh algoritma
    allowed = [problem.eligible_vms(i) for i in range(problem.n)]
    ctx = make_context(problem, allowed, mean)
    starts = initial_schedules(problem, mean, allowed)  # [SC-1] 3 heuristik awal
    sur0 = Surrogate(problem, mean, var)
    best_start = min(starts, key=lambda k: Schedule(sur0, starts[k]).F)  # dipilih surrogate (0 FE)
    # SA singkat -> jadwal awal yang layak (juga jadi dasar jadwal ukur)
    first = simulated_annealing(Schedule(sur0, starts[best_start]), rng, ctx, time.process_time() + 0.06 * cpu)

    log = {"start": best_start}
    candidates = [("first", first)]
    try:
        # ------------------------------------------------------------ TAHAP 2 (FE ukur)
        # [SC-2] jadwal awal dievaluasi dulu (1 FE) supaya solusi terbaik sejak awal sudah layak,
        # lalu sebagian FE dipakai mengukur durasi task besar (tight 20% budget, normal 10%).
        f_first = evaluate_batch([first.to_solution() + ("first",)])
        max_tasks = int((0.20 if tight else 0.10) * problem.budget)
        mean, var, n_measured = measure_lengths(problem, first, mean, var, allowed, max_tasks, evaluate_batch)
        log["measured"] = n_measured
        log["fe_after_measure"] = evaluate.used

        # ------------------------------------------------------------ TAHAP 3 (0 FE)
        # [SC-1] Simulated Annealing dengan durasi yang sudah diukur (surrogate baru, gratis)
        ctx = make_context(problem, allowed, mean)
        sur_main = Surrogate(problem, mean, var)                              # jarak aman 1x sd
        sur_bold = Surrogate(problem, mean, var, safety=2.0, var_scale=0.25)  # varian lebih 'berani'
        starts = initial_schedules(problem, mean, allowed)
        best_start = min(starts, key=lambda k: Schedule(sur_main, starts[k]).F)
        sa_plan = [  # (nama, surrogate, titik awal, porsi CPU)
            ("sa_best", sur_main, starts[best_start], 0.10),
            ("sa_edd", sur_main, starts["edd_mct"], 0.08),
            ("sa_bold", sur_bold, starts[best_start], 0.08),
            ("sa_first", sur_main, first.queues, 0.04),  # lanjutkan dari jadwal awal
        ]
        for name, sur, queues, share in sa_plan:
            sch = simulated_annealing(Schedule(sur, queues), rng, ctx, time.process_time() + share * cpu)
            candidates.append((name, sch))

        # ------------------------------------------------------------ TAHAP 4 (4 FE)
        # [SC-2] evaluator dipanggil SEKALI untuk 4 kandidat SA; terbaik (termasuk jadwal awal) jadi
        # solusi utama
        out = evaluate_batch([sch.to_solution() + (k,) for k, (_, sch) in enumerate(candidates[1:], 1)])
        out += [(f, 0) for f, _ in f_first]  # jadwal awal sudah dievaluasi di TAHAP 2
        f_cur, k = min(out) if out else (math.inf, 0)
        cur = Schedule(sur_main, candidates[k][1].queues)  # local search memakai surrogate utama
        log["warm"] = (candidates[k][0], f_cur)

        # ------------------------------------------------------------ TAHAP 5 (sisa FE)
        # [SC-2] local search: tiap iterasi 10k tetangga dinilai surrogate (gratis), k dikirim ke
        # evaluator (k = 6 tight / 12 normal), sekitar 30% di antaranya dipilih acak.
        k_fe = K_TIGHT if tight else K_NORMAL
        n_random = max(1, round(RANDOM_SHARE * k_fe))
        n_accept = 0
        while evaluate.remaining > 0 and time_left() and ctx["movable"]:
            neighbours = []
            for q in range(10 * k_fe):
                change = targeted_change(cur, rng, ctx) if q % 3 == 0 else random_change(cur, rng, ctx)
                if change is not None:
                    neighbours.append(cur.try_change(change) + (change,))
            if not neighbours:
                continue
            neighbours.sort(key=lambda x: x[0])
            chosen = neighbours[:k_fe - n_random]
            rest = neighbours[k_fe - n_random:]
            chosen += rng.sample(rest, min(n_random, len(rest)))
            out = evaluate_batch([cur.to_solution(nb[2]) + (nb,) for nb in chosen])
            if not out:
                continue
            # terima hanya bila fitness RESMI membaik; bila sama (dibulatkan 4 angka penting),
            # pakai surrogate sebagai penentu
            f_new, (F, stats, change) = min(out, key=lambda x: (x[0], x[1][0]))
            if f_new < f_cur or (f_new == f_cur and F < cur.F):
                cur.apply(change, stats, F)
                f_cur = f_new
                n_accept += 1
        log["ls_accept"] = n_accept
    except BudgetExhausted:  # [SC-2] FE habis -> kembalikan solusi terbaik yang pernah dievaluasi
        pass

    print(f"[{ALGO}] {log} FE={evaluate.used}/{problem.budget} best={best['F']} "
          f"cpu={time.process_time() - t0:.1f}s wall={time.monotonic() - w0:.1f}s", file=sys.stderr)
    return best["sol"] if best["sol"] is not None else first.to_solution()


if __name__ == "__main__":
    run(solve)
