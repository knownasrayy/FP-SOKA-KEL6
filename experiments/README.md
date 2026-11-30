# Experiments — Area Kerja Parsial 4 Anggota Kelompok C-6

Setiap anggota mengerjakan eksplorasi algoritma pada sub-folder masing-masing agar tidak terjadi konflik Git (`merge conflict`):

| Folder | PIC / Track | Fokus Eksplorasi |
| :--- | :--- | :--- |
| [`member1_track_a/`](./member1_track_a/) | **Anggota 1 — Track A** | *Constructive Heuristics & Multi-Start Warm-Start Portfolio* (0-FE / low-FE, `E @ 10% FE`, `Compliance K`) |
| [`member2_track_b/`](./member2_track_b/) | **Anggota 2 — Track B** | *Surrogate-Assisted Local Search* (ILS / VNS / LNS / Tabu, repair operator SLA & cost cap, FE deduplication cache) |
| [`member3_track_c/`](./member3_track_c/) | **Anggota 3 — Track C** | *Surrogate-Assisted Metaheuristic* (GA / DE / PSO / Memetic hemat FE, kontrol varians `Consistency S ≥ 95`) |
| [`member4_track_d/`](./member4_track_d/) | **Anggota 4 — Track D** | *Hybrid / Adaptive Budget-Aware Solver* (adaptasi *tight* vs *normal*, penggabungan **Champion Hybrid**) |

## Cara Menguji Solver Parsial

Dari root repositori:
```bash
python3 tools/benchmark.py experiments/member1_track_a/solver.py
```
