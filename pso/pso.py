"""P3 - Particle Swarm Optimization untuk durasi lampu hijau.

Partikel = vektor durasi hijau [g_N, g_E, g_S, g_W] (detik).
Objective function selalu DIMINIMALKAN: objective(green_times) -> float.
"""

import random
import time
from dataclasses import dataclass, field

DEFAULT_CONSTRAINTS = {
    "n_phases": 4,
    "g_min": 10.0,
    "g_max": 60.0,
    "lost_time": 12.0,    # 4 fase x 3 s kuning (intersection.tll.xml)
    "cycle_max": 130.0,   # C = sum(g) + lost_time <= cycle_max
}


@dataclass
class PSOConfig:
    n_particles: int = 30
    max_iterations: int = 100
    w_start: float = 0.9          # inertia weight turun linear
    w_end: float = 0.4
    c1: float = 1.5               # tarikan ke pbest
    c2: float = 1.5               # tarikan ke gbest
    v_max_ratio: float = 0.2      # kecepatan maks = rasio x (g_max - g_min)
    stall_iterations: int = 25    # berhenti jika gbest tidak membaik selama ini
    tolerance: float = 1e-9


@dataclass
class PSOResult:
    position: list
    fitness: float
    iterations: int
    evaluations: int
    elapsed_s: float
    history: list = field(default_factory=list)  # fitness gbest tiap iterasi


def repair(position: list, constraints: dict) -> list:
    """Paksa posisi memenuhi batas hijau dan batas panjang siklus."""
    g_min, g_max = constraints["g_min"], constraints["g_max"]
    g = [min(max(x, g_min), g_max) for x in position]
    excess = sum(g) - (constraints["cycle_max"] - constraints["lost_time"])
    if excess > 0:
        # Potong sebanding kelebihan tiap fase di atas g_min
        slack = sum(x - g_min for x in g)
        g = [x - excess * (x - g_min) / slack for x in g]
    return g


def _to_integer(position: list, constraints: dict) -> list:
    g = [float(round(x)) for x in position]
    sum_max = constraints["cycle_max"] - constraints["lost_time"]
    while sum(g) > sum_max:
        g[g.index(max(g))] -= 1.0
    return g


def optimize(
    objective_function,
    constraints: dict | None = None,
    config: PSOConfig | None = None,
    seed: int | None = None,
    initial_positions: list | None = None,
    integer: bool = True,
) -> PSOResult:
    """Jalankan PSO dan kembalikan solusi terbaik beserta jejak konvergensinya.

    initial_positions: tebakan awal (mis. rencana yang sedang berjalan) yang
    dijadikan partikel pertama, sisanya acak.
    """
    started = time.perf_counter()
    cons = {**DEFAULT_CONSTRAINTS, **(constraints or {})}
    cfg = config or PSOConfig()
    rng = random.Random(seed)
    dim = cons["n_phases"]
    g_min, g_max = cons["g_min"], cons["g_max"]
    if g_min > g_max or dim * g_min + cons["lost_time"] > cons["cycle_max"]:
        raise ValueError(f"Constraint tidak bisa dipenuhi: {cons}")
    v_max = cfg.v_max_ratio * (g_max - g_min)

    positions = [repair(list(p), cons) for p in (initial_positions or [])][: cfg.n_particles]
    while len(positions) < cfg.n_particles:
        positions.append(repair([rng.uniform(g_min, g_max) for _ in range(dim)], cons))
    velocities = [[rng.uniform(-v_max, v_max) for _ in range(dim)] for _ in positions]

    pbest = [p[:] for p in positions]
    pbest_fit = [objective_function(p) for p in positions]
    best = min(range(len(positions)), key=pbest_fit.__getitem__)
    gbest, gbest_fit = pbest[best][:], pbest_fit[best]

    evaluations = len(positions)
    history = [gbest_fit]
    stall = 0
    iteration = 0

    for iteration in range(1, cfg.max_iterations + 1):
        w = cfg.w_start - (cfg.w_start - cfg.w_end) * iteration / cfg.max_iterations
        previous = gbest_fit
        for i, x in enumerate(positions):
            v = velocities[i]
            for d in range(dim):
                v[d] = (
                    w * v[d]
                    + cfg.c1 * rng.random() * (pbest[i][d] - x[d])
                    + cfg.c2 * rng.random() * (gbest[d] - x[d])
                )
                v[d] = min(max(v[d], -v_max), v_max)
            positions[i] = repair([x[d] + v[d] for d in range(dim)], cons)
            fit = objective_function(positions[i])
            evaluations += 1
            if fit < pbest_fit[i]:
                pbest[i], pbest_fit[i] = positions[i][:], fit
                if fit < gbest_fit:
                    gbest, gbest_fit = positions[i][:], fit
        history.append(gbest_fit)
        stall = stall + 1 if previous - gbest_fit <= cfg.tolerance else 0
        if stall >= cfg.stall_iterations:
            break

    if integer:
        gbest = _to_integer(gbest, cons)
        gbest_fit = objective_function(gbest)
        evaluations += 1

    return PSOResult(gbest, gbest_fit, iteration, evaluations, time.perf_counter() - started, history)


def PSO(objective_function, constraints: dict | None = None, **kwargs) -> list:
    """Interface README bagian 4B: best_solution = PSO(objective_function, constraints).

    Cocok langsung sebagai `pso_solver` pada TraCIController.run_optimization_loop (P2).
    """
    return optimize(objective_function, constraints, **kwargs).position
