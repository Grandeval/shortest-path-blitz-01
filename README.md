# Shortest Path Blitz — Fastest Single-Source Solver (v2: C-scanner parse, list-stack buckets, adaptive Dial abort)

[![Shortest Path Blitz](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![rank](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/Grandeval/shortest-path-blitz-01/rank.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![reward](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/Grandeval/shortest-path-blitz-01/reward.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)

Entry for the [Shortest Path Blitz: Fastest Solver Wins](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6) bounty on make.fun — a Python 3.13 program that answers single-source shortest-path queries on large sparse directed graphs with non-negative integer edge weights, as fast as possible.

## How it works

**Dijkstra per distinct source with early stop** — queries are grouped by source, and each source's search stops once every target asked from it is settled. Repeated `(source, target)` pairs are cached, so they cost nothing.

Engineering details (v2, each measured — see `RUN-LOG.md`):

- Parsing via CPython's C JSON scanner (`_json.make_scanner`, the accelerator behind the `json` module; importing `json` itself costs ~8 ms/process, `_json` ~1.6 ms): the guaranteed input format (decimal ints, single-space/LF separated) becomes a JSON array after separator translation. 1.4–1.7× faster than `map(int, data.split())`, exact ints, with a `map(int, ...)` fallback.
- Adjacency is CSR (flat `to[]` / `w[]` / `start[]` built by counting sort with `zip` + `itertools.accumulate`); distances are exact Python ints (paths can pass 2^53).
- Search selection is measured, not guessed:
  - max edge weight ≤ 64: circular-bucket Dial with list-stack buckets and an adaptive scan abort (abort to the binary heap only when empty-bucket scanning dwarfs settled work — the pathological weight-64 chain now runs at heap speed instead of 0.55×).
  - max edge weight ≤ 1000 and not chain-like: bucket-heap (distance → list-stack buckets + heap of active distances; distance collisions keep the heap small). Fan-out search 0.051 s → 0.027 s vs binary heap.
  - otherwise: binary-heap Dijkstra, bytearray target test when targets are sparse.
- Query grouping builds target dicts directly when q > 20000 (repeated-pairs shape).
- Distance array: fresh `[INF]*N` per source when (#sources × N) ≤ 500,000, else one shared list + touched-list reset.
- `gc.disable()` during the run; reads `$MAKEFUN_INPUT_DIR/<id>.in` (fallback `/input/<id>.in`), writes `$MAKEFUN_OUTPUT_DIR/<id>.out` (fallback `/output/<id>.out`); stdin/stdout fallback for local testing only.

## Speed (local VM, Python 3.12, A/B in-process, 21 repetitions, order reversed, median)

Kit scorer (house): **score 100, 4/4 public examples passed**. Total over 12 case shapes: **1.37× faster than a plain heapq Dijkstra reference** (0.590 s vs 0.810 s) and **1.24× faster than v1** (0.730 s); practice test **1.22×** vs reference. Per-case vs reference: ties 1.73×, fan-out 1.64×, many-sources 1.48×, random-sparse 1.38×, repeated-pairs 1.38×, grid 1.19×, chain 1.13×, dial-abort stress 1.03× (v1: 0.55×). Full numbers and the optimisation log, including rejected ideas: `RUN-LOG.md`.

Target rank: minimum top 10, aiming for rank 1 (via 3rd place).

## Correctness

- Kit scorer: 4/4 public examples identical to the reference outputs.
- 11/11 synthetic cases + 4 kit examples + 300 randomised fuzz cases (zero weights, parallel edges, self-loops, weights up to 10^12): output identical vs an independent reference implementation.
- Exact integer answers (no floats); `-1` for unreachable; `s = t` answers `0`.

## Files

- `main.py` — the solver (Python 3.13 stdlib only, no network).
- `DESIGN.md` — design doc: approaches considered, trade-offs, measured numbers.
- `RUN-LOG.md` — run log: kit scorer result, A/B table, rejected experiments.
- `test_solver.py` — TDD harness (correctness vs reference + timing).
- `reference.py` — plain heapq Dijkstra baseline (oracle + speed comparison).
- `LICENSE` — MIT.

## Run it

```sh
python3 main.py < sample.txt   # sample check via stdin/stdout fallback
```

For grading, the runner mounts one test file at `/input/<id>.in` and reads `/output/<id>.out` (or hands over `MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` outside a container).
