"""Render animasi GIF perbandingan Fixed-Time vs optimasi dari hasil rekaman simulasi SUMO.

Langkah:
  python run_optimization.py --scenario unbalanced --model all --record
  python render_animation.py --scenario unbalanced            # -> results/unbalanced/animasi_unbalanced.gif
Opsi:  --modes fixed ttt shannon --seed 1 --t-from 100 --t-to 700 --fps 12 --frame-step 1 --dpi 70
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.animation import FuncAnimation, PillowWriter  # noqa: E402

RESULTS_DIR = Path(__file__).resolve().parent / "results"
TITLES = {
    "fixed": "Fixed-Time (30 dtk/fase)",
    "ttt": "PSO - Total Travel Time",
    "shannon": "PSO - Shannon Entropy",
    "hybrid": "PSO - Hybrid",
    "ttt_gwo": "GWO - Total Travel Time",
    "shannon_gwo": "GWO - Shannon Entropy",
    "hybrid_gwo": "GWO - Hybrid",
    "ttt_aco": "ACO - Total Travel Time",
    "shannon_aco": "ACO - Shannon Entropy",
    "hybrid_aco": "ACO - Hybrid",
}
APPROACH = ["N", "E", "S", "W"]
# posisi lampu di garis henti tiap pendekatan (meter dari pusat)
SIGNAL_XY = {"N": (-9, 16), "E": (16, 9), "S": (9, -16), "W": (-16, -9)}
SIG_COLOR = {"G": "#2ecc40", "g": "#2ecc40", "y": "#ffdc00", "r": "#e74c3c"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", default="unbalanced")
    ap.add_argument("--modes", nargs="+", default=["fixed", "ttt", "shannon"])
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--t-from", type=float, default=100)
    ap.add_argument("--t-to", type=float, default=700)
    ap.add_argument("--fps", type=int, default=12)
    ap.add_argument("--frame-step", type=int, default=1, help="ambil tiap n frame rekaman")
    ap.add_argument("--dpi", type=int, default=70)
    args = ap.parse_args()

    out_dir = RESULTS_DIR / args.scenario
    data = {}
    for m in args.modes:
        path = out_dir / f"{m}_seed{args.seed}" / f"{args.scenario}_traj.json"
        if not path.exists():
            raise SystemExit(f"{path} tidak ada. Jalankan run_optimization.py dengan --record dulu.")
        frames = json.loads(path.read_text(encoding="utf-8"))
        data[m] = [f for f in frames if args.t_from <= f["t"] <= args.t_to][:: args.frame_step]
    n = min(len(v) for v in data.values())
    if n == 0:
        raise SystemExit("Tidak ada frame pada rentang waktu yang dipilih.")

    fig, axes = plt.subplots(1, len(args.modes), figsize=(5.2 * len(args.modes), 5.9))
    axes = np.atleast_1d(axes)
    artists = {}
    for ax, m in zip(axes, args.modes):
        ax.set_xlim(-310, 310)
        ax.set_ylim(-310, 310)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.plot([0, 0], [-300, 300], color="#c8ccd0", lw=8, solid_capstyle="butt", zorder=1)
        ax.plot([-300, 300], [0, 0], color="#c8ccd0", lw=8, solid_capstyle="butt", zorder=1)
        ax.add_patch(plt.Rectangle((-14, -14), 28, 28, color="#b0b5ba", zorder=1))
        sc = ax.scatter([], [], c=[], cmap="RdYlGn", vmin=0, vmax=14, s=16, zorder=3, edgecolors="none")
        sig = {
            a: ax.scatter(*SIGNAL_XY[a], s=50, c="#e74c3c", edgecolors="black", linewidths=0.8, zorder=4)
            for a in APPROACH
        }
        for a, (x, y) in SIGNAL_XY.items():
            ax.text(x * 1.9, y * 1.9, a, ha="center", va="center", fontsize=9, color="#555", zorder=4)
        title = ax.set_title(TITLES.get(m, m), fontsize=12, fontweight="bold")
        info = ax.text(0, -305, "", ha="center", va="top", fontsize=9, family="monospace")
        artists[m] = (sc, sig, info, title)
    plt.tight_layout(rect=(0, 0.02, 1, 1))

    def update(i):
        for m in args.modes:
            f = data[m][i]
            sc, sig, info, _ = artists[m]
            v = np.array(f["veh"]).reshape(-1, 3)
            sc.set_offsets(v[:, :2] if len(v) else np.empty((0, 2)))
            sc.set_array(v[:, 2] if len(v) else np.array([]))
            for k, a in enumerate(APPROACH):
                sig[a].set_color(SIG_COLOR.get(f["tls"][3 * k], "#e74c3c"))
            stopped = int((v[:, 2] < 0.5).sum()) if len(v) else 0
            g = "/".join(f"{x:.0f}" for x in f["green"])
            info.set_text(f"t={f['t']:5.0f}s  hijau N/E/S/W={g}\nkendaraan={len(v)}  berhenti={stopped}")
        return []

    anim = FuncAnimation(fig, update, frames=n, blit=False)
    out = out_dir / f"animasi_{args.scenario}.gif"
    anim.save(out, writer=PillowWriter(fps=args.fps), dpi=args.dpi)
    update(n // 2)
    fig.savefig(out_dir / f"animasi_{args.scenario}_frame.png", dpi=110)
    print(f"Selesai: {out}  ({out.stat().st_size / 1e6:.1f} MB, {n} frame)")


if __name__ == "__main__":
    main()
