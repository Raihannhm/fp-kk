# P5 — Desain Eksperimen & Evaluasi Performa

## Cara pakai

```bash
python -m unittest                              # test P3 + P4 + P5
python run_evaluation.py --dummy                # uji tanpa SUMO (dummy CSV)
python run_evaluation.py --seeds 1 2 3          # jalankan SUMO penuh & simpan results/runs.csv
python run_evaluation.py --from-csv results/runs.csv
```

## Desain eksperimen

- **3 skenario** (3.600 s, interval kontrol 132 s, 3 seed berpasangan `1, 2, 3`):
  - `balanced`: `400 / 400 / 400 / 400` kend/jam (total 1.600).
  - `unbalanced`: `800 / 200 / 600 / 150` kend/jam (total 1.750).
  - `high_volume`: `850 / 850 / 850 / 850` kend/jam (total 3.400, jenuh).
- **4 model**: `fixed` (baseline `30/30/30/30 s`, siklus 132 s), `ttt` (Model A), `shannon` (Model B), `hybrid` (Model C).
- **5 metrik evaluasi** (`evaluate(waiting_time, queue_length, travel_time, throughput, phase_delays)`):
  Average Waiting Time (`s`), Average Queue Length (`m`), Total Travel Time (`kend-jam`), Throughput (`kend/jam`), serta Fairness/Disparity (Normalized Shannon Entropy, Jain's Index, dan rasio delay `maks/min`).

## Hasil SUMO (rata-rata 3 seed)

| Skenario | Model | Throughput | Wait (s) | Delay (s) | Queue (m) | TTT (kend-jam) | Jain | Maks/Min | ΔWait | ΔTTT |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `balanced` | `fixed` | 1597,3 | 39,67 | 47,50 | 27,35 | 41,37 | 1,0000 | 1,02 | 0,0% | 0,0% |
| `balanced` | `ttt` | 1600,0 | 17,57 | 24,92 | 11,35 | 31,34 | 0,9993 | 1,06 | +55,7% | +24,3% |
| `balanced` | `shannon` | 1600,0 | 16,85 | 24,13 | 10,79 | 30,99 | 0,9997 | 1,04 | +57,5% | +25,1% |
| `balanced` | `hybrid` | 1600,0 | 17,48 | 24,83 | 11,27 | 31,30 | 0,9997 | 1,04 | +55,9% | +24,4% |
| `unbalanced` | `fixed` | 1654,7 | 84,85 | 137,12 | 78,88 | 87,80 | 0,5611 | 5,34 | 0,0% | 0,0% |
| `unbalanced` | `ttt` | 1750,0 | 21,76 | 29,62 | 16,47 | 36,56 | 0,9709 | 1,50 | +74,4% | +58,4% |
| `unbalanced` | `shannon` | 1750,0 | 21,32 | 29,27 | 16,20 | 36,39 | 0,9931 | 1,21 | +74,9% | +58,6% |
| `unbalanced` | `hybrid` | 1750,0 | 21,42 | 29,26 | 16,18 | 36,39 | 0,9896 | 1,27 | +74,8% | +58,6% |
| `high_volume` | `fixed` | 2928,3 | 139,50 | 298,28 | 270,07 | 320,31 | 0,9987 | 1,10 | 0,0% | 0,0% |
| `high_volume` | `ttt` | 2917,0 | 139,62 | 299,41 | 270,05 | 321,22 | 0,9977 | 1,13 | -0,1% | -0,3% |
| `high_volume` | `shannon` | 2917,7 | 139,19 | 298,38 | 268,84 | 320,29 | 0,9973 | 1,13 | +0,2% | 0,0% |
| `high_volume` | `hybrid` | 2924,0 | 138,80 | 298,04 | 269,67 | 320,05 | 0,9975 | 1,14 | +0,5% | +0,1% |

## Analisis singkat

- **`balanced`**: Seluruh model PSO memangkas siklus dari 132 s ke ~56 s sehingga waktu tunggu turun ~56–58% dan antrean turun ~59–61% tanpa mengorbankan fairness.
- **`unbalanced`**: Perbedaan antar-objective paling jelas di sini — `ttt` menekan delay lengan padat Utara (`26,8 s`) tapi mengorbankan Timur/Barat (`37–40 s`, rasio `1,50`), sedangkan `shannon` meratakan delay keempat lengan (`28–33 s`, rasio **`1,21`**, Jain **`0,9931`**), dan `hybrid` menyeimbangkan keduanya (`1,27`, antrean terendah `16,18 m`).
- **`high_volume`**: Karena arus jenuh dan simetris di semua lengan, semua model PSO konvergen ke siklus maksimum (~29 s/fase) sehingga hasilnya setara dengan `fixed` (`30 s/fase`).
