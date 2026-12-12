"""P5 — Menjalankan eksperimen & evaluasi perbandingan model.

    python run_evaluation.py --dummy
    python run_evaluation.py --scenario all --model all --seeds 1 2 3
    python run_evaluation.py --reuse --seeds 1 2 3
    python run_evaluation.py --from-csv results/runs.csv
"""

import argparse
from pathlib import Path

from evaluation import MODELS, SCENARIOS, compare_models, dummy_dataset, evaluate_sumo, load_csv, save_csv
from run_optimization import RESULTS_DIR, run as run_sumo


def main() -> None:
    parser = argparse.ArgumentParser(description="P5 — Evaluasi performa dan perbandingan model.")
    parser.add_argument("--scenario", choices=(*SCENARIOS, "all"), default="all")
    parser.add_argument("--model", choices=(*MODELS, "all"), default="all")
    parser.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--steps", type=int, default=3600)
    parser.add_argument("--interval", type=int, default=132)
    parser.add_argument("--dummy", action="store_true", help="pakai dummy dataset tanpa SUMO")
    parser.add_argument("--reuse", action="store_true", help="pakai XML di results/ jika sudah ada")
    parser.add_argument("--from-csv", type=Path, default=None, help="muat hasil dari file CSV")
    args = parser.parse_args()

    scenarios = tuple(SCENARIOS) if args.scenario == "all" else (args.scenario,)
    models = MODELS if args.model == "all" else (args.model,)

    if args.from_csv:
        rows = [r for r in load_csv(args.from_csv) if r["scenario"] in scenarios and r["model"] in models]
    elif args.dummy:
        rows = [r for r in dummy_dataset(args.seeds) if r["scenario"] in scenarios and r["model"] in models]
    else:
        rows = []
        for sc in scenarios:
            for m in models:
                for seed in args.seeds:
                    run_dir = RESULTS_DIR / sc / f"{m}_seed{seed}"
                    tripinfo = run_dir / f"{sc}_tripinfo.xml"
                    if not (args.reuse and tripinfo.exists()):
                        run_sumo(sc, m, seed, args.steps, args.interval)
                    metrics = evaluate_sumo(tripinfo, run_dir / f"{sc}_queue.xml", float(args.steps))
                    rows.append({"scenario": sc, "model": m, "seed": seed, **metrics})

    out_csv = RESULTS_DIR / ("dummy_runs.csv" if args.dummy else "runs.csv")
    save_csv(rows, out_csv)
    summary = compare_models(rows)

    print(f"{'scenario':<12}{'model':<9}{'thruput':>9}{'wait(s)':>9}{'delay(s)':>9}"
          f"{'queue(m)':>9}{'TTT(vh)':>9}{'entropy':>9}{'jain':>8}{'max/min':>9}{'Δwait%':>9}{'ΔTTT%':>8}")
    for r in summary:
        print(f"{r['scenario']:<12}{r['model']:<9}{r['throughput_veh_h']:>9.1f}"
              f"{r['avg_waiting_s']:>9.2f}{r['avg_delay_s']:>9.2f}{r['avg_queue_m']:>9.2f}"
              f"{r['total_travel_time_s'] / 3600:>9.2f}{r['fairness_entropy']:>9.4f}"
              f"{r['fairness_jain']:>8.4f}{r['disparity_ratio']:>9.2f}"
              f"{r['wait_gain_pct']:>+8.2f}%{r['ttt_gain_pct']:>+7.2f}%")
    print(f"\nTersimpan di: {out_csv}")


if __name__ == "__main__":
    main()
