"""Ant Colony Optimization (ACOR) untuk durasi lampu hijau.

Semut = vektor durasi hijau [g_N, g_E, g_S, g_W] (detik).
Objective function selalu DIMINIMALKAN: objective(green_times) -> float.

Memakai ACOR, varian ACO untuk domain kontinu (Socha & Dorigo, 2008, "Ant
colony optimization for continuous domains", EJOR 185(3)). Feromonnya berupa
arsip solusi terbaik: makin tinggi peringkat suatu solusi, makin besar peluang
semut mengikutinya. Memperbarui arsip = penguapan + penambahan jejak.
"""

import math
import random
import time
from dataclasses import dataclass, field

from pso.pso import DEFAULT_CONSTRAINTS, _to_integer, repair


@dataclass
class ACOConfig:
    n_ants: int = 30              # solusi baru per iterasi
    archive_size: int = 30        # jumlah solusi yang disimpan sebagai "feromon"
    max_iterations: int = 100
    q: float = 0.1                # kecil = semut terpaku pada solusi teratas
    xi: float = 0.85              # mirip laju penguapan: besar = konvergen lebih lambat
    stall_iterations: int = 25    # berhenti jika solusi terbaik tidak membaik selama ini
    tolerance: float = 1e-9


@dataclass
class ACOResult:
    position: list
    fitness: float
    iterations: int
    evaluations: int
    elapsed_s: float
    history: list = field(default_factory=list)  # fitness terbaik tiap iterasi


def optimize(
    objective_function,
    constraints: dict | None = None,
    config: ACOConfig | None = None,
    seed: int | None = None,
    initial_positions: list | None = None,
    integer: bool = True,
) -> ACOResult:
    """Jalankan ACOR dan kembalikan solusi terbaik beserta jejak konvergensinya.

    initial_positions: tebakan awal (mis. rencana yang sedang berjalan) yang
    dimasukkan ke arsip awal, sisanya acak.
    """
    started = time.perf_counter()
    cons = {**DEFAULT_CONSTRAINTS, **(constraints or {})}
    cfg = config or ACOConfig()
    if cfg.archive_size < 2:
        raise ValueError(f"ACO membutuhkan arsip minimal 2 solusi, diterima {cfg.archive_size}")
    dim = cons["n_phases"]
    g_min, g_max = cons["g_min"], cons["g_max"]
    if g_min > g_max or dim * g_min + cons["lost_time"] > cons["cycle_max"]:
        raise ValueError(f"Constraint tidak bisa dipenuhi: {cons}")

    rng = random.Random(seed)
    k = cfg.archive_size
    positions = [repair(list(p), cons) for p in (initial_positions or [])][:k]
    while len(positions) < k:
        positions.append(repair([rng.uniform(g_min, g_max) for _ in range(dim)], cons))

    # Arsip feromon: daftar (fitness, solusi), terurut dari yang terbaik
    archive = sorted(((objective_function(p), p) for p in positions), key=lambda item: item[0])
    # Bobot Gaussian berdasarkan peringkat (tidak berubah selama pencarian)
    weights = [math.exp(-(rank**2) / (2.0 * (cfg.q * k) ** 2)) for rank in range(k)]

    evaluations = k
    history = [archive[0][0]]
    stall = 0
    iteration = 0

    for iteration in range(1, cfg.max_iterations + 1):
        previous = archive[0][0]
        ants = []
        for _ in range(cfg.n_ants):
            guide = rng.choices(archive, weights=weights)[0][1]
            candidate = []
            for d in range(dim):
                # Sebaran = rata-rata jarak arsip ke solusi panduan
                sigma = cfg.xi * sum(abs(s[d] - guide[d]) for _, s in archive) / (k - 1)
                candidate.append(rng.gauss(guide[d], sigma))
            candidate = repair(candidate, cons)
            ants.append((objective_function(candidate), candidate))
        evaluations += len(ants)
        archive = sorted(archive + ants, key=lambda item: item[0])[:k]

        history.append(archive[0][0])
        stall = stall + 1 if previous - archive[0][0] <= cfg.tolerance else 0
        if stall >= cfg.stall_iterations:
            break

    best_fit, best = archive[0]
    if integer:
        best = _to_integer(best, cons)
        best_fit = objective_function(best)
        evaluations += 1

    return ACOResult(best, best_fit, iteration, evaluations, time.perf_counter() - started, history)


def ACO(objective_function, constraints: dict | None = None, **kwargs) -> list:
    """Interface kompatibel dengan PSO/GWO: best_solution = ACO(objective_function, constraints).

    Cocok langsung sebagai `pso_solver` pada TraCIController.run_optimization_loop (P2).
    """
    return optimize(objective_function, constraints, **kwargs).position
