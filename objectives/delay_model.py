"""Model analitik delay (HCM control delay, d1 + d2) per lajur.

PSO menilai ratusan kandidat durasi hijau tiap langkah kontrol, jadi SUMO tidak
bisa dijalankan ulang per kandidat. Model ini memperkirakan delay dari arus
yang terukur.
"""

import math

LOST_TIME = 12.0                 # detik/siklus: 4 fase x 3 s kuning
ANALYSIS_PERIOD_H = 0.25         # T, default HCM
K_INCREMENTAL = 0.5              # sinyal pretimed
I_UPSTREAM = 1.0                 # simpang terisolasi

# Hasil kalibrasi pada jaringan P1 (python -m objectives.calibrate).
# Urutan lajur = indeks lajur SUMO: 0 belok kanan, 1 lurus, 2 belok kiri.
SATURATION_FLOW = (1508.0, 1964.0, 1832.0)   # kendaraan/jam/lajur
GREEN_LOST = (0.66, 1.86, 1.32)              # hijau efektif = hijau - nilai ini

MOVEMENT_SHARE = (0.2, 0.6, 0.2)  # porsi kanan/lurus/kiri pada rute P1
FALLBACK_INTERVAL = 132.0         # detik, siklus baseline P1


def lane_flows(traffic_data: dict) -> list:
    """Arus per lajur [4 fase][3 lajur] dalam kendaraan/jam.

    Prioritas: "lane_flow" (terukur) -> "arrival_flow" per lengan -> perkiraan
    kasar dari "vehicle_count" (hanya untuk dummy data README).
    """
    if "lane_flow" in traffic_data:
        return traffic_data["lane_flow"]
    if "arrival_flow" in traffic_data:
        per_approach = traffic_data["arrival_flow"]
    else:
        interval = traffic_data.get("interval", FALLBACK_INTERVAL)
        per_approach = [n * 3600.0 / interval for n in traffic_data["vehicle_count"]]
    return [[q * share for share in MOVEMENT_SHARE] for q in per_approach]


def hcm_delay(flow: float, green: float, cycle: float, lane: int) -> float:
    """Delay rata-rata (detik/kendaraan) satu lajur."""
    ratio = max(green - GREEN_LOST[lane], 1.0) / cycle
    capacity = SATURATION_FLOW[lane] * ratio
    x = flow / capacity
    d1 = 0.5 * cycle * (1.0 - ratio) ** 2 / (1.0 - min(1.0, x) * ratio)
    t = ANALYSIS_PERIOD_H
    d2 = 900.0 * t * (
        (x - 1.0) + math.sqrt((x - 1.0) ** 2 + 8.0 * K_INCREMENTAL * I_UPSTREAM * x / (capacity * t))
    )
    return d1 + d2


def phase_delays(traffic_data: dict, green_times: list) -> tuple:
    """Kembalikan (delay per kendaraan tiap fase, arus total tiap fase)."""
    cycle = sum(green_times) + LOST_TIME
    delays, flows = [], []
    for lanes, green in zip(lane_flows(traffic_data), green_times):
        per_lane = [hcm_delay(q, green, cycle, i) for i, q in enumerate(lanes)]
        total = sum(lanes)
        if total > 0:
            delays.append(sum(q * d for q, d in zip(lanes, per_lane)) / total)
        else:
            delays.append(sum(per_lane) / len(per_lane))
        flows.append(total)
    return delays, flows


def degree_of_saturation(flows_by_lane: list, green_times: list) -> float:
    """x kritis = rasio arus/kapasitas terbesar pada rencana sinyal yang diberikan."""
    cycle = sum(green_times) + LOST_TIME
    return max(
        q / (SATURATION_FLOW[i] * max(green - GREEN_LOST[i], 1.0) / cycle)
        for lanes, green in zip(flows_by_lane, green_times)
        for i, q in enumerate(lanes)
    )
