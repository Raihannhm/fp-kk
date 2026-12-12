"""P5 — Evaluasi performa dan perbandingan model eksperimen.

Signature sesuai README bagian 4D:
    results = evaluate(waiting_time, queue_length, travel_time, throughput, phase_delays)
"""

import csv
from pathlib import Path
import random
import xml.etree.ElementTree as ET

from objectives import OBJECTIVES, fairness_index, phase_delays
from objectives.functions import FREE_FLOW_TT
from pso import PSO

SCENARIOS = {
    "balanced": [400.0, 400.0, 400.0, 400.0],
    "unbalanced": [800.0, 200.0, 600.0, 150.0],
    "high_volume": [850.0, 850.0, 850.0, 850.0],
}
MODELS = ("fixed", "ttt", "shannon", "hybrid")
FIXED_GREENS = [30.0, 30.0, 30.0, 30.0]
APPROACH_EDGES = ("N2C", "E2C", "S2C", "W2C")


def _mean(xs) -> float:
    if isinstance(xs, (int, float)):
        return float(xs)
    vals = [float(x) for x in xs]
    return sum(vals) / len(vals) if vals else 0.0


def jains_index(delays: list[float]) -> float:
    """Jain's Fairness Index: (sum d)^2 / (n * sum d^2), rentang [1/n, 1]."""
    denom = len(delays) * sum(d * d for d in delays)
    return (sum(delays) ** 2 / denom) if denom > 0 else 1.0


def evaluate(waiting_time, queue_length, travel_time, throughput, phase_delays) -> dict:
    """Hitung 5 metrik utama P5 sesuai interface README bagian 4D."""
    delays = [max(float(d), 0.0) for d in phase_delays]
    total_tt = float(travel_time) if isinstance(travel_time, (int, float)) else sum(float(t) for t in travel_time)
    lo, hi = min(delays), max(delays)
    ratio = 1.0 if hi <= 0 else (hi / lo if lo > 0 else float("inf"))

    return {
        "avg_waiting_s": round(_mean(waiting_time), 2),
        "avg_queue_m": round(_mean(queue_length), 2),
        "total_travel_time_s": round(total_tt, 2),
        "throughput_veh_h": round(float(throughput), 2),
        "fairness_entropy": round(fairness_index(delays), 4),
        "fairness_jain": round(jains_index(delays), 4),
        "disparity_ratio": round(ratio, 4) if ratio != float("inf") else float("inf"),
        "phase_delays_s": [round(d, 2) for d in delays],
    }


def evaluate_sumo(tripinfo: Path, queue: Path | None = None, duration_s: float = 3600.0) -> dict:
    """Evaluasi langsung dari file `tripinfo.xml` dan `queue.xml` hasil SUMO."""
    per_arm = {arm: [] for arm in "NESW"}
    waits, travel_times, completed = [], [], 0

    for trip in ET.parse(tripinfo).getroot().findall("tripinfo"):
        completed += float(trip.get("arrival", -1)) >= 0
        vid_parts = trip.get("id", "").split("_")
        arm = vid_parts[1] if len(vid_parts) > 1 and vid_parts[1] in per_arm else trip.get("departLane", "N")[0]
        depart_delay = max(float(trip.get("departDelay", 0)), 0.0)
        delay = max(float(trip.get("timeLoss", 0)), 0.0) + depart_delay
        per_arm[arm].append(delay)
        waits.append(max(float(trip.get("waitingTime", 0)), 0.0))
        travel_times.append(max(float(trip.get("duration", 0)), 0.0) + depart_delay)

    arm_queues = [0.0] * 4
    if queue and queue.exists():
        steps = ET.parse(queue).getroot().findall("data")
        for data in steps:
            lanes = data.find("lanes")
            if lanes is not None:
                for lane in lanes.findall("lane"):
                    edge = lane.get("id", "").split("_")[0]
                    if edge in APPROACH_EDGES:
                        arm_queues[APPROACH_EDGES.index(edge)] += float(lane.get("queueing_length", 0))
        if steps:
            arm_queues = [q / len(steps) for q in arm_queues]

    phase_d = [_mean(per_arm[a]) for a in "NESW"]
    all_d = [d for vals in per_arm.values() for d in vals]
    res = evaluate(waits, arm_queues, travel_times, completed * 3600.0 / duration_s, phase_d)
    res["avg_delay_s"] = round(_mean(all_d), 2)
    return res


