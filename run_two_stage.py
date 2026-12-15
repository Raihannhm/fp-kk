import argparse
import csv
import json
import os
import statistics
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import combinations

import numpy as np
from scipy.stats import friedmanchisquare, rankdata, wilcoxon

from aco import optimize as aco_optimize
from evaluation import evaluate_sumo
from gwo import optimize as gwo_optimize
from objectives import OBJECTIVES
from pso import optimize as pso_optimize
from run_optimization import BASELINES, RESULTS_DIR, SCENARIOS, run

OPT_FNS = {"pso": pso_optimize, "gwo": gwo_optimize, "aco": aco_optimize}
ALGOS = tuple(OPT_FNS)
STAGE2_MODELS = ("fixed", "ttt", "shannon", "hybrid")
STAGE1_SEEDS = range(1, 11)
STAGE2_SEEDS = range(11, 21)
ALPHA = 0.05
SIM_DURATION_S = 3600.0
OUT_DIR = RESULTS_DIR / "two_stage"
METRIC_KEYS = ("avg_delay_s", "avg_waiting_s", "avg_queue_m", "throughput_veh_h",
               "total_travel_time_s", "fairness_entropy", "fairness_jain")
STAGE2_METRICS = (
    ("delay", "avg_delay_s", True),
    ("fairness", "fairness_entropy", False),
    ("throughput", "throughput_veh_h", False),
)

def run_dir_of(scenario, model, optimizer, seed):
    suffix = "" if optimizer == "pso" or model in BASELINES else f"_{optimizer}"
    return RESULTS_DIR / scenario / f"{model}{suffix}_seed{seed}"

def job(scenario, model, optimizer, seed, reuse):
    run_dir = run_dir_of(scenario, model, optimizer, seed)
    summary_path = run_dir / "summary.json"

    summary = None
    if reuse and summary_path.exists():
        summary = json.loads(summary_path.read_text())
    if summary is None or "opt_mean_s" not in summary:
        summary = run(scenario, model, seed, optimizer=optimizer)

    metrics = evaluate_sumo(run_dir / f"{scenario}_tripinfo.xml",
                            run_dir / f"{scenario}_queue.xml", SIM_DURATION_S)
    return {
        "scenario": scenario, "model": model,
        "optimizer": model if model in BASELINES else optimizer, "seed": seed,
        **{k: metrics[k] for k in METRIC_KEYS},
        "opt_mean_s": summary.get("opt_mean_s", 0.0),
    }

def run_jobs(jobs, workers, reuse):
    rows = []
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(job, *j, reuse) for j in jobs]
        for i, fut in enumerate(as_completed(futures), 1):
            r = fut.result()
            rows.append(r)
            print(f"  [{i:>3}/{len(jobs)}] {r['scenario']:<12}{r['model']:<8}{r['optimizer']:<6}"
                  f"seed {r['seed']:>2}  delay {r['avg_delay_s']:>7.2f}", flush=True)
    rows.sort(key=lambda r: (r["scenario"], r["model"], r["optimizer"], r["seed"]))
    return rows

