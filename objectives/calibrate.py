"""Ukur saturation flow per jenis lajur pada jaringan P1.

Semua lajur diberi demand sangat padat, lalu dihitung kendaraan yang keluar
per hijau untuk G = 15, 30, 45 s. Garis lurus n = s * (G - lost) / 3600
memberikan s dan lost. Jalankan ulang jika jaringan atau tipe kendaraan berubah.

    python -m objectives.calibrate
"""

import tempfile
from pathlib import Path

import traci

from run_optimization import ensure_sumo_on_path
from traci_integration import APPROACH_EDGES, TraCIController

SUMO_DIR = Path(__file__).resolve().parent.parent / "sumo"
GREENS = (15, 30, 45)


def _write_heavy_routes(path: Path) -> None:
    head = (SUMO_DIR / "routes" / "high_volume.rou.xml").read_text(encoding="utf-8")
    head = head.split("<!-- Scenario")[0]
    flows = "".join(
        f'<flow id="cal_{a}_{m}" type="veh_dist" route="{a}_{m}" begin="0" end="3600" '
        f'vehsPerHour="1000" departLane="{lane}" departSpeed="max"/>\n'
        for a in "NESW"
        for lane, m in enumerate("RSL")
    )
    path.write_text(head + flows + "</routes>\n", encoding="utf-8")


def _discharge_samples(green: int, routes: Path, seed: int, steps: int = 1200) -> dict:
    """Jumlah kendaraan keluar per hijau, hanya untuk lajur yang tetap antre."""
    samples = {0: [], 1: [], 2: []}
    traci.start([
        "sumo", "-n", str(SUMO_DIR / "network" / "intersection.net.xml"), "-r", str(routes),
        "--time-to-teleport", "-1", "--no-warnings", "true", "--no-step-log", "true",
        "--seed", str(seed),
    ])
    try:
        traci.simulationStep()
        TraCIController().set_green_durations([green] * 4)
        counters, previous = {}, {}
        for _ in range(steps):
            traci.simulationStep()
            active = traci.trafficlight.getPhase("C") // 2
            for phase, edge in enumerate(APPROACH_EDGES):
                for lane in range(3):
                    lane_id = f"{edge}_{lane}"
                    ids = set(traci.lane.getLastStepVehicleIDs(lane_id))
                    left = len(previous.get(lane_id, set()) - ids)
                    previous[lane_id] = ids
                    if phase == active:
                        counters[lane_id] = counters.get(lane_id, 0) + left
                    elif lane_id in counters:
                        total = counters.pop(lane_id) + left
                        if traci.lane.getLastStepHaltingNumber(lane_id) >= 3:
                            samples[lane].append(total)
    finally:
        traci.close()
    return samples


def calibrate(seeds: tuple = (1, 2)) -> list:
    ensure_sumo_on_path()
    with tempfile.TemporaryDirectory() as tmp:
        routes = Path(tmp) / "calibration.rou.xml"
        _write_heavy_routes(routes)
        runs = {g: [_discharge_samples(g, routes, s) for s in seeds] for g in GREENS}

    result = []
    mean_x = sum(GREENS) / len(GREENS)
    for lane in range(3):
        ys = []
        for g in GREENS:
            values = [n for run in runs[g] for n in run[lane]]
            ys.append(sum(values) / len(values))
        mean_y = sum(ys) / len(ys)
        slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(GREENS, ys)) / sum(
            (x - mean_x) ** 2 for x in GREENS
        )
        result.append((slope * 3600.0, mean_x - mean_y / slope))
    return result


if __name__ == "__main__":
    for name, (flow, lost) in zip(("kanan", "lurus", "kiri"), calibrate()):
        print(f"lajur {name}: saturation flow {flow:.0f} veh/jam, lost {lost:.2f} s")
