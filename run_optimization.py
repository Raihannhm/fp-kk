"""Integrasi P1 (SUMO) + P2 (TraCI) + P3 (PSO) + P4 (objective function).

    python run_optimization.py --scenario unbalanced --model ttt
    python run_optimization.py --scenario all --model all --seeds 1 2 3

Model: fixed (baseline P1), ttt (A), shannon (B), hybrid (C).
Optimizer: pso (utama), gwo dan aco (pembanding); pilih dengan --optimizer.
"""

import argparse
import json
import math
import os
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import deque
from pathlib import Path

import traci

from aco import optimize as aco_optimize
from gwo import optimize as gwo_optimize
from objectives import OBJECTIVES, degree_of_saturation, shannon_entropy
from pso import optimize as pso_optimize
from traci_integration import APPROACH_EDGES, TraCIController
from traci_integration.traci_controller import CONFIG_DIR

SCENARIOS = ("balanced", "unbalanced", "high_volume")
BASELINES = ("fixed", "actuated")   # tanpa optimizer
MODELS = (*BASELINES, *OBJECTIVES)
ACTUATED_FILE = CONFIG_DIR.parent / "network" / "actuated.add.xml"
OPTIMIZERS = {"pso": pso_optimize, "gwo": gwo_optimize, "aco": aco_optimize}
RESULTS_DIR = Path(__file__).resolve().parent / "results"


def ensure_sumo_on_path() -> None:
    """Pakai SUMO dari virtualenv jika belum ada di PATH (berguna di Windows)."""
    if shutil.which("sumo") is None:
        scripts = str(Path(sys.executable).parent)
        os.environ["PATH"] = scripts + os.pathsep + os.environ["PATH"]


class DemandAwareController(TraCIController):
    """TraCIController (P2) + pengukuran arus datang per lajur.

    Data P2 adalah potret sesaat: jumlah kendaraan di lengan bergantung pada
    fase yang sedang hijau, bukan pada demand. Di sini setiap kendaraan
    dihitung sekali saat pertama kali ingin masuk jaringan (termasuk yang
    masih tertahan karena lengan penuh), lalu dirata-rata pada jendela waktu.
    """

    def __init__(self, scenario: str, run_dir: Path, seed: int, window: float = 300.0,
                 gui: bool = False, record: bool = False, actuated: bool = False,
                 delay: int = 40):
        super().__init__(scenario=scenario, gui=gui)
        self.actuated = actuated
        self.delay = delay
        self.run_dir = run_dir
        self.seed = seed
        self.window = window
        self.record = record
        self._arrivals = deque()     # (waktu, fase, lajur)
        self._seen = set()
        self._lane_of_turn = {}
        self.traj = []

    def connect(self) -> None:
        ensure_sumo_on_path()
        self.run_dir.mkdir(parents=True, exist_ok=True)
        out = lambda name: str(self.run_dir / f"{self.scenario}_{name}.xml")
        traci.start([
            "sumo-gui" if self.gui else "sumo",
            "-c", str(CONFIG_DIR / f"{self.scenario}.sumocfg"),
            "--no-warnings", "true",
            "--seed", str(self.seed),
            "--tripinfo-output", out("tripinfo"),
            "--summary-output", out("summary"),
            "--queue-output", out("queue"),
            "--tripinfo-output.write-unfinished", "true",
            "--tripinfo-output.write-undeparted", "true",
            *(["--additional-files", str(ACTUATED_FILE)] if self.actuated else []),
            # GUI: langsung jalan, jeda per step supaya bisa diamati, tutup sendiri saat selesai
            *(["--start", "true", "--quit-on-end", "true", "--delay", str(self.delay)] if self.gui else []),
        ])
        if self.actuated:
            traci.trafficlight.setProgram(self.tls_id, "actuated")
        for phase, edge in enumerate(APPROACH_EDGES):
            for lane in range(traci.edge.getLaneNumber(edge)):
                for link in traci.lane.getLinks(f"{edge}_{lane}"):
                    to_edge = link[0].rsplit("_", 1)[0]
                    self._lane_of_turn[(edge, to_edge)] = (phase, lane)

    def step(self, num_steps: int = 1) -> None:
        for _ in range(num_steps):
            super().step(1)
            now = traci.simulation.getTime()
            waiting = set(traci.simulation.getDepartedIDList())
            waiting.update(traci.simulation.getPendingVehicles())
            for vid in waiting - self._seen:
                route = traci.vehicle.getRoute(vid)
                self._arrivals.append((now, *self._lane_of_turn[(route[0], route[1])]))
                self._seen.add(vid)
            if self.record:
                veh = []
                for vid in traci.vehicle.getIDList():
                    x, y = traci.vehicle.getPosition(vid)
                    v = traci.vehicle.getSpeed(vid)
                    veh.append([round(x, 1), round(y, 1), round(v, 1)])
                self.traj.append({
                    "t": round(now, 1),
                    "tls": traci.trafficlight.getRedYellowGreenState(self.tls_id),
                    "green": [round(g, 1) for g in self.get_green_durations()],
                    "veh": veh,
                })

    def get_lane_flows(self) -> list:
        now = traci.simulation.getTime()
        while self._arrivals and self._arrivals[0][0] <= now - self.window:
            self._arrivals.popleft()
        span = max(min(now, self.window), 1.0)
        flows = [[0.0] * 3 for _ in APPROACH_EDGES]
        for _, phase, lane in self._arrivals:
            flows[phase][lane] += 3600.0 / span
        return flows

    def get_traffic_data(self) -> dict:
        data = super().get_traffic_data()
        flows = self.get_lane_flows()
        data["lane_flow"] = flows
        data["arrival_flow"] = [sum(lanes) for lanes in flows]
        data["degree_of_saturation"] = round(degree_of_saturation(flows, self.get_green_durations()), 4)
        return data


