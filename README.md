# Optimasi Kontrol Sinyal Lalu Lintas Real-Time Berbasis Metaheuristik + Shannon Entropy (SUMO)

Sistem kontrol lampu lalu lintas untuk persimpangan 4 fase (N, E, S, W) yang disimulasikan dengan SUMO.
Setiap interval kontrol (default 132 detik), durasi lampu hijau `g = [g_N, g_E, g_S, g_W]` dioptimasi ulang
lewat TraCI memakai **PSO** (utama) atau **GWO** / **ACO** (pembanding), dengan beberapa pilihan fungsi tujuan.

## Struktur Proyek

| Folder / File | Isi |
|---|---|
| `sumo/` | Jaringan persimpangan (`network/`), rute 3 skenario (`routes/`), konfigurasi (`configs/`), `build_network.py`, `run_simulation.py` |
| `traci_integration/` | Koneksi Python–SUMO: ekstraksi data lalu lintas & kontrol durasi hijau |
| `pso/`, `gwo/`, `aco/` | Algoritma optimasi (PSO, Grey Wolf Optimizer, ACOR untuk domain kontinu) |
| `objectives/` | Fungsi tujuan TTT, Shannon Entropy, Hybrid; model delay HCM; kalibrasi. Lihat [`objectives/FORMULASI.md`](objectives/FORMULASI.md) |
| `evaluation/` | Metrik evaluasi & perbandingan model. Lihat [`evaluation/ANALISIS.md`](evaluation/ANALISIS.md) |
| `run_optimization.py` | Integrasi SUMO + TraCI + optimizer + fungsi tujuan |
| `run_evaluation.py` | Eksperimen dan tabel perbandingan seluruh model |
| `run_two_stage.py` | Eksperimen dua tahap + uji statistik (Friedman, Wilcoxon) |
| `render_animation.py` | Animasi GIF perbandingan Fixed-Time vs model teroptimasi |
| `launcher_gui.py` | Launcher GUI (Tkinter) untuk menjalankan simulasi tanpa mengetik perintah |
| `tests/` | Unit test untuk PSO, GWO, ACO, objective, dan evaluasi |
| `*.ipynb` | Notebook perbandingan PSO vs GWO dan eksperimen dua tahap |

## Model yang Dibandingkan

| Model | Nama (`--model`) | Keterangan |
|---|---|---|
| Baseline | `fixed` | Fixed-Time, 30 dtk/fase (siklus 132 dtk) |
| Baseline | `actuated` | Sinyal actuated bawaan SUMO (`actuated.add.xml`) |
| Model A | `ttt` | Minimasi Total Travel Time |
| Model B | `shannon` | Fairness antarfase berbasis Shannon Entropy |
| Model C | `hybrid` | Kombinasi TTT + Shannon Entropy |

Optimizer (`--optimizer`): `pso` (default), `gwo`, `aco`, atau `all`. Baseline tidak memakai optimizer.

Skenario (`--scenario`), arus kend/jam untuk N/E/S/W:

| Skenario | Arus |
|---|---|
| `balanced` | 400 / 400 / 400 / 400 |
| `unbalanced` | 800 / 200 / 600 / 150 |
| `high_volume` | 850 / 850 / 850 / 850 |

Constraint: `10 ≤ g_i ≤ 60` dan siklus `Σg_i + 12 ≤ 130` detik (detail di `objectives/FORMULASI.md`).

## Instalasi

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install numpy matplotlib     # untuk run_two_stage.py dan render_animation.py
```

SUMO terpasang lewat paket `eclipse-sumo`, jadi tidak perlu instalasi terpisah.

## Cara Menjalankan

```bash
# Launcher GUI
python launcher_gui.py

# Satu skenario + satu model
python run_optimization.py --scenario unbalanced --model ttt --optimizer pso
python run_optimization.py --scenario balanced --model shannon --gui --delay 40

# Semua skenario x semua model, 3 seed
python run_optimization.py --scenario all --model all --seeds 1 2 3

# Evaluasi & perbandingan (hasil di results/runs.csv)
python run_evaluation.py --dummy                  # tanpa SUMO
python run_evaluation.py --seeds 1 2 3
python run_evaluation.py --reuse --seeds 1 2 3    # pakai hasil XML yang sudah ada
python run_evaluation.py --from-csv results/runs.csv

# Eksperimen dua tahap (tahap 1: pilih optimizer terbaik, tahap 2: bandingkan fungsi tujuan)
python run_two_stage.py --stage all --workers 4   # hasil di results/two_stage/

# Animasi GIF
python run_optimization.py --scenario unbalanced --model all --record
python render_animation.py --scenario unbalanced

# Simulasi SUMO murni / bangun ulang jaringan / kalibrasi
python sumo/run_simulation.py --scenario all [--gui]
python sumo/build_network.py
python -m objectives.calibrate

# Test
python -m unittest
```

Opsi umum `run_optimization.py`: `--seeds`, `--steps` (default 3600), `--interval` (default 132),
`--gui`, `--delay` (ms per step di sumo-gui), `--record`.

## Metrik Evaluasi

Average Waiting Time, Average Queue Length, Total Travel Time, Throughput, serta fairness
(Normalized Shannon Entropy, Jain's Index, rasio delay maks/min). Hasil dan analisis ada di
[`evaluation/ANALISIS.md`](evaluation/ANALISIS.md).

## Pembagian Kerja

| Anggota | Fokus | Modul |
|---|---|---|
| P1 | SUMO Environment & skenario | `sumo/` |
| P2 | Integrasi Python–TraCI | `traci_integration/` |
| P3 | Algoritma optimasi | `pso/` (+ `gwo/`, `aco/` sebagai pembanding) |
| P4 | Fungsi tujuan TTT & Shannon Entropy | `objectives/` |
| P5 | Desain eksperimen & evaluasi | `evaluation/`, `run_evaluation.py`, `run_two_stage.py` |
