"""Grey Wolf Optimizer (GWO) untuk durasi lampu hijau.

Serigala = vektor durasi hijau [g_N, g_E, g_S, g_W] (detik).
Objective function selalu DIMINIMALKAN: objective(green_times) -> float.
"""

import random
import time
from dataclasses import dataclass, field

from pso.pso import DEFAULT_CONSTRAINTS, _to_integer, repair


@dataclass
class GWOConfig:
    n_wolves: int = 30
    max_iterations: int = 100
    a_start: float = 2.0          # parameter eksplorasi turun linear ke a_end
    a_end: float = 0.0
    stall_iterations: int = 25    # berhenti jika alpha tidak membaik selama ini
    tolerance: float = 1e-9


@dataclass
class GWOResult:
    position: list
    fitness: float
    iterations: int
    evaluations: int
    elapsed_s: float
    history: list = field(default_factory=list)  # fitness alpha tiap iterasi


def _update_hierarchy(
    pos: list,
    fit: float,
    alpha: list,
    alpha_fit: float,
    beta: list,
    beta_fit: float,
    delta: list,
    delta_fit: float,
) -> tuple[list, float, list, float, list, float]:
    """Perbarui tiga serigala terbaik (alpha, beta, delta) dari kandidat baru."""
    if fit < alpha_fit:
        return pos[:], fit, alpha, alpha_fit, beta, beta_fit
    if fit < beta_fit:
        return alpha, alpha_fit, pos[:], fit, beta, beta_fit
    if fit < delta_fit:
        return alpha, alpha_fit, beta, beta_fit, pos[:], fit
    return alpha, alpha_fit, beta, beta_fit, delta, delta_fit


def _encircle_step(leader_val: float, wolf_val: float, a: float, rng: random.Random) -> float:
    """Hitung satu komponen posisi baru (X1/X2/X3) terhadap satu pemimpin."""
    r1 = rng.random()
    r2 = rng.random()
    A = 2.0 * a * r1 - a
    C = 2.0 * r2
    D = abs(C * leader_val - wolf_val)
    return leader_val - A * D


def optimize(
    objective_function,
    constraints: dict | None = None,
    config: GWOConfig | None = None,
    seed: int | None = None,
    initial_positions: list | None = None,
    integer: bool = True,
) -> GWOResult:
    """Jalankan GWO dan kembalikan solusi terbaik beserta jejak konvergensinya.

    initial_positions: tebakan awal (mis. rencana yang sedang berjalan) yang
    dijadikan serigala pertama, sisanya acak.
    """
    started = time.perf_counter()
    cons = {**DEFAULT_CONSTRAINTS, **(constraints or {})}
    cfg = config or GWOConfig()
    if cfg.n_wolves < 3:
        raise ValueError(f"GWO membutuhkan minimal 3 serigala, diterima {cfg.n_wolves}")
    dim = cons["n_phases"]
    g_min, g_max = cons["g_min"], cons["g_max"]
    if g_min > g_max or dim * g_min + cons["lost_time"] > cons["cycle_max"]:
        raise ValueError(f"Constraint tidak bisa dipenuhi: {cons}")

    rng = random.Random(seed)
    positions = [repair(list(p), cons) for p in (initial_positions or [])][: cfg.n_wolves]
    while len(positions) < cfg.n_wolves:
        positions.append(repair([rng.uniform(g_min, g_max) for _ in range(dim)], cons))

    fitnesses = [objective_function(p) for p in positions]
    ranked = sorted(range(len(positions)), key=fitnesses.__getitem__)
    alpha, alpha_fit = positions[ranked[0]][:], fitnesses[ranked[0]]
    beta, beta_fit = positions[ranked[1]][:], fitnesses[ranked[1]]
    delta, delta_fit = positions[ranked[2]][:], fitnesses[ranked[2]]

    evaluations = len(positions)
    history = [alpha_fit]
    stall = 0
    iteration = 0

    for iteration in range(1, cfg.max_iterations + 1):
        a = cfg.a_start - (cfg.a_start - cfg.a_end) * iteration / cfg.max_iterations
        previous = alpha_fit
        for i, x in enumerate(positions):
            new_pos = []
            for d in range(dim):
                x1 = _encircle_step(alpha[d], x[d], a, rng)
                x2 = _encircle_step(beta[d], x[d], a, rng)
                x3 = _encircle_step(delta[d], x[d], a, rng)
                new_pos.append((x1 + x2 + x3) / 3.0)
            positions[i] = repair(new_pos, cons)
            fit = objective_function(positions[i])
            evaluations += 1
            alpha, alpha_fit, beta, beta_fit, delta, delta_fit = _update_hierarchy(
                positions[i], fit, alpha, alpha_fit, beta, beta_fit, delta, delta_fit
            )

        history.append(alpha_fit)
        # Hanya hitung stall pada fase eksploitasi (a <= 1.0) agar eksplorasi awal tidak berhenti prematur
        if a <= 1.0:
            stall = stall + 1 if previous - alpha_fit <= cfg.tolerance else 0
            if stall >= cfg.stall_iterations:
                break

    if integer:
        alpha = _to_integer(alpha, cons)
        alpha_fit = objective_function(alpha)
        evaluations += 1

    return GWOResult(alpha, alpha_fit, iteration, evaluations, time.perf_counter() - started, history)


def GWO(objective_function, constraints: dict | None = None, **kwargs) -> list:
    """Interface kompatibel dengan PSO: best_solution = GWO(objective_function, constraints).

    Cocok langsung sebagai `pso_solver` pada TraCIController.run_optimization_loop (P2).
    """
    return optimize(objective_function, constraints, **kwargs).position
