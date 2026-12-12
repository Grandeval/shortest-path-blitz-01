# Design doc — Shortest Path Blitz: Fastest Solver Wins (v2)

Slug: `u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6` · Pot: **$2** ·
Deadline: **2026-12-12T23:00 UTC** · GRATIS (entryFeeUsd null, terverifikasi)
Target rank: **minimum 10 besar, ujungnya juara 1**.
v1 scored 29 pass/2 skip/0 fail, A/B lokal total 1,23× vs reference,
p1 1,14×. v2 = improvement round (Force_Last: hanya round terbaru dihitung).

## Fakta kunci dari RULES.txt (kit diunduh ulang 12 Des 2026)

- `main.py` di root repo, **Python 3.13, stdlib only**, 1 CPU, 1024 MB, repo ≤ 1 MiB.
- Baca SATU case dari `$MAKEFUN_INPUT_DIR/<id>.in` (fallback `/input/<id>.in`),
  tulis ke `$MAKEFUN_OUTPUT_DIR/<id>.out` (fallback `/output/<id>.out`).
  **JANGAN baca stdin / tulis stdout** sebagai jalur utama.
- Format input terjamin: `N M Q`, M baris `u v w`, Q baris `s t`; desimal
  tanpa tanda, tanpa leading zero, dipisah satu spasi, LF tiap baris.
  Jawaban Q baris: bobot minimum eksak atau `-1`; `s == t` → `0`.
- Batas hidden: N ≤ 25.000, M ≤ 60.000, Q ≤ 50.000, **reach ≤ 160.000**.
  Bobot 0..10^12, total path ~10^16 (> 2^53) → **integer eksak, jangan float**.
- Cap per hidden test 1,65 dtk (8 test), 1,2 dtk (edge graphs), 0,6 dtk
  (tanpa edge) wall termasuk start Python. Pemenang = CPU time terkecil
  (net of null control) di antara yang lolos semua test — jadi import
  dan parse ikut dihitung, bukan cuma search.
- Bentuk hidden: edge graphs kecil (458 source), tanpa edge, random sparse
  (2 source), chain 20.000 (3 source, bobot 10^11–10^12), fan-out hub
  15.000 edge (2 source), query berulang 50.000/25 pasang (6 source),
  many ties bobot 0/1/2 + 8 shortcut ≤64 (3 source), road grid
  (3 source, bobot 1–1.000 + highway s.d. 27.692), many sources
  (291 source), mixed (3 source).

## Yang dipilih (v2)

1. **Parse**: `_json.make_scanner` (C accelerator di balik modul `json`;
   import `json` +~8 ms/proses menghapus gain, `_json` +~1,6 ms).
   Separator spasi/LF → koma, bungkus `[...]`, scan jadi list int eksak.
   1,41–1,68× vs `map(int, data.split())`. Fallback `map(int,...)`.
2. **CSR** sekali: degree → `accumulate` → isi `to[]`/`w[]` via `zip`;
   `max_w = max(ew)` untuk switch algoritma.
3. **Grouping** per source s→{t:[slot]}; `s==t` langsung 0; cache
   pasangan berulang. q > 20.000: bangun dict target langsung.
4. **Search per source** (early stop saat semua target settled):
   - `max_w ≤ 64`: circular Dial list-stack + abort adaptif
     (`scanned > 1024 + 8*settled` → konversi bucket ke heap).
   - `max_w ≤ 1000` dan `m ≥ 1,5n`: bucket-heap list-stack
     (dict jarak→list + heap jarak aktif).
   - selain itu: binary-heap Dijkstra; bytearray target test bila
     target < n/3 dan source sedikit.
   Dist fresh `[INF]*N` bila #source×N ≤ 500.000, else touched-reset.
5. **Output** `'\n'.join` sekali. GC dimatikan selama run.

## Temuan ukur v2 (detail: RUN-LOG.md)

A/B in-process 21 repetisi urutan dibalik, median: **total 1,37× vs
reference, 1,24× vs v1; p1 1,22× vs reference** (syarat submit
total >1,23× dan p1 >1,14× tercapai). Per kasus vs ref: ties 1,73×,
fanout 1,64×, many-sources 1,48×, random 1,38×, repeated 1,38×,
grid 1,19×, chain 1,13×, dial-abort 1,03× (v1 0,55×).
Kit scorer house: **100, 4/4**. Fuzz 300 kasus acak identik vs reference.

Ditolak terukur: dedup parallel edge (biaya > hemat), `array('l')`,
packed-int heap key, adjacency tuples/flat, slice-zip inner loop,
bucket untuk bobot besar, `eval` parse, import `json` penuh.
Catatan jujur: keunggulan 1,1–1,7× per bentuk; chain/grid/p1 adalah
yang terlemah (heap-bound, parse+build sudah dipangkas). Target ≥2×
dari v1 tetap belum tercapai — dicatat, bukan diklaim.

## Constraints

- FLOOR: tanpa stub/TODO; tanpa secret; tanpa float untuk jarak;
  tanpa stdin sebagai jalur utama; deterministik.
- Kit scorer 4/4; kebenaran 100% vs reference (sintetis + fuzz);
  A/B total > 1,23× dan p1 > 1,14× vs reference (tercapai: 1,37×/1,22×);
  repo ≤ 1 MiB; stdlib only.
