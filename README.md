# Pembagian Kerja Kelompok
## Optimasi Kontrol Sinyal Lalu Lintas Real-Time Berbasis PSO + Shannon Entropy Menggunakan SUMO

Pembagian kerja dirancang agar kelima anggota dapat mengerjakan modul masing-masing secara **paralel tanpa harus menunggu modul anggota lain selesai**. Pada tahap pengembangan awal, setiap anggota dapat menggunakan dummy data (mock data) untuk menguji program masing-masing.

---

## 1. Pembagian Tugas Anggota

### P1 — SUMO Environment & Traffic Simulation

**Tanggung Jawab:**
- Membuat model persimpangan 4 fase menggunakan SUMO.
- Membuat konfigurasi jaringan jalan dan kendaraan.
- Menyiapkan tiga skenario lalu lintas:
  - Balanced Traffic
  - Unbalanced Traffic
  - High-Volume Traffic
- Mengatur demand kendaraan dan traffic flow.
- Memastikan simulasi dapat berjalan dengan baik.
- Menghasilkan data simulasi lalu lintas.

**Output:**
- File konfigurasi SUMO (`.net.xml`, `.rou.xml`, `.sumocfg`).
- Model persimpangan 4 fase.
- Konfigurasi tiga skenario lalu lintas.

### P2 — Python & TraCI Integration

**Tanggung Jawab:**
- Membuat koneksi Python dengan SUMO menggunakan TraCI.
- Membuat fungsi untuk mengambil data lalu lintas secara real-time.
- Mengambil data:
  - Waiting time / delay.
  - Queue length.
  - Total travel time.
  - Vehicle count.
  - Saturation.
- Membuat fungsi untuk membaca kondisi setiap fase.
- Membuat fungsi untuk mengubah durasi lampu hijau.
- Menyiapkan interface komunikasi antara SUMO dan algoritma optimasi.

**Output:**
- Modul Python-TraCI.
- Fungsi ekstraksi data lalu lintas.
- Fungsi kontrol durasi lampu hijau.

**Catatan:** Selama SUMO belum selesai dibuat oleh P1, P2 menggunakan dummy data untuk mengembangkan dan menguji fungsi-fungsinya.

### P3 — Particle Swarm Optimization (PSO)

**Tanggung Jawab:**
- Mengimplementasikan algoritma Particle Swarm Optimization.
- Menentukan representasi partikel berupa vektor durasi lampu hijau setiap fase.
- Mengimplementasikan:
  - Particle position.
  - Particle velocity.
  - Personal best (pbest).
  - Global best (gbest).
- Menentukan parameter PSO seperti inertia weight, c1, c2, dan jumlah partikel.
- Menentukan stopping criteria.
- Membuat algoritma PSO yang dapat menerima objective function berbeda.
- Memastikan PSO dapat digunakan untuk optimasi durasi lampu hijau dengan berbagai objective function.

**Output:**
- Modul algoritma PSO.
- Fungsi optimasi durasi lampu hijau.
- Interface untuk menerima objective function dari P4.

**Catatan:** Selama objective function belum selesai, P3 menggunakan dummy objective function untuk menguji algoritma PSO.

### P4 — Objective Function (Shannon Entropy & Total Travel Time)

**Tanggung Jawab:**
- Mengimplementasikan objective function berbasis Total Travel Time (TTT).
- Mengimplementasikan objective function berbasis Shannon Entropy.
- Membuat perhitungan distribusi delay setiap fase.
- Mengimplementasikan perhitungan Shannon Entropy sebagai ukuran fairness antarfase.
- Menentukan formulasi matematis masing-masing objective function.
- Menentukan batasan dan constraint optimasi.
- Memastikan kedua objective function dapat digunakan oleh algoritma PSO.

**Output:**
- Modul objective function Total Travel Time.
- Modul objective function Shannon Entropy.
- Fungsi perhitungan fairness.
- Formulasi matematis dan constraint optimasi.

**Catatan:** Selama SUMO belum tersedia, P4 menggunakan dummy data untuk menguji kedua objective function.

### P5 — Experimental Design & Performance Evaluation

**Tanggung Jawab:**
- Menyusun desain eksperimen untuk tiga skenario lalu lintas.
- Menentukan konfigurasi baseline Fixed-Time.
- Membuat modul evaluasi performa sistem.
- Mengimplementasikan perhitungan metrik evaluasi:
  - Average Waiting Time.
  - Average Queue Length.
  - Total Travel Time.
  - Waiting-Time Disparity / Fairness.
  - Throughput.
- Membuat sistem perbandingan performa antar-model.
- Menyiapkan format penyimpanan hasil eksperimen.
- Membuat analisis perbandingan hasil setiap objective function.

**Output:**
- Experimental framework.
- Modul evaluasi performa.
- Modul perbandingan hasil eksperimen.
- Format tabel dan dataset hasil pengujian.

**Catatan:** Selama simulasi SUMO belum tersedia, P5 menggunakan dummy dataset atau CSV buatan sendiri untuk mengembangkan kode evaluasi.

---

## 2. Rancangan Model Eksperimen

Terdapat tiga model yang akan dibandingkan:

| Model | Metode | Objective Function |
|---|---|---|
| Model A | PSO | Total Travel Time (TTT) |
| Model B | PSO | Shannon Entropy |
| Model C (Opsional) | PSO | Hybrid TTT + Shannon Entropy |
| Baseline | Fixed-Time | Durasi sinyal tetap |