class Solver:
    """Solver optimasi untuk run_optimization_loop (P2), sekaligus mencatat waktu hitung."""

    def __init__(self, controller: TraCIController, seed: int, optimizer: str = "pso"):
        self.controller = controller
        self.seed = seed
        self.optimizer_fn = OPTIMIZERS[optimizer]
        self.times = []

    def __call__(self, objective_function, constraints):
        result = self.optimizer_fn(
            objective_function,
            constraints,
            seed=self.seed * 1000 + len(self.times),
            initial_positions=[self.controller.get_green_durations()],
        )
        self.times.append(result.elapsed_s)
        return result.position


def summarize(tripinfo: Path) -> dict:
    """Ringkasan semua kendaraan, termasuk yang belum sampai / belum bisa masuk.

    delay = timeLoss + departDelay, supaya antrean di luar jaringan ikut dihitung.
    """
    per_arm = {arm: [] for arm in "NESW"}
    waiting, completed, total = [], 0, 0
    for trip in ET.parse(tripinfo).getroot().findall("tripinfo"):
        total += 1
        completed += float(trip.get("arrival", -1)) >= 0
        arm = trip.get("id").split("_")[1]
        delay = max(float(trip.get("timeLoss", 0)), 0.0) + max(float(trip.get("departDelay", 0)), 0.0)
        per_arm[arm].append(delay)
        waiting.append(max(float(trip.get("waitingTime", 0)), 0.0))
    arm_delay = [sum(v) / len(v) if v else 0.0 for v in per_arm.values()]
    every = [d for values in per_arm.values() for d in values]
    return {
        "vehicles": total,
        "completed": completed,
        "avg_waiting_s": round(sum(waiting) / total, 2),
        "avg_delay_s": round(sum(every) / total, 2),
        "arm_delay_s": [round(d, 2) for d in arm_delay],
        "fairness": round(shannon_entropy(arm_delay) / math.log(4), 4),
    }


def run(scenario: str, model: str, seed: int = 1, steps: int = 3600, interval: int = 132,
        gui: bool = False, optimizer: str = "pso", record: bool = False, delay: int = 40) -> dict:
    baseline = model in BASELINES
    suffix = "" if optimizer == "pso" or baseline else f"_{optimizer}"
    run_dir = RESULTS_DIR / scenario / f"{model}{suffix}_seed{seed}"
    with DemandAwareController(scenario, run_dir, seed, gui=gui, record=record,
                               actuated=model == "actuated", delay=delay) as ctrl:
        solver = Solver(ctrl, seed, optimizer=optimizer)
        history = ctrl.run_optimization_loop(
            total_steps=steps,
            control_interval=interval,
            pso_solver=None if baseline else solver,
            objective_fn=OBJECTIVES.get(model),
        )["history"]
        if record:
            (run_dir / f"{scenario}_traj.json").write_text(
                json.dumps(ctrl.traj), encoding="utf-8"
            )

    result = {
        "scenario": scenario,
        "model": model,
        "optimizer": model if baseline else optimizer,
        "seed": seed,
        **summarize(run_dir / f"{scenario}_tripinfo.xml"),
        "pso_max_s": round(max(solver.times), 3) if solver.times else 0.0,
        "opt_mean_s": round(sum(solver.times) / len(solver.times), 4) if solver.times else 0.0,
    }
    (run_dir / "summary.json").write_text(json.dumps({**result, "history": history}, indent=2), encoding="utf-8")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Optimasi sinyal PSO/GWO/ACO pada simulasi SUMO.")
    parser.add_argument("--scenario", choices=(*SCENARIOS, "all"), default="balanced")
    parser.add_argument("--model", choices=(*MODELS, "all"), default="ttt")
    parser.add_argument("--optimizer", choices=(*OPTIMIZERS, "all"), default="pso")
    parser.add_argument("--seeds", type=int, nargs="+", default=[1])
    parser.add_argument("--steps", type=int, default=3600)
    parser.add_argument("--interval", type=int, default=132, help="detik antar optimasi")
    parser.add_argument("--gui", action="store_true", help="tampilkan sumo-gui")
    parser.add_argument("--delay", type=int, default=40, help="jeda ms per step di sumo-gui (besar = lambat)")
    parser.add_argument("--record", action="store_true", help="rekam trajektori untuk animasi GIF")
    args = parser.parse_args()

    scenarios = SCENARIOS if args.scenario == "all" else (args.scenario,)
    models = MODELS if args.model == "all" else (args.model,)
    optimizers = tuple(OPTIMIZERS) if args.optimizer == "all" else (args.optimizer,)
    print(f"{'scenario':<12}{'model':<9}{'opt':<5}{'seed':>4}{'selesai':>9}{'tunggu':>9}{'delay':>9}"
          f"{'fairness':>10}{'opt maks':>10}  delay N/E/S/W")
    for scenario in scenarios:
        for model in models:
            model_opts = ("pso",) if model in BASELINES else optimizers
            for opt in model_opts:
                for seed in args.seeds:
                    r = run(scenario, model, seed, args.steps, args.interval, args.gui,
                            optimizer=opt, record=args.record, delay=args.delay)
                    print(f"{scenario:<12}{model:<9}{r['optimizer']:<5}{seed:>4}{r['completed']:>9}{r['avg_waiting_s']:>9}"
                          f"{r['avg_delay_s']:>9}{r['fairness']:>10}{r['pso_max_s']:>10}  {r['arm_delay_s']}",
                          flush=True)


if __name__ == "__main__":
    main()
