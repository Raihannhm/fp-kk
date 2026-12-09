"""P4 - Objective function. Semua DIMINIMALKAN agar kompatibel dengan PSO (P3).

Signature sesuai README bagian 4C: f(traffic_data, green_times) -> fitness.
"""

import math

from .delay_model import phase_delays

FREE_FLOW_TT = 286.40 / 13.89   # detik, sama dengan traci_controller (P2)
TIE_BREAK = 3e-4                # bobot delay pada objective Shannon

ALPHA_MIN, ALPHA_MAX = 0.3, 1.5
ALPHA_X0, ALPHA_K = 0.70, 10.0


def delay_distribution(delays: list) -> list:
    """k_i = d_i / jumlah d_j : porsi delay tiap fase."""
    total = sum(delays)
    if total <= 0:
        return [1.0 / len(delays)] * len(delays)
    return [d / total for d in delays]


def shannon_entropy(delays: list) -> float:
    """H = -sum k_i ln k_i. Maksimum ln(m) saat delay semua fase sama."""
    return -sum(k * math.log(k) for k in delay_distribution(delays) if k > 0)


def fairness_index(delays: list) -> float:
    """H ternormalisasi 0..1 (1 = paling adil)."""
    return shannon_entropy(delays) / math.log(len(delays))


def weighted_delay(delays: list, flows: list) -> float:
    """D = sum q_i d_i / sum q_i."""
    total = sum(flows)
    if total <= 0:
        return sum(delays) / len(delays)
    return sum(q * d for q, d in zip(flows, delays)) / total


def alpha_sigmoid(x: float) -> float:
    return ALPHA_MIN + (ALPHA_MAX - ALPHA_MIN) / (1.0 + math.exp(-ALPHA_K * (x - ALPHA_X0)))


def objective_ttt(traffic_data: dict, green_times: list) -> float:
    """Model A: Total Travel Time (kendaraan-jam per jam demand)."""
    delays, flows = phase_delays(traffic_data, green_times)
    return sum(q * (FREE_FLOW_TT + d) for q, d in zip(flows, delays)) / 3600.0


def objective_shannon(traffic_data: dict, green_times: list) -> float:
    """Model B: ketidakadilan = ln(m) - H.

    Entropy saja punya banyak solusi seri (delay bisa sama rata tapi semuanya
    besar). TIE_BREAK x D mengarahkan PSO ke siklus dengan delay terkecil di
    antara yang setara adilnya. Bobot 1e-5 terlalu lemah (swarm berhenti di
    siklus panjang); pada 3e-4 hasilnya stabil antar seed dan fairness tetap
    >= 0,999.
    """
    delays, flows = phase_delays(traffic_data, green_times)
    return math.log(len(delays)) - shannon_entropy(delays) + TIE_BREAK * weighted_delay(delays, flows)


def objective_hybrid(traffic_data: dict, green_times: list) -> float:
    """Model C (opsional), formulasi proposal: max H / D^alpha(x).

    x diambil dari kondisi saat ini (bukan dari kandidat), jadi alpha tetap
    selama satu kali PSO.
    """
    delays, flows = phase_delays(traffic_data, green_times)
    x = traffic_data.get("degree_of_saturation", traffic_data.get("saturation", 0.0))
    return -shannon_entropy(delays) / weighted_delay(delays, flows) ** alpha_sigmoid(x)


OBJECTIVES = {"ttt": objective_ttt, "shannon": objective_shannon, "hybrid": objective_hybrid}