**Tujuan perbandingan:**
- Mengetahui performa optimasi PSO berbasis TTT dalam meningkatkan efisiensi perjalanan.
- Mengetahui performa optimasi PSO berbasis Shannon Entropy dalam meningkatkan fairness antarfase.
- Mengetahui perbedaan performa kedua objective function pada kondisi lalu lintas yang berbeda.
- Jika memungkinkan, mengevaluasi model hybrid sebagai pengembangan.

---

## 3. Strategi Pengerjaan Paralel

Agar setiap anggota dapat bekerja secara mandiri, pengembangan dilakukan menggunakan dummy data terlebih dahulu.

| Anggota | Pekerjaan Mandiri | Dummy Data yang Digunakan |
|---|---|---|
| P1 | SUMO Environment | Tidak diperlukan |
| P2 | Python-TraCI Integration | Dummy traffic data |
| P3 | PSO Algorithm | Dummy objective function |
| P4 | Objective Function | Dummy delay dan travel time |
| P5 | Experimental Design & Evaluation | Dummy dataset / CSV |

Dengan pendekatan ini, tidak ada anggota yang perlu menunggu anggota lain menyelesaikan pekerjaannya.

---

## 4. Kesepakatan Interface Antar-Modul

Untuk mempermudah proses integrasi, setiap anggota perlu menyepakati format input dan output sejak awal.

### A. Format Data Lalu Lintas (P1 & P2)

Contoh struktur data:

```python
traffic_data = {
    "delay": [10, 15, 20, 12],
    "queue": [5, 8, 12, 6],
    "travel_time": [30, 35, 40, 32],
    "vehicle_count": [100, 120, 90, 110],
    "saturation": 0.65
}
```

### B. Format Algoritma PSO (P3)

PSO harus dapat menerima objective function sebagai parameter.

```python
best_solution = PSO(
    objective_function,
    constraints
)
```

### C. Format Objective Function (P4)

Dua objective function dibuat secara terpisah.

```python
def objective_ttt(traffic_data, green_times):
    # Perhitungan Total Travel Time
    return fitness

def objective_shannon(traffic_data, green_times):
    # Perhitungan Shannon Entropy
    return fitness
```

Kedua fungsi perlu disesuaikan arah optimasinya agar kompatibel dengan PSO, misalnya sama-sama menggunakan pendekatan minimisasi.

### D. Format Evaluasi (P5)

Modul evaluasi menerima hasil simulasi untuk menghitung seluruh metrik performa.

```python
results = evaluate(
    waiting_time,
    queue_length,
    travel_time,
    throughput,
    phase_delays
)
```

---

## 5. Tahapan Pengerjaan

### Tahap 1 — Independent Development

Semua anggota mulai bekerja secara bersamaan menggunakan dummy data.

- P1: Membuat SUMO Environment.
- P2: Mengembangkan Python-TraCI Integration.
- P3: Mengembangkan algoritma PSO.
- P4: Mengembangkan Shannon Entropy dan TTT Objective Function.
- P5: Mengembangkan Experimental Design dan Evaluation Module.

### Tahap 2 — Module Integration

Setelah masing-masing modul memiliki versi awal yang berjalan:

- P1 dan P2 mengintegrasikan SUMO dengan Python-TraCI.
- P3 dan P4 mengintegrasikan algoritma PSO dengan kedua objective function.
- P5 mengintegrasikan modul evaluasi dengan format output simulasi.

### Tahap 3 — Full System Integration

Seluruh modul digabungkan menjadi satu sistem optimasi.

Pengujian dilakukan terhadap:
- PSO + Total Travel Time.
- PSO + Shannon Entropy.
- Fixed-Time Baseline.
- PSO + Hybrid (opsional).

### Tahap 4 — Experiment & Evaluation

Menjalankan seluruh model pada tiga kondisi lalu lintas:
- Balanced Traffic.
- Unbalanced Traffic.
- High-Volume Traffic.

Seluruh model diuji menggunakan kondisi lalu lintas dan konfigurasi eksperimen yang sebanding.

### Tahap 5 — Analysis & Improvement

- Membandingkan hasil eksperimen.
- Menganalisis efisiensi dan fairness.
- Mengidentifikasi kelebihan dan kekurangan setiap objective function.
- Memperbaiki bug dan melakukan pengujian ulang.
- Menarik kesimpulan penelitian.

---

## 6. Ringkasan Pembagian Tugas

| Anggota | Fokus Pekerjaan | Output Utama |
|---|---|---|
| P1 | SUMO Environment | Model dan skenario simulasi |
| P2 | Python & TraCI | Modul integrasi dan ekstraksi data |
| P3 | PSO Algorithm | Modul optimasi |
| P4 | Shannon Entropy & TTT | Dua objective function |
| P5 | Experimental Design & Evaluation | Modul evaluasi dan perbandingan |

**Prinsip utama pembagian kerja:**

Setiap anggota bertanggung jawab mengembangkan dan menguji modul masing-masing secara mandiri menggunakan dummy data terlebih dahulu. Integrasi antar-modul dilakukan setelah setiap modul memiliki versi awal yang dapat berjalan. Dengan demikian, pengerjaan dapat berlangsung secara paralel dan meminimalkan waktu tunggu antaranggota.

---

*Catatan: Dokumentasi dan presentasi tidak termasuk dalam pembagian tugas di atas.*
