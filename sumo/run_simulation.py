"""Run SUMO traffic simulation scenarios and export summary traffic data."""

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET


SCENARIOS = ("balanced", "unbalanced", "high_volume")
APPROACH_EDGES = ("N2C", "E2C", "S2C", "W2C")


def _find_sumo(gui: bool = False) -> str:
    binary = "sumo-gui" if gui else "sumo"
    found = shutil.which(binary)
    if found:
        return found
    for name in (binary, f"{binary}.exe"):
        venv_bin = Path(sys.executable).parent / name
        if venv_bin.exists():
            return str(venv_bin)
    raise FileNotFoundError(f"{binary} not found. Activate .venv or install eclipse-sumo.")


def parse_simulation_output(scenario: str, output_dir: Path) -> dict:
    """Parse SUMO tripinfo and queue XML outputs into the agreed traffic_data format."""
    tripinfo_path = output_dir / f"{scenario}_tripinfo.xml"
    queue_path = output_dir / f"{scenario}_queue.xml"

    delays = {e: [] for e in APPROACH_EDGES}
    travel_times = {e: [] for e in APPROACH_EDGES}
    counts = {e: 0 for e in APPROACH_EDGES}

    if tripinfo_path.exists():
        tree = ET.parse(tripinfo_path)
        for trip in tree.getroot().findall("tripinfo"):
            depart_lane = trip.attrib.get("departLane", "")
            edge = depart_lane.split("_")[0]
            if edge in delays:
                delays[edge].append(float(trip.attrib.get("waitingTime", 0.0)))
                travel_times[edge].append(float(trip.attrib.get("duration", 0.0)))
                counts[edge] += 1

    queue_samples = {e: [] for e in APPROACH_EDGES}
    if queue_path.exists():
        tree = ET.parse(queue_path)
        for data in tree.getroot().findall("data"):
            step_q = {e: 0.0 for e in APPROACH_EDGES}
            lanes = data.find("lanes")
            if lanes is not None:
                for lane in lanes.findall("lane"):
                    edge = lane.attrib.get("id", "").split("_")[0]
                    if edge in step_q:
                        step_q[edge] += float(lane.attrib.get("queueing_length", 0.0))
            for e in APPROACH_EDGES:
                queue_samples[e].append(step_q[e])

    avg_delay = [
        round(sum(delays[e]) / len(delays[e]), 2) if delays[e] else 0.0
        for e in APPROACH_EDGES
    ]
    avg_travel_time = [
        round(sum(travel_times[e]) / len(travel_times[e]), 2) if travel_times[e] else 0.0
        for e in APPROACH_EDGES
    ]
    avg_queue_m = [
        round(sum(queue_samples[e]) / len(queue_samples[e]), 2) if queue_samples[e] else 0.0
        for e in APPROACH_EDGES
    ]
    veh_counts = [counts[e] for e in APPROACH_EDGES]

    # Approximate saturation ratio relative to 3600 veh/h theoretical intersection capacity
    total_vehicles = sum(veh_counts)
    saturation = round(min(total_vehicles / 3600.0, 1.0), 4)

    return {
        "scenario": scenario,
        "phases": list(APPROACH_EDGES),
        "traffic_data": {
            "delay": avg_delay,
            "queue": avg_queue_m,
            "travel_time": avg_travel_time,
            "vehicle_count": veh_counts,
            "saturation": saturation,
        },
        "total_vehicles_completed": total_vehicles,
    }


def run_scenario(scenario: str, gui: bool = False) -> dict:
    base_dir = Path(__file__).resolve().parent
    config_path = base_dir / "configs" / f"{scenario}.sumocfg"
    output_dir = base_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    sumo_bin = _find_sumo(gui=gui)
    cmd = [sumo_bin, "-c", str(config_path)]
    print(f"\n=== Running scenario: {scenario} ===")
    subprocess.run(cmd, check=True)

    result = parse_simulation_output(scenario, output_dir)
    json_path = output_dir / f"{scenario}_traffic_data.json"
    json_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(f"Saved traffic data to: {json_path}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Run P1 SUMO traffic scenarios.")
    parser.add_argument(
        "--scenario",
        choices=[*SCENARIOS, "all"],
        default="all",
        help="Scenario to run (default: all).",
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Launch with sumo-gui instead of headless sumo.",
    )
    args = parser.parse_args()

    targets = SCENARIOS if args.scenario == "all" else (args.scenario,)
    for sc in targets:
        run_scenario(sc, gui=args.gui)


if __name__ == "__main__":
    main()
