import argparse
import json
from pathlib import Path
import shutil
import sys
import traci

TLS_ID = "C"
APPROACH_EDGES = ("N2C", "E2C", "S2C", "W2C")
PHASE_NAMES = ("North", "East", "South", "West")
GREEN_PHASE_INDICES = (0, 2, 4, 6)
YELLOW_DURATION = 3.0
FREE_FLOW_TT = round(286.40 / 13.89, 2)
CONFIG_DIR = Path(__file__).resolve().parent.parent / "sumo" / "configs"

class TraCIController:
    def __init__(self, scenario: str = "balanced", gui: bool = False, tls_id: str = TLS_ID) -> None:
        self.scenario = scenario
        self.gui = gui
        self.tls_id = tls_id

    def __enter__(self) -> "TraCIController":
        self.connect()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def connect(self) -> None:
        binary = "sumo-gui" if self.gui else "sumo"
        exe = shutil.which(binary)
        if exe is None:
            for name in (binary, f"{binary}.exe"):
                candidate = Path(sys.executable).parent / name
                if candidate.exists():
                    exe = str(candidate)
                    break
        if exe is None:
            raise FileNotFoundError(
                f"{binary} tidak ditemukan. Aktifkan venv atau instal eclipse-sumo."
            )
        cfg = CONFIG_DIR / f"{self.scenario}.sumocfg"
        traci.start([exe, "-c", str(cfg), "--no-warnings", "true"])

    def close(self) -> None:
        traci.close()

    def step(self, num_steps: int = 1) -> None:
        for _ in range(num_steps):
            traci.simulationStep()

    def get_waiting_times(self) -> list[float]:
        delays = []
        for edge in APPROACH_EDGES:
            vids = traci.edge.getLastStepVehicleIDs(edge)
            avg_wait = sum(traci.vehicle.getAccumulatedWaitingTime(v) for v in vids) / len(vids) if vids else 0.0
            delays.append(round(avg_wait, 2))
        return delays

    def get_queue_lengths(self) -> list[int]:
        return [traci.edge.getLastStepHaltingNumber(e) for e in APPROACH_EDGES]

    def get_vehicle_counts(self) -> list[int]:
        return [traci.edge.getLastStepVehicleNumber(e) for e in APPROACH_EDGES]

    def get_travel_times(self) -> list[float]:
        return [round(FREE_FLOW_TT + d, 2) for d in self.get_waiting_times()]

    def get_total_travel_time(self) -> float:
        return round(sum(tt * c for tt, c in zip(self.get_travel_times(), self.get_vehicle_counts())), 2)

    def get_saturation(self) -> float:
        greens = self.get_green_durations()
        sats = [
            min(traci.edge.getLastStepVehicleNumber(edge) / (greens[i] * 1.35), 1.0)
            for i, edge in enumerate(APPROACH_EDGES)
        ]
        return round(0.6 * max(sats) + 0.4 * (sum(sats) / 4.0), 4)

    def get_traffic_data(self) -> dict:
        return {
            "delay": self.get_waiting_times(),
            "queue": self.get_queue_lengths(),
            "travel_time": self.get_travel_times(),
            "vehicle_count": self.get_vehicle_counts(),
            "saturation": self.get_saturation(),
        }

    def get_green_durations(self) -> list[float]:
        logic = traci.trafficlight.getAllProgramLogics(self.tls_id)[0]
        return [float(logic.phases[i].duration) for i in GREEN_PHASE_INDICES]

    def get_phase_states(self) -> list[dict]:
        greens = self.get_green_durations()
        traffic = self.get_traffic_data()
        sumo_phase = traci.trafficlight.getPhase(self.tls_id)
        active_logical = sumo_phase // 2
        active_color = "yellow" if sumo_phase % 2 else "green"

        return [
            {
                "phase_index": i,
                "phase_name": PHASE_NAMES[i],
                "approach_edge": APPROACH_EDGES[i],
                "is_active": i == active_logical,
                "signal_color": active_color if i == active_logical else "red",
                "green_duration": greens[i],
                "delay": traffic["delay"][i],
                "queue": traffic["queue"][i],
                "vehicle_count": traffic["vehicle_count"][i],
            }
            for i in range(4)
        ]

    def set_green_durations(self, green_times: list[float]) -> list[float]:
        current_phase = traci.trafficlight.getPhase(self.tls_id)
        remaining = traci.trafficlight.getNextSwitch(self.tls_id) - traci.simulation.getTime()

        logic = traci.trafficlight.getAllProgramLogics(self.tls_id)[0]
        for idx, sumo_idx in enumerate(GREEN_PHASE_INDICES):
            dur = float(green_times[idx])
            logic.phases[sumo_idx].duration = dur
            logic.phases[sumo_idx].minDur = dur
            logic.phases[sumo_idx].maxDur = dur

        logic.currentPhaseIndex = current_phase
        traci.trafficlight.setProgramLogic(self.tls_id, logic)
        traci.trafficlight.setPhase(self.tls_id, current_phase)
        traci.trafficlight.setPhaseDuration(self.tls_id, remaining)
        return [float(g) for g in green_times]

    def run_optimization_loop(self, total_steps: int = 3600, control_interval: int = 132, pso_solver=None, objective_fn=None, constraints: dict | None = None) -> dict:
        history = []
        for _ in range(0, total_steps, control_interval):
            self.step(control_interval)
            traffic_data = self.get_traffic_data()
            greens = self.get_green_durations()

            if pso_solver and objective_fn:
                greens = self.set_green_durations(
                    pso_solver(lambda g: objective_fn(traffic_data, g), constraints)
                )

            history.append(
                {
                    "sim_time": traci.simulation.getTime(),
                    "green_times": greens,
                    "traffic_data": traffic_data,
                    "total_travel_time": self.get_total_travel_time(),
                }
            )

        return {
            "scenario": self.scenario,
            "final_green_times": self.get_green_durations(),
            "final_traffic_data": history[-1]["traffic_data"],
            "history": history,
        }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run P2 Python-TraCI controller.")
    parser.add_argument("--scenario", choices=("balanced", "unbalanced", "high_volume"), default="balanced")
    parser.add_argument("--steps", type=int, default=264)
    parser.add_argument("--interval", type=int, default=132)
    parser.add_argument("--gui", action="store_true")
    args = parser.parse_args()

    with TraCIController(scenario=args.scenario, gui=args.gui) as ctrl:
        result = ctrl.run_optimization_loop(total_steps=args.steps, control_interval=args.interval)
        result["phase_states"] = ctrl.get_phase_states()

    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
