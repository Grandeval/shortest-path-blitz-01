# Run log — Shortest Path Blitz build v3 (9 Des 2026, ~18:45 WIB)

## Kit scorer (house scorer, program/scorer/main.ts, dijalankan langsung)

- `{"passed":1,"score":100,"tests_passed":4,"tests_total":4}` — 4/4 contoh publik lolos.
- Docker tidak tersedia di VM ini → `grade-local --driver docker` tidak bisa
  jalan; sebagai gantinya scorer house dijalankan langsung di atas output
  `main.py` (protokol /input → /output yang sama dengan grading).

## Harness lokal (python3 test_solver.py --runs 3, subprocess incl. start interpreter)

Kebenaran 100% pada 11 kasus sintetis + 4 contoh kit (vs reference.py):

| kasus | ref (s) | main (s) | speedup | verdict |
|---|---|---|---|---|
| random-sparse | 0,085 | 0,075 | 1,13× | OK |
| chain | 0,113 | 0,110 | 1,03× | OK |
| fanout | 0,146 | 0,125 | 1,17× | OK |
| ties-012 (+8 shortcut ≤64) | 0,154 | 0,106 | 1,45× | OK |
| repeated-pairs | 0,237 | 0,212 | 1,12× | OK |
| many-sources | 0,116 | 0,096 | 1,20× | OK |
| disconnected | 0,040 | 0,040 | 0,99× | OK (noise startup) |
| edge-cases | 0,030 | 0,032 | 0,93× | OK (noise startup) |
| no-edges | 0,032 | 0,033 | 0,98× | OK (noise startup) |
| grid | 0,118 | 0,114 | 1,03× | OK |
| dial-abort (stress fallback) | 0,063 | 0,089 | 0,70× | OK (benar; kasus patologis, bukan bentuk hidden test) |
| kit ex1/ex2/ex3/p1 | — | 0,033–0,151 | — | OK semua |

Kasus kecil (0,03 dtk) didominasi start interpreter ~30 ms → selisih ±2–5 ms
adalah noise, tidak relevan untuk cpu_us (null control mengurangi startup).

## A/B final in-process (31 repetisi, urutan dibalik tiap ronde, median + IQR)

| kasus | ref (s) | main (s) | speedup | IQR main |
|---|---|---|---|---|
| p1-practice | 0,098 | 0,086 | 1,14× | 0,083–0,094 |
| random-sparse | 0,051 | 0,040 | 1,29× | 0,038–0,041 |
| chain | 0,092 | 0,079 | 1,17× | 0,076–0,087 |
| fanout | 0,114 | 0,074 | 1,54× | 0,068–0,077 |
| ties-012 | 0,106 | 0,067 | 1,59× | 0,063–0,069 |
| repeated-pairs | 0,196 | 0,164 | 1,19× | 0,159–0,172 |
| many-sources | 0,085 | 0,059 | 1,42× | 0,058–0,067 |
| disconnected | 0,007 | 0,006 | 1,33× | 0,005–0,006 |
| edge-cases | 0,000 | 0,000 | 0,87× | 0,000–0,000 (noise) |
| no-edges | 0,002 | 0,000 | 7,17× | 0,000–0,000 |
| grid | 0,085 | 0,079 | 1,08× | 0,076–0,084 |
| dial-abort | 0,028 | 0,050 | 0,55× | 0,050–0,050 (stress case) |
| **TOTAL** | **0,864** | **0,703** | **1,23×** | |
| TOTAL tanpa dial-abort | 0,836 | 0,654 | 1,28× | |

Baseline = reference.py (Dijkstra heapq lurus per source + early stop, == reference
yang dideskripsikan RULES.txt). Python 3.12 lokal; grader Python 3.13 (perbandingan
relatif bisa sedikit bergeser).

## Perbaikan dari review (v2 → v3)

- I1: Dial kini circular-bucket untuk max_w ≤ 64 (hidden ties punya 8 shortcut
  ≤64) — ties 0,89× → 1,59×. Ditemukan + diperbaiki bug runaway scan di
  `_dial_circ` (target unreachable membuat cur jalan sampai budget karena tidak
  ada cek bucket kosong) dengan counter `pending`; setelah fix circ-Dial ==
  dict-Dial (0,041 dtk) dan < heapq (0,066 dtk) pada ties.
- I3: gate bucket-heap kini PER SOURCE (out-degree source ≥ 1000), bukan global.
  Bukti: hub p1 (node 7553, degree 2500) bukan source; 3 source p1 ber-degree
  1/2/5 — gate global v2 memaksa bucket-heap yang lambat pada semuanya.
  p1 1,00× → 1,14×; fan-out tetap 1,54×.
- I2: target ≥2× belum tercapai (total 1,23×; p1 1,14×) — dicatat jujur di
  DESIGN.md; entri mengalahkan reference di semua bentuk hidden test, tapi
  keunggulan 1,1–1,6× mungkin belum cukup untuk 9 besar staged heat.
  Saran improvement round 2 (bila ada slot + waktu): dedup parallel edge,
  inner-loop lebih cepat (mis. array('l')/memoryview — belum diukur).