def save_csv(rows, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def save_json(obj, path):
    path.write_text(json.dumps(obj, indent=2), encoding="utf-8")

def paired(rows, key, group, groups, scenarios):
    idx = {(r["scenario"], r["seed"], r[group]): r[key] for r in rows}
    blocks = sorted({(r["scenario"], r["seed"]) for r in rows if r["scenario"] in scenarios})
    return {g: [idx[(sc, sd, g)] for sc, sd in blocks] for g in groups}

def friedman_p(samples):
    vals = list(samples.values())
    if all(v == vals[0] for v in vals):
        return 1.0
    return float(friedmanchisquare(*vals).pvalue)

def wilcoxon_p(a, b):
    if a == b:
        return 1.0
    return float(wilcoxon(a, b, zero_method="zsplit").pvalue)

def holm(pvals):
    adjusted, running = {}, 0.0
    for i, k in enumerate(sorted(pvals, key=pvals.get)):
        running = max(running, min(1.0, pvals[k] * (len(pvals) - i)))
        adjusted[k] = running
    return adjusted

def mean_ranks(samples, lower_is_better):
    groups = list(samples)
    arr = np.array([samples[g] for g in groups], dtype=float).T
    ranks = rankdata(arr if lower_is_better else -arr, axis=1).mean(axis=0)
    return dict(zip(groups, ranks))

def compare(rows, key, group, groups, scenarios, lower_is_better=True):
    s = paired(rows, key, group, groups, scenarios)
    pair_p = holm({f"{a} vs {b}": wilcoxon_p(s[a], s[b]) for a, b in combinations(groups, 2)})
    return {
        "metric": key,
        "n_blocks": len(next(iter(s.values()))),
        "mean": {g: round(statistics.mean(v), 4) for g, v in s.items()},
        "std": {g: round(statistics.stdev(v), 4) for g, v in s.items()},
        "mean_rank": {g: round(r, 3) for g, r in mean_ranks(s, lower_is_better).items()},
        "friedman_p": round(friedman_p(s), 5),
        "pairwise_holm_p": {k: round(v, 5) for k, v in pair_p.items()},
    }

def fmt(c):
    star = "  *signifikan*" if c["friedman_p"] < ALPHA else ""
    lines = [f"  {c['metric']} (n={c['n_blocks']} blok)  Friedman p = {c['friedman_p']}{star}"]
    lines += [f"    {g:<8} mean {c['mean'][g]:>10.4f}  std {c['std'][g]:>8.4f}  rank {c['mean_rank'][g]:.2f}"
              for g in c["mean"]]
    lines += [f"    {k:<20} Wilcoxon-Holm p = {p}{' *' if p < ALPHA else ''}"
              for k, p in c["pairwise_holm_p"].items()]
    return "\n".join(lines)

def timing_benchmark(runs_per_seed=20):
    problems = []
    for sc in SCENARIOS:
        hist = json.loads((run_dir_of(sc, "ttt", "pso", 1) / "summary.json").read_text())["history"]
        problems += [(sc, h["traffic_data"]) for h in hist[:-1]]
    problems = problems[:runs_per_seed * 3]

    rows = []
    for sd in STAGE1_SEEDS:
        shift = sd % len(ALGOS)
        for name in ALGOS[shift:] + ALGOS[:shift]:
            fn = OPT_FNS[name]
            t0 = time.perf_counter()
            for i, (_, td) in enumerate(problems):
                fn(lambda g, td=td: OBJECTIVES["ttt"](td, g), seed=sd * 1000 + i)
            ms = (time.perf_counter() - t0) / len(problems) * 1000
            rows.append({"scenario": "all", "seed": sd, "optimizer": name, "opt_seq_ms": round(ms, 3)})
    return rows

def choose_algorithm(per_scenario, delay, timing):
    if delay["friedman_p"] < ALPHA:
        return min(ALGOS, key=delay["mean_rank"].get)
    if timing["friedman_p"] < ALPHA:
        return min(ALGOS, key=timing["mean_rank"].get)
    stds = {a: statistics.mean(per_scenario[sc]["std"][a] for sc in SCENARIOS) for a in ALGOS}
    return min(stds, key=stds.get)

def stage1(workers, reuse):
    jobs = [(sc, "ttt", a, sd) for sc in SCENARIOS for a in ALGOS for sd in STAGE1_SEEDS]
    rows = run_jobs(jobs, workers, reuse)
    save_csv(rows, OUT_DIR / "stage1_runs.csv")

    per_scenario = {sc: compare(rows, "avg_delay_s", "optimizer", ALGOS, (sc,)) for sc in SCENARIOS}
    pooled_delay = compare(rows, "avg_delay_s", "optimizer", ALGOS, SCENARIOS)

    print("\n  mengukur waktu komputasi secara sekuensial...", flush=True)
    t_rows = timing_benchmark()
    save_csv(t_rows, OUT_DIR / "stage1_timing.csv")
    pooled_time = compare(t_rows, "opt_seq_ms", "optimizer", ALGOS, ("all",))

    chosen = choose_algorithm(per_scenario, pooled_delay, pooled_time)
    save_json({"per_scenario": per_scenario,
               "pooled": {"delay": pooled_delay, "time": pooled_time},
               "chosen": chosen}, OUT_DIR / "stage1_stats.json")
    return chosen

def stage2(optimizer, workers, reuse):
    jobs = [(sc, m, optimizer, sd) for sc in SCENARIOS for m in STAGE2_MODELS for sd in STAGE2_SEEDS]
    rows = run_jobs(jobs, workers, reuse)
    save_csv(rows, OUT_DIR / "stage2_runs.csv")

    report = {"optimizer": optimizer, "per_scenario": {}}
    for sc in SCENARIOS:
        report["per_scenario"][sc] = {
            name: compare(rows, key, "model", STAGE2_MODELS, (sc,), lower)
            for name, key, lower in STAGE2_METRICS
        }
        print(f"[{sc}]")
        for name, _, _ in STAGE2_METRICS:
            print(fmt(report["per_scenario"][sc][name]))
    save_json(report, OUT_DIR / "stage2_stats.json")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=("1", "2", "all"), default="all")
    parser.add_argument("--optimizer", choices=ALGOS, help="paksa algoritma tahap 2")
    parser.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    parser.add_argument("--reuse", action="store_true", help="pakai hasil SUMO yang sudah ada di results/")
    args = parser.parse_args()

    chosen = args.optimizer
    if args.stage in ("1", "all"):
        picked = stage1(args.workers, args.reuse)
        chosen = chosen or picked
    if args.stage in ("2", "all"):
        if chosen is None:
            stats = OUT_DIR / "stage1_stats.json"
            chosen = json.loads(stats.read_text())["chosen"] if stats.exists() else "pso"
        stage2(chosen, args.workers, args.reuse)
    print(f"\nTersimpan di: {OUT_DIR}")

if __name__ == "__main__":
    main()