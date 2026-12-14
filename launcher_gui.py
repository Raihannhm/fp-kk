"""Launcher GUI: pilih skenario, algoritma, dan fungsi tujuan, lalu jalankan simulasi.

    python launcher_gui.py"""

import subprocess
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent

SCENARIOS = {
    "Balanced": "balanced",
    "Unbalanced": "unbalanced",
    "High volume": "high_volume",
}
OPTIMIZERS = {
    "PSO": "pso",
    "GWO": "gwo",
    "ACO": "aco",
}
# nama tampilan -> (nama --model, butuh optimizer?)
MODELS = {
    "Fixed time (baseline)": ("fixed", False),
    "Actuated (baseline)": ("actuated", False),
    "TTT (Total Travel Time)": ("ttt", True),
    "Shannon Entropy": ("shannon", True),
    "Hybrid (TTT + Entropy)": ("hybrid", True),
}


def build_command(scenario, optimizer, model_label, gui=True, delay=40,
                  steps=3600, interval=132, seed=1, record=False):
    """Susun argumen untuk run_optimization.py dari pilihan di launcher."""
    model, needs_optimizer = MODELS[model_label]
    cmd = [
        sys.executable, "-u", str(ROOT / "run_optimization.py"),
        "--scenario", SCENARIOS[scenario],
        "--model", model,
        "--seeds", str(seed),
        "--steps", str(steps),
        "--interval", str(interval),
    ]
    if needs_optimizer:
        cmd += ["--optimizer", OPTIMIZERS[optimizer]]
    if gui:
        cmd += ["--gui", "--delay", str(delay)]
    if record:
        cmd.append("--record")
    return cmd


def main():
    import tkinter as tk
    from tkinter import ttk

    root = tk.Tk()
    root.title("Optimasi Lampu Lalu Lintas - Launcher")
    root.geometry("760x560")

    frm = ttk.Frame(root, padding=12)
    frm.pack(fill="both", expand=True)

    scenario = tk.StringVar(value="Unbalanced")
    optimizer = tk.StringVar(value="PSO")
    model = tk.StringVar(value="TTT (Total Travel Time)")
    show_gui = tk.BooleanVar(value=True)
    record = tk.BooleanVar(value=False)
    delay = tk.IntVar(value=40)
    steps = tk.IntVar(value=3600)
    seed = tk.IntVar(value=1)

    def group(title, var, options, column):
        box = ttk.LabelFrame(frm, text=title, padding=8)
        box.grid(row=0, column=column, sticky="nsew", padx=4, pady=4)
        buttons = []
        for label in options:
            b = ttk.Radiobutton(box, text=label, value=label, variable=var)
            b.pack(anchor="w", pady=2)
            buttons.append(b)
        return buttons

    group("Skenario", scenario, SCENARIOS, 0)
    opt_buttons = group("Algoritma", optimizer, OPTIMIZERS, 1)
    group("Fungsi tujuan", model, MODELS, 2)
    for c in range(3):
        frm.columnconfigure(c, weight=1)

    def refresh_optimizer_state(*_):
        # Fixed dan Actuated tidak memakai optimizer
        state = "normal" if MODELS[model.get()][1] else "disabled"
        for b in opt_buttons:
            b.configure(state=state)

    model.trace_add("write", refresh_optimizer_state)
    refresh_optimizer_state()

    opts = ttk.LabelFrame(frm, text="Opsi", padding=8)
    opts.grid(row=1, column=0, columnspan=3, sticky="ew", padx=4, pady=4)
    ttk.Checkbutton(opts, text="Tampilkan SUMO-GUI", variable=show_gui).grid(row=0, column=0, sticky="w")
    ttk.Checkbutton(opts, text="Rekam untuk animasi GIF", variable=record).grid(row=0, column=1, sticky="w", padx=16)
    ttk.Label(opts, text="Jeda per step (ms):").grid(row=1, column=0, sticky="w", pady=(6, 0))
    ttk.Spinbox(opts, from_=0, to=500, increment=10, textvariable=delay, width=6).grid(row=1, column=1, sticky="w", padx=16, pady=(6, 0))
    ttk.Label(opts, text="Durasi (detik simulasi):").grid(row=1, column=2, sticky="w", pady=(6, 0))
    ttk.Spinbox(opts, from_=132, to=7200, increment=132, textvariable=steps, width=7).grid(row=1, column=3, sticky="w", padx=8, pady=(6, 0))
    ttk.Label(opts, text="Seed:").grid(row=1, column=4, sticky="w", pady=(6, 0), padx=(16, 0))
    ttk.Spinbox(opts, from_=1, to=99, textvariable=seed, width=4).grid(row=1, column=5, sticky="w", padx=8, pady=(6, 0))

    log = tk.Text(frm, height=14, wrap="none", state="disabled", font=("Consolas", 9))
    log.grid(row=3, column=0, columnspan=3, sticky="nsew", padx=4, pady=4)
    frm.rowconfigure(3, weight=1)

    def write(text):
        log.configure(state="normal")
        log.insert("end", text)
        log.see("end")
        log.configure(state="disabled")

    state = {"proc": None}

    def worker(cmd):
        try:
            proc = subprocess.Popen(
                cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                text=True, encoding="utf-8", errors="replace",
            )
            state["proc"] = proc
            for line in proc.stdout:
                root.after(0, write, line)
            code = proc.wait()
            root.after(0, write, f"\n[selesai, kode keluar {code}]\n")
        except Exception as exc:
            root.after(0, write, f"\n[gagal menjalankan: {exc}]\n")
        finally:
            state["proc"] = None
            root.after(0, lambda: (start_btn.configure(state="normal"), stop_btn.configure(state="disabled")))

    def start():
        if state["proc"] is not None:
            return
        cmd = build_command(
            scenario.get(), optimizer.get(), model.get(),
            gui=show_gui.get(), delay=delay.get(), steps=steps.get(),
            seed=seed.get(), record=record.get(),
        )
        write("\n$ " + " ".join(cmd) + "\n")
        start_btn.configure(state="disabled")
        stop_btn.configure(state="normal")
        threading.Thread(target=worker, args=(cmd,), daemon=True).start()

    def stop():
        proc = state["proc"]
        if proc is not None:
            proc.terminate()
            write("\n[dihentikan oleh pengguna]\n")

    buttons = ttk.Frame(frm)
    buttons.grid(row=2, column=0, columnspan=3, pady=6)
    start_btn = ttk.Button(buttons, text="Jalankan", command=start)
    start_btn.pack(side="left", padx=6)
    stop_btn = ttk.Button(buttons, text="Berhenti", command=stop, state="disabled")
    stop_btn.pack(side="left", padx=6)

    def on_close():
        stop()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
