# Shortest Path Blitz — Fastest Single-Source Solver

[![Shortest Path Blitz](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![rank](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/Grandeval/shortest-path-blitz-01/rank.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)
[![reward](https://make.fun/badge/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6/Grandeval/shortest-path-blitz-01/reward.svg)](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6)

Entry for the [Shortest Path Blitz: Fastest Solver Wins](https://make.fun/bounty/u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6) bounty on make.fun — a Python 3.13 program that answers single-source shortest-path queries on large sparse directed graphs with non-negative integer edge weights, as fast as possible.

## How it works

**Dijkstra per distinct source with early stop** — queries are grouped by source, and each source's search stops once every target asked from it is settled. Repeated `(source, target)` pairs are cached, so they cost nothing.

Engineering details:

- Adjacency is CSR (flat `to[]` / `w[]` / `start[]` built by counting sort); parsing is one `map(int, data.split())` pass; distances are exact Python ints (paths can pass 2^53).
- Search selection is measured, not guessed — one algorithm per case shape:
  - max edge weight ≤ 2: Dial's bucket algorithm (no log factor).
  - 2 < max edge weight ≤ 64: circular-bucket Dial (bucket index = dist mod (max_w+1)), with a scan budget that falls back to the binary heap.
  - per source with out-degree ≥ 1000: bucket-heap Dijkstra (dict-of-deques buckets + heap of active distances).
  - otherwise: binary-heap Dijkstra.
- Distance array: a fresh `[INF]*N` per source when (#sources × N) ≤ 500,000, else one shared list + touched-list reset.
- `gc.disable()` during the run; reads `/input/<id>.in`, writes `/output/<id>.out` (stdin/stdout fallback for local testing only).

## Speed (local VM, Python 3.12 — full process, interpreter start included)

Kit scorer (house): **score 100, 4/4 public examples passed**. A/B in-process (31 repetitions, order reversed each round, median): **1.23× faster than a plain heapq Dijkstra reference in total** (0.703 s vs 0.864 s); 1.28× without the pathological dial-abort stress case. Per-case speedups: ties 1.59×, fan-out 1.54×, many-sources 1.42×, random-sparse 1.29×, repeated-pairs 1.19×, chain 1.17×, practice test 1.14×, grid 1.08×. Full numbers and the optimisation log: `RUN-LOG.md`.

Target rank: minimum top 10, aiming for rank 1 (via 3rd place).

## Correctness

- Kit scorer: 4/4 public examples byte-identical to the reference outputs.
- 11/11 synthetic cases + 4 kit examples: output identical byte-for-byte vs an independent reference implementation (random-sparse, chain, fan-out, 0/1/2 ties + shortcuts ≤ 64, repeated pairs, many sources, disconnected, edge cases, no edges, grid, dial-abort stress).
- Exact integer answers (no floats); `-1` for unreachable; `s = t` answers `0`.

## Files

- `main.py` — the solver (Python 3.13 stdlib only, no network).
- `DESIGN.md` — design doc: approaches considered, trade-offs, measured numbers.
- `RUN-LOG.md` — run log: kit scorer result, harness numbers, A/B table, review fixes.
- `test_solver.py` — TDD harness (correctness vs reference + timing).
- `reference.py` — plain heapq Dijkstra baseline (oracle + speed comparison).
- `LICENSE` — MIT.

## Run it

```sh
python3 main.py < sample.txt   # sample check via stdin/stdout fallback
```

For grading, the runner mounts one test file at `/input/<id>.in` and reads `/output/<id>.out`.