def dummy_dataset(seeds=(1, 2, 3)) -> list[dict]:
    """Bangkitkan dummy dataset (Tahap 1) tanpa perlu menjalankan SUMO."""
    rows = []
    for scenario, base_flows in SCENARIOS.items():
        for model in MODELS:
            for seed in seeds:
                rng = random.Random(hash((scenario, model, seed)) & 0xFFFFFFFF)
                flows = [q * rng.uniform(0.97, 1.03) for q in base_flows]
                td = {"arrival_flow": flows, "saturation": min(sum(flows) / 3200.0, 1.0)}
                greens = FIXED_GREENS if model == "fixed" else PSO(lambda g: OBJECTIVES[model](td, g), seed=seed)
                delays, _ = phase_delays(td, greens)
                avg_d = sum(d * q for d, q in zip(delays, flows)) / sum(flows)
                queues = [(q / 3600.0) * d * 3.7 for q, d in zip(flows, delays)]
                total_tt = sum(q * (2 * FREE_FLOW_TT + d) for q, d in zip(flows, delays))
                thruput = min(sum(flows), 2925.0)
                res = evaluate(avg_d * 0.78, queues, total_tt, thruput, delays)
                rows.append({"scenario": scenario, "model": model, "seed": seed, "avg_delay_s": round(avg_d, 2), **res})
    return rows


def compare_models(rows: list[dict], baseline: str = "fixed") -> list[dict]:
    """Rata-ratakan hasil antar-seed dan hitung % perubahan terhadap baseline."""
    grouped: dict[tuple[str, str], list[dict]] = {}
    for r in rows:
        grouped.setdefault((r["scenario"], r["model"]), []).append(r)

    keys = ("avg_waiting_s", "avg_delay_s", "avg_queue_m", "total_travel_time_s",
            "throughput_veh_h", "fairness_entropy", "fairness_jain", "disparity_ratio")
    avg_rows = []
    for (scenario, model), items in grouped.items():
        rec = {"scenario": scenario, "model": model}
        for k in keys:
            rec[k] = round(_mean([x.get(k, _mean(x["phase_delays_s"])) for x in items]), 4 if "fairness" in k else 2)
        avg_rows.append(rec)

    base_map = {r["scenario"]: r for r in avg_rows if r["model"] == baseline}
    for r in avg_rows:
        b = base_map.get(r["scenario"], r)
        b_wait, b_tt = b["avg_waiting_s"] or 1.0, b["total_travel_time_s"] or 1.0
        r["wait_gain_pct"] = round((b["avg_waiting_s"] - r["avg_waiting_s"]) / b_wait * 100, 2)
        r["ttt_gain_pct"] = round((b["total_travel_time_s"] - r["total_travel_time_s"]) / b_tt * 100, 2)
    return avg_rows


CSV_FIELDS = (
    "scenario", "model", "seed", "throughput_veh_h", "avg_waiting_s", "avg_delay_s",
    "avg_queue_m", "total_travel_time_s", "fairness_entropy", "fairness_jain", "disparity_ratio",
    "delay_N", "delay_E", "delay_S", "delay_W",
)


def save_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for r in rows:
            d = r.get("phase_delays_s", [0.0] * 4)
            out = {k: r.get(k, "") for k in CSV_FIELDS}
            out.update(delay_N=d[0], delay_E=d[1], delay_S=d[2], delay_W=d[3])
            writer.writerow(out)


def load_csv(path: Path) -> list[dict]:
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for raw in csv.DictReader(f):
            delays = [float(raw[f"delay_{a}"]) for a in "NESW"]
            rec = {k: (raw[k] if k in ("scenario", "model") else float(raw[k]))
                   for k in CSV_FIELDS[:11] if raw.get(k, "") != ""}
            if "seed" in rec:
                rec["seed"] = int(rec["seed"])
            rec["phase_delays_s"] = delays
            rows.append(rec)
    return rows
