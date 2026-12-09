# Design doc — Shortest Path Blitz: Fastest Solver Wins

Slug: `u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6` · Pot: **$2** ·
Deadline: **2026-12-12T23:00 UTC** · Peserta: 1739 · GRATIS (entryFeeUsd null, terverifikasi)
Work item kantor: id 14. Target rank: **minimum 10 besar, ujungnya juara 1**.

## Fakta kunci dari RULES.txt (baca tuntas 9 Des 2026, 18:2x WIB)

- `main.py` di root repo, **Python 3.13, stdlib only**, 1 CPU, 1024 MB, repo ≤ 1 MiB.
- **JANGAN baca stdin / tulis stdout.** Tiap run: baca SATU case dari `/input/<id>.in`
  (satu-satunya file di `/input`), tulis jawaban ke `/output/<id>.out`. Program yang
  hanya print ke stdout menulis NOTHING → gugur. (Jebakan #1 di daftar bug RULES.)
- Format input: baris `N M Q`, lalu M baris `u v w` (berarah), lalu Q baris `s t`.
  Jawaban: Q baris, bobot total minimum eksak atau `-1`. `s == t` → `0`.
- Batas hidden: N ≤ 25.000, M ≤ 60.000, Q ≤ 50.000, **reach ≤ 160.000**
  (jumlah node+edge terjangkau dijumlahkan per source berbeda). Bobot 0..10^12,
  total path bisa ~10^16 (> 2^53) → **integer eksak, jangan float**.
- Cap waktu per hidden test: **1,65 dtk** (8 test), 1,2 dtk (edge graphs), 0,6 dtk
  (tanpa edge), wall time termasuk start Python. Reference (heapq Dijkstra per
  source + early stop) di grader: 0,28–0,40 dtk pada 8 test berat, 0,14 dtk edge
  graphs, 0,08 dtk tanpa edge. Jadi kita harus **lebih cepat dari reference**,
  bukan sekadar lolos cap — pemenang = CPU time terkecil (net of null control,
  trimmed mean, playoff 95% confidence).
- Hidden tests (f01–f10): edge graphs kecil (458 sources!), tanpa edge, random
  sparse (2 sources), chain 20.000 node (3 sources, bobot 10^11–10^12), fan-out
  hub 15.000 edge (2 sources), query berulang 50.000 query / 25 pasang (6 sources),
  many ties bobot 0/1/2 (3 sources), road grid (3 sources, reach 157.125),
  many sources 150 graf kecil (291 sources), mixed (3 sources).
- Penilaian: harus lolos SEMUA hidden test; yang lolos diurutkan CPU time.
  Staged heat: 9 tercepat (+ seri) masuk timing heat; sisanya di bawah mereka.

## Pendekatan yang dipertimbangkan

| # | Pendekatan | Trade-off | Putusan |
|---|-----------|-----------|---------|
| 1 | Dijkstra + heapq polos, per query | Sederhana; 50.000 query × Dijkstra = lambat ~1000× | TOLAK (ini baseline yang harus dikalahkan) |
| 2 | Dijkstra + heapq per source berbeda + early stop saat semua target source itu settled (== reference) | Benar + cepat; inilah yang dilakukan reference | BASELINE — harus dikalahkan, bukan target akhir |
| 3 | #2 + grouping query per source + cache jawaban per pasangan (s,t) | Menghilangkan kerja ulang: test "repeated pairs" (25 pasang) dan "many sources" jadi murah; biaya hampir nol | **PAKAI** |
| 4 | Bidirectional Dijkstra per pasangan | Bagus bila sedikit query per source; di sini 2–3 source × 10.000 query → kerja berulang per pasangan, jauh lebih lambat dari #3 | TOLAK |
| 5 | Dial's bucket (bobot integer kecil) | O(C·V + E); tanpa heap log-factor. Menang besar pada test "many ties" (bobot 0/1/2, 35.249 edge, 3 source). Risiko: scan bucket kosong O(jarak maks); hanya aman bila C kecil | **PAKAI bila max_w ≤ 2** (dict-of-deques + pointer maju monoton; total scan ≤ jarak maks ≤ 2·(V−1)) |
| 6 | 0-1 BFS | Kasus khusus Dial C=1; tercakup #5 | tercakup #5 |
| 7 | CSR adjacency (flat `to[]`, `w[]`, `start[]`) + parse `map(int, data.split())` | Inner loop tanpa tuple-unpack per edge; tanpa 25.000 objek list adjacency; parse C-speed | **PAKAI** |
| 8 | A* / heuristic | Tanpa heuristic admissible yang bagus untuk graf umum (tidak ada koordinat) → h=0 = Dijkstra; tidak ada gain | TOLAK |
| 9 | Precompute all-pairs / Floyd / Johnson | N=25.000 → mustahil; reach kecil, per-source adalah jawabannya | TOLAK |
| 10 | `array('q')` / numpy | numpy bukan stdlib (dilarang); `array` indexing lebih lambat dari list | TOLAK |
| 11 | Dist array per source `[INF]*N` | Alokasi O(N) per source; test "many sources" 291 source × 17.973 node ≈ 5,2 jt assignment | Ganti: **satu dist list + touched-list reset** (reset hanya node yang tersentuh) |
| 12 | Dedup parallel edges (simpan min per (u,v)) | Satu pass dict atas 60.000 edge; menghemat relax tapi biaya build; fan-out/chain tidak diuntungkan | TOLAK v1; ukur dulu, masukkan hanya bila angka membuktikan |

## Yang dipilih (v3 — revisi pasca-review; lihat § Temuan ukur)

1. Parse: baca `/input/<id>.in` sekaligus (`read()`), `map(int, data.split())`.
   Bangun CSR sekali: hitung out-degree → prefix sum → isi `to[]`, `w[]`.
   Simpan juga `max_w` selama build (untuk switch Dial).
2. Query: kelompokkan per source (`dict s → daftar (t, idx)`); jawab `s == t` = 0
   langsung tanpa search; cache `(s,t)` untuk query berulang.
3. Per source, pilih search: Dial bila max_w ≤ 2; circular Dial bila
   2 < max_w ≤ 64 (kasus ties hidden punya shortcut ≤64; ada budget scan +
   fallback heap); bucket-heap bila source itu sendiri hub (out-degree ≥ 1000);
   selain itu Dijkstra heapq + early stop. Dist fresh per source bila
   #source×N ≤ 500.000, else dist tunggal + touched reset.
4. Output: `'\n'.join` sekali, tulis ke `/output/<id>.out` (buat dir bila perlu).
   Fallback: bila `/input` tidak ada/kosong (tes lokal via pipe), baca stdin,
   tulis stdout — tidak pernah terpicu di grading.
5. Kasus khusus M == 0: tanpa Dijkstra — jawaban 0 bila s==t else −1.
6. **GC dimatikan selama run** (`gc.disable()` di `main()`; lihat § "Temuan ukur"
   di bawah — menghemat ~18 ms di practice, program short-lived tanpa
   reference cycle, memory jauh di bawah 1024 MB).

## Temuan ukur (semua A/B interleaved, median, VM ini, Python 3.12)

Baseline = `reference.py`: Dijkstra heapq lurus per source + early stop
(== reference yang dideskripsikan RULES.txt). Angka final v3 (31 repetisi,
urutan dibalik tiap ronde, GC dimatikan di main seperti produksi):

| kasus | ref (s) | main (s) | speedup | IQR main |
|---|---|---|---|---|
| p1-practice | 0,098 | 0,086 | 1,14× | 0,083–0,094 |
| random-sparse | 0,051 | 0,040 | 1,29× | 0,038–0,041 |
| chain | 0,092 | 0,079 | 1,17× | 0,076–0,087 |
| fan-out | 0,114 | 0,074 | 1,54× | 0,068–0,077 |
| ties 0/1/2 + 8 shortcut ≤64 | 0,106 | 0,067 | 1,59× | 0,063–0,069 |
| repeated-pairs | 0,196 | 0,164 | 1,19× | 0,159–0,172 |
| many-sources | 0,085 | 0,059 | 1,42× | 0,058–0,067 |
| grid | 0,085 | 0,079 | 1,08× | 0,076–0,084 |
| disconnected | 0,007 | 0,006 | 1,33× | 0,005–0,006 |
| no-edges | 0,002 | 0,000 | 7,17× | 0,000–0,000 |
| **TOTAL** | **0,864** | **0,703** | **1,23×** | |
| TOTAL tanpa dial-abort (stress case) | 0,836 | 0,654 | 1,28× | |

- Dial vs heapq (ties, Dijkstra-only): 0,030 vs 0,050 s → **1,68×**.
  Circular Dial (max_w ≤ 64) == dict Dial (0,041 vs 0,041 dtk) pada ties
  terkoreksi, keduanya < heapq (0,066 dtk).
- Bucket-heap vs heapq (fan-out, Dijkstra-only): 0,069 vs 0,109 s → **1,58×**;
  tapi KALAH di p1 (0,65×), random-sparse (0,57×), repeated-pairs (0,75×),
  many-sources (0,67×) → dipakai HANYA bila source itu sendiri hub
  (out-degree ≥ 1000). Gate global v2 terbukti merugikan p1 (hub node 7553
  degree 2500 bukan source; source p1 ber-degree 1/2/5) — p1 1,00× → 1,14×
  setelah gate dijadikan per-source.
- Fresh `[INF]*N` per source vs touched-reset: menang chain 1,53×, p1 1,09×;
  KALAH many-sources 0,75× → fresh bila `#source × N ≤ 500.000`, else touched.
- `gc.disable()`: p1 0,124 → 0,106 s; random-sparse 0,049 → 0,039 s.
  Akar: ~200 ribu objek short-lived (parse+CSR+dict) memicu koleksi gen0
  di tengah search. Aman: tanpa reference cycle, proses langsung exit.
- CSR menang vs adj list-of-tuples: p1 0,059 vs 0,070 s; chain 0,059 vs 0,072 s.
- DITOLAK (diukur, tanpa gain): `is_tgt` bytearray (0,058 vs 0,059),
  bound `tget = targets.get` (0,059 vs 0,059), islice flat-tuples,
  bidirectional Dijkstra (alasan di tabel § pendekatan), A* (tanpa heuristic).
- CATATAN JUJUR (review): target ≥2× di § Constraints TIDAK tercapai
  (total 1,23×; p1 1,14×). Entri mengalahkan reference di semua bentuk hidden
  test, tapi keunggulan 1,1–1,6× mungkin belum cukup untuk 9 besar staged
  heat. Ide improvement round 2 (belum diukur): dedup parallel edge,
  inner-loop lebih cepat. Kasus `dial-abort` (rantai bobot-64, jarak settle
  ~1,6 jt > budget scan 200 ribu) 0,55× — benar tapi lambat; bentuk ini tidak
  ada di hidden test (chain hidden berbobot 10^11, jadi Dial tidak menyala).
- Harness subprocess (termasuk start interpreter ~30 ms): semua kasus besar
  OK vs referensi kit; 4 contoh publik OK. Kasus kecil (edge-cases,
  disconnected, no-edges) didominasi startup → selisih ±2–5 ms = noise,
  tidak relevan untuk cpu_us (null control mengurangi startup).
- Detail lengkap tiap run: `RUN-LOG.md`.

## Constraints (constraint-driven §4.11 #3)

- FLOOR: tanpa stub/TODO; tanpa secret di source; tanpa float untuk jarak;
  tanpa baca stdin sebagai jalur utama; tanpa supresi checker.
- DIMENSI BERNOMOR (perintah ukur):
  - `python3 test_solver.py` (harness lokal): kebenaran 100% pada SEMUA kasus
    (acak besar + tepi) vs referensi independen.
  - Waktu vs baseline reference (Dijkstra heapq per source + early stop,
    implementasi lurus) pada kasus yang sama: **target ≥ 2× lebih cepat**
    pada practice test p1 + sintetis besar; tidak boleh lebih lambat di kasus
    mana pun.
  - Kit check: `grade-local` (atau simulasi /input→/output manual bila docker
    tidak ada) 0 failed pada 4 contoh publik.
  - Ukuran repo ≤ 1 MiB; `main.py` stdlib only; deterministik (dua run = jawaban sama).

## Budget

- Practice p1 (13.003 node, 27.207 edge, 10.000 query, 3 source): reference
  lokal ~X dtk (diukur di harness) → target < X/2. Cap contoh 1,6 dtk.
- Hidden test terberat (road grid, reach 157.125): cap 1,65 dtk di grader
  (grader ~5–8× lebih lambat dari laptop M4; VM ini juga lebih lambat dari
  M4) → target lokal: p1 + sintetis setara grid ≤ ~0,25 dtk di VM ini.

## Rencana build (langkah cek)

1. Harness `test_solver.py` + `reference.py` + generator kasus (acak besar,
   chain, fan-out, ties 0/1/2, tak terhubung, bobot 0, s==t, query berulang,
   many sources, parallel edge, self-loop) → jalankan, lihat GAGAL (main.py belum ada).
2. `main.py` v1 (heapq + grouping + cache + CSR + touched reset + M==0 shortcut).
3. Ukur vs reference per kasus; satu perubahan per pengukuran; catat before/after.
4. Tambah Dial (max_w ≤ 2); ukur khusus pada kasus ties; simpan hanya bila lebih cepat.
5. Uji contoh publik (ex1/ex2/ex3/p1) vs reference output; grade-local bila docker ada.
6. Review subagent segar (design doc + diff) → perbaiki Critical/Important.
7. Update kantor work 14 (kit → bangun → check → siap) + notes skor/timing.
