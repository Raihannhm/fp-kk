# P3 & P4 — Formulasi, Constraint, dan Cara Pakai

## Cara menjalankan

```bash
pip install -r requirements.txt
python -m unittest                                        # test P3 + P4
python run_optimization.py --scenario unbalanced --model ttt
python run_optimization.py --scenario all --model all --seeds 1 2 3
python -m objectives.calibrate                            # ulang jika jaringan berubah
```

Model: `fixed` (baseline P1), `ttt` (A), `shannon` (B), `hybrid` (C). Hasil per run ada di `results/`.

## Variabel keputusan dan constraint

Partikel = `g = [g_N, g_E, g_S, g_W]` (detik).

| Constraint | Nilai |
|---|---|
| Hijau per fase | `10 ≤ g_i ≤ 60` |
| Panjang siklus | `C = Σg_i + 12 ≤ 130` (12 s = 4 × 3 s kuning, sesuai `intersection.tll.xml`) |

Pelanggaran diperbaiki (*repair*), bukan dipenalti: di-clamp ke batas, lalu kelebihan siklus dipotong
sebanding `g_i − 10`. Solusi akhir dibulatkan ke detik.

## PSO (P3)

30 partikel, maks 100 iterasi, `w` 0,9 → 0,4, `c1 = c2 = 1,5`, `v_max` 20% rentang.
Berhenti lebih awal jika gbest tidak membaik 25 iterasi. Rencana yang sedang berjalan dijadikan satu partikel awal.

## Optimizer pembanding: GWO dan ACO

Pilih lewat `--optimizer pso|gwo|aco|all`. Ketiganya memakai constraint, *repair*, pembulatan, objective function,
dan rencana awal yang sama, dengan 30 individu dan maks 100 iterasi.

**ACO** (`aco/`) memakai ACOR, ACO untuk domain kontinu (Socha & Dorigo, 2008, *EJOR* 185(3)):

- Feromon = arsip 30 solusi terbaik, diberi bobot menurut peringkat: `w_l ∝ exp(−(l−1)² / (2·q²·k²))`, `q = 0,1`.
- Tiap semut memilih satu solusi panduan sesuai bobot, lalu tiap durasi hijau diambil dari distribusi Gaussian
  di sekitar panduan dengan `σ = ξ · Σ|s_e − s_panduan| / (k − 1)`, `ξ = 0,85`.
- 30 semut baru digabung ke arsip, lalu 30 terbaik disimpan (yang terburuk "menguap").

Berhenti lebih awal jika solusi terbaik tidak membaik 25 iterasi.

## Model delay

Delay per lajur memakai HCM control delay, `d = d1 + d2`:

```
r  = (g − lost) / C            c = s · r            X = q / c
d1 = 0,5·C·(1 − r)² / (1 − min(1, X)·r)
d2 = 900·T·[(X − 1) + √((X − 1)² + 8·k·I·X / (c·T))]      T = 0,25 jam, k = 0,5, I = 1
```

| Lajur | Saturation flow `s` (kend/jam) | `lost` (s) |
|---|---|---|
| Belok kanan | 1508 | 0,66 |
| Lurus | 1964 | 1,86 |
| Belok kiri | 1832 | 1,32 |

Delay fase `d_i` = rata-rata delay lajurnya, dibobot arus.

**Arus `q`** diukur oleh `DemandAwareController`: tiap kendaraan dihitung saat pertama kali ingin masuk
(termasuk yang tertahan karena lengan penuh), dirata-rata 300 detik terakhir. Data `vehicle_count` dari
`TraCIController` adalah potret sesaat yang bergantung pada fase yang sedang hijau, jadi tidak dipakai sebagai arus.
Jika `PSO` dipasang langsung pada `TraCIController`, arus hanya diperkirakan kasar dari `vehicle_count`.

## Objective function (P4), semua diminimalkan

```
D   = Σ q_i·d_i / Σ q_i
k_i = d_i / Σ d_j            H = −Σ k_i·ln k_i          (maks ln 4)

Model A  TTT      f = Σ q_i·(t_ff + d_i) / 3600          t_ff = 20,62 s
Model B  Shannon  f = ln 4 − H + 3·10⁻⁴ · D
Model C  Hybrid   f = −H / D^α(x)
                  α(x) = 0,3 + 1,2 / (1 + e^(−10(x − 0,7)))
                  x = maks arus/kapasitas antar lajur pada rencana yang sedang berjalan
```

Suku `3·10⁻⁴·D` pada model B diperlukan karena entropy saja punya banyak solusi seri
(delay sama rata tapi semuanya besar).

## Hasil uji awal (rata-rata 3 seed, 3600 s)

Delay = `timeLoss + departDelay` semua kendaraan (detik). Rasio = delay lengan terburuk / terbaik.

| Skenario | Fixed | TTT | Shannon | Hybrid |
|---|---|---|---|---|
| balanced — delay | 47,5 | 24,9 | 24,1 | 24,8 |
| unbalanced — delay | 137,1 | 29,6 | 29,3 | 29,3 |
| unbalanced — rasio maks/min | 5,3 | 1,50 | 1,21 | 1,27 |
| high_volume — delay | 298,3 | 299,4 | 298,4 | 298,0 |

Ini uji awal untuk memastikan modul bekerja, bukan evaluasi final (bagian P5).

## Catatan untuk tim

- **Model A, B, C hampir tidak berbeda pada delay.** Di skenario sekarang, meminimalkan delay sudah hampir
  menyamakan delay antar fase. Perbedaan baru terlihat di rasio maks/min pada `unbalanced`.
- **Entropy ternormalisasi kurang peka** (semua model PSO ≥ 0,98). P5 sebaiknya melaporkan juga rasio maks/min
  atau Jain's Index.
- **`high_volume` tidak bisa membedakan metode.** Demand-nya simetris dan melebihi kapasitas, sehingga
  30/30/30/30 sudah mendekati optimal. Pertimbangkan demand yang tidak simetris (P1).
- **Baseline 30 s per fase tergolong lemah** untuk `balanced` (siklus 132 s). Sebagian besar perbaikan berasal dari
  siklus yang lebih pendek. P5 sebaiknya mempertimbangkan baseline Webster.
