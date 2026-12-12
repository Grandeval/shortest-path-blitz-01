# Run log — Shortest Path Blitz v2 (12 Des 2026, ~02:10 WIB)

Improvement round dari v1 (scored 29 pass/2 skip/0 fail; A/B lokal v1:
total 1,23× vs reference, p1 1,14×). Target rank: minimum 10 besar,
ujung juara 1. Kit diunduh ulang 12 Des — RULES.txt berubah hanya di
satu hal material: entry wajib membaca `MAKEFUN_INPUT_DIR` /
`MAKEFUN_OUTPUT_DIR` (fallback `/input` `/output`) untuk driver process;
v2 menerapkannya.

## Kit scorer (house scorer, dijalankan langsung)

- `{"passed":1,"score":100,"tests_passed":4,"tests_total":4}` — 4/4 contoh publik lolos.
- `grade-local --driver process` tidak bisa jalan di VM (tidak ada
  python3.13 di PATH; docker juga tidak ada) → scorer house
  (`program/scorer/main.ts`) dijalankan langsung di atas output main.py
  dengan env `MAKEFUN_*_DIR`, protokol yang sama dengan grading.

## A/B final in-process (21 repetisi, urutan dibalik tiap ronde, median, GC off)

| kasus | ref (s) | v1 (s) | v2 (s) | v2/ref | v2/v1 |
|---|---|---|---|---|---|
| p1-practice | 0,0985 | 0,0897 | 0,0810 | 1,22× | 1,11× |
| random-sparse | 0,0419 | 0,0408 | 0,0304 | 1,38× | 1,34× |
| chain | 0,0747 | 0,0719 | 0,0663 | 1,13× | 1,09× |
| fanout | 0,1037 | 0,0789 | 0,0631 | 1,64× | 1,25× |
| ties-012 | 0,1143 | 0,0790 | 0,0661 | 1,73× | 1,19× |
| repeated-pairs | 0,1933 | 0,1709 | 0,1404 | 1,38× | 1,22× |
| many-sources | 0,0765 | 0,0606 | 0,0518 | 1,48× | 1,17× |
| disconnected | 0,0060 | 0,0056 | 0,0046 | 1,28× | 1,22× |
| edge-cases | 0,0000 | 0,0000 | 0,0000 | 0,87× | 0,96× (noise, kasus mikro) |
| no-edges | 0,0017 | 0,0003 | 0,0002 | 9,88× | 1,50× |
| grid | 0,0771 | 0,0797 | 0,0647 | 1,19× | 1,23× |
| dial-abort | 0,0223 | 0,0525 | 0,0218 | 1,03× | 2,41× |
| **TOTAL** | **0,8099** | **0,7299** | **0,5904** | **1,37×** | **1,24×** |

Syarat submit v2 (total > 1,23× DAN p1 > 1,14× vs reference): **tercapai**
(1,37× dan 1,22×). Kebenaran: output identik vs reference di semua 12
kasus + 300 fuzz acak (bobot 0, parallel, self-loop, s==t, w s.d. 10^12)
+ jalur q>20000. Harness subprocess `test_solver.py --runs 3`: semua
kasus OK; kasus mikro (edge-cases/disconnected/no-edges) selisih
±1–2 ms = noise startup.

## Yang diubah (satu perubahan per pengukuran)

1. **Parse C JSON scanner** (`_json.make_scanner`): 1,41–1,68× vs
   `map(int, data.split())` di semua bentuk kasus. Import `json` penuh
   +~8 ms/proses (menghapus gain parse per test) → pakai `_json`
   (+~1,6 ms), fallback `map(int,...)` bila tidak ada. `eval` ditolak:
   10× lebih lambat.
2. **CSR build** `zip` + `accumulate` + `max()`: build ~25% lebih cepat
   (p1 0,0088 → 0,0066 dtk).
3. **Bucket-heap list-stack** (bukan deque), gate baru `max_w ≤ 1000`
   dan `m ≥ 1,5n` (gate hub per-source v1 dibuang — dengan bobot besar
   bucket kalah bahkan untuk source hub, 0,89×): fanout search
   0,051 → 0,027 dtk; ties bucket 0,031 vs heap 0,060. Grid bobot ≤1000
   bucket 0,96× (kalah tipis; grid hidden max_w 27.692 → heap).
   Chain bobot kecil 0,75× → dikecualikan gate `m ≥ 1,5n`.
4. **Dial circ list-stack + abort adaptif** (`scanned > 1024 + 8*settled`,
   ganti budget tetap 200.000): ties search 0,030 dtk (terbaik),
   dial-abort 0,0508 → 0,0218 dtk total (0,55× → 1,03× vs ref).
5. **Grouping langsung** s→{t:[slot]} bila q > 20.000: grouping
   repeated-pairs 0,0197 → 0,0126 dtk (di q=10.000 justru lebih lambat
   0,0024 → 0,0045, makanya digerbang).
6. **Bytearray target test** bila target < n/3 dan source sedikit:
   p1 search 0,0527 → 0,0503, grid 0,0427 → 0,0388; chain kalah
   (0,0573 → 0,0591, target padat) → digerbang kepadatan.
7. **`MAKEFUN_INPUT_DIR/OUTPUT_DIR`** sesuai kit terbaru.

## Ditolak (diukur)

- Dedup parallel edge: biaya 0,004–0,014 dtk, edge unik ≈ m di semua
  kasus sintetis → tidak ada hemat relax yang menutup biaya.
- `array('l')` start/to: search lebih lambat di semua kasus
  (p1 0,0527 → 0,0607).
- Packed-int heap key `(d<<15)|u`: kalah kecuali fanout/ties
  (yang sudah ditangani bucket/Dial).
- Adjacency list-of-tuples: search p1 lebih cepat (0,0452 vs 0,0498)
  tapi build +0,004 dan kalah besar di chain/grid → CSR dipertahankan.
- Adjacency flat per node + iterator zip: kalah di semua kasus.
- Slice-zip inner loop `zip(to[su:eu], wgt[su:eu])`: kalah semua kasus.
- Bucket-heap untuk max_w besar / grid highway: kalah (grid 0,0405 vs
  heap 0,0383) → gate max_w ≤ 1000.
