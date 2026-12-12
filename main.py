"""Shortest Path Blitz v2 — fastest single-source shortest path solver.

Reads one case from $MAKEFUN_INPUT_DIR/<id>.in (fallback /input/<id>.in),
writes answers to $MAKEFUN_OUTPUT_DIR/<id>.out (fallback /output/<id>.out).
Fallback: if the input dir holds no case file, read stdin and write stdout
(local testing convenience only).

Method: per distinct source, Dijkstra with early stop (stop once every
target asked from that source is settled). Queries are grouped by source
and cached per (source, target) pair, so repeated pairs cost nothing.
Adjacency is CSR (flat to[] / w[] / start[]) built by counting sort;
distances are exact Python ints (paths can pass 2**53).

v2 improvements over v1 (all measured locally, interleaved A/B, medians;
see RUN-LOG.md):
- Parsing via CPython's C JSON scanner (_json.make_scanner, the same
  accelerator the json module uses; importing json itself costs ~8 ms
  per process, _json ~1.6 ms): the input format is guaranteed to be
  decimal integers separated by single spaces / LF with no sign and no
  leading zero, so translating separators to commas and wrapping in
  brackets yields a JSON array of exact ints. 1.4-1.7x faster than
  map(int, data.split()) on every case shape, net of import cost.
  Falls back to map(int, data.split()) if _json is unavailable.
- CSR build with zip() + itertools.accumulate + max() instead of indexed
  loops (~25% faster build).
- Bucket-heap with list-stack buckets (not deque): dict of distance ->
  list, plus a heap of active distances. Used when max edge weight
  <= 1000 and the graph is not chain-like (m >= 1.5n): distance
  collisions make the heap hold one entry per distinct frontier distance.
  Fan-out search 0.051s -> 0.027s. (The old per-source hub gate is gone:
  with large weights bucket-heap loses even for a hub source, 0.89x.)
- Circular-bucket Dial for max_w <= 64 with list-stack buckets and an
  adaptive scan abort: abort to the binary heap only when empty-bucket
  scanning dwarfs settled work (scanned > 1024 + 8*settled). The
  pathological weight-64 chain (v1: 0.55x vs reference) now runs at
  heap speed, while many-ties keeps the Dial win.
- Query grouping: when q > 20000 (the repeated-pairs shape), targets are
  built directly as s -> {t: [slots]}, skipping the intermediate list.
- Target test via bytearray when targets are sparse (< n/3) and there
  are few sources; dict lookup otherwise.
- Distance array: fresh [INF]*N per source when (#sources * N) <=
  500_000, else one shared list + touched-list reset.
"""
import gc
import os
import sys
from heapq import heapify, heappop, heappush
from itertools import accumulate

INF = 1 << 62
_SEP = bytes.maketrans(b" \n", b",,")

try:
    import _json

    class _ScanCtx:
        pass

    _ctx = _ScanCtx()
    _ctx.object_hook = None
    _ctx.object_pairs_hook = None
    _ctx.parse_int = int
    _ctx.parse_float = float
    _ctx.parse_constant = lambda _x: None
    _ctx.memo = {}
    _ctx.strict = True
    _scan = _json.make_scanner(_ctx)
except Exception:  # pragma: no cover - _json is stdlib CPython
    _scan = None


def _parse(data: bytes):
    if _scan is not None:
        # Input is guaranteed: decimal ints, single-space / LF separated,
        # no sign, no leading zero -> a JSON array after translation.
        text = (b"[" + data.translate(_SEP).rstrip(b",") + b"]").decode()
        return _scan(text, 0)[0]
    return list(map(int, data.split()))


def solve(data: bytes):
    if not data.strip():
        return []
    nums = _parse(data)
    n, m, q = nums[0], nums[1], nums[2]
    base = 3
    qb = base + 3 * m
    qs = nums[qb:qb + 2 * q:2]
    qt = nums[qb + 1:qb + 2 * q:2]
    ans = [""] * q

    if m == 0:
        for i in range(q):
            ans[i] = "0" if qs[i] == qt[i] else "-1"
        return ans

    # ---- build CSR adjacency ---------------------------------------------
    eu = nums[base:qb:3]
    ev = nums[base + 1:qb:3]
    ew = nums[base + 2:qb:3]
    degree = [0] * n
    for u in eu:
        degree[u] += 1
    start = [0] + list(accumulate(degree))
    to = [0] * m
    wgt = [0] * m
    cur = start[:]
    for u, v, w in zip(eu, ev, ew):
        p = cur[u]
        to[p] = v
        wgt[p] = w
        cur[u] = p + 1
    max_w = max(ew)

    # ---- group queries by source: s -> {t: [answer slots]} --------------
    by_src = {}
    if q > 20000:
        # Repeated-pairs shape: build the target dict directly.
        for i, (s, t) in enumerate(zip(qs, qt)):
            if s == t:
                ans[i] = "0"
            else:
                d = by_src.get(s)
                if d is None:
                    by_src[s] = {t: [i]}
                else:
                    lst = d.get(t)
                    if lst is None:
                        d[t] = [i]
                    else:
                        lst.append(i)
    else:
        raw = {}
        for i in range(q):
            s = qs[i]
            t = qt[i]
            if s == t:
                ans[i] = "0"
            else:
                lst = raw.get(s)
                if lst is None:
                    raw[s] = [(t, i)]
                else:
                    lst.append((t, i))
        for s, qlist in raw.items():
            targets = {}
            for t, i in qlist:
                lst = targets.get(t)
                if lst is None:
                    targets[t] = [i]
                else:
                    lst.append(i)
            by_src[s] = targets

    if not by_src:
        return ans

    fresh_dist = len(by_src) * n <= 500000
    dist = [INF] * n
    touched = []
    for s, targets in by_src.items():
        remaining = len(targets)
        if max_w <= 64:
            _dial_circ(s, targets, remaining, ans, dist, touched,
                       start, to, wgt, max_w, fresh_dist, n)
        elif max_w <= 1000 and 2 * m >= 3 * n:
            _bucket_heap(s, targets, remaining, ans, dist, touched,
                         start, to, wgt, fresh_dist, n)
        elif fresh_dist:
            _dijkstra_fresh(s, targets, remaining, ans, start, to, wgt, n)
        else:
            _dijkstra(s, targets, remaining, ans, dist, touched,
                      start, to, wgt)
    return ans


def _finish_unreached(targets, ans):
    for lst in targets.values():
        if ans[lst[0]] == "":
            for i in lst:
                ans[i] = "-1"


def _heap_loop(targets, remaining, ans, dist, touched, start, to, wgt, heap):
    push = heappush
    pop = heappop
    tget = targets.get
    while heap and remaining:
        d, u = pop(heap)
        if d != dist[u]:
            continue
        lst = tget(u)
        if lst is not None:
            ds = str(d)
            for i in lst:
                ans[i] = ds
            remaining -= 1
            if remaining == 0:
                break
        for ei in range(start[u], start[u + 1]):
            v = to[ei]
            nd = d + wgt[ei]
            if nd < dist[v]:
                if dist[v] == INF:
                    touched.append(v)
                dist[v] = nd
                push(heap, (nd, v))
    if remaining:
        _finish_unreached(targets, ans)
    for v in touched:
        dist[v] = INF
    del touched[:]


def _dijkstra(s, targets, remaining, ans, dist, touched, start, to, wgt):
    dist[s] = 0
    touched.append(s)
    _heap_loop(targets, remaining, ans, dist, touched, start, to, wgt,
               [(0, s)])


def _dijkstra_fresh(s, targets, remaining, ans, start, to, wgt, n):
    dist = [INF] * n
    dist[s] = 0
    heap = [(0, s)]
    push = heappush
    pop = heappop
    # Sparse targets: a bytearray test beats a dict lookup per pop.
    is_tgt = None
    if remaining * 3 < n:
        is_tgt = bytearray(n)
        for t in targets:
            is_tgt[t] = 1
    tget = targets.get
    while heap and remaining:
        d, u = pop(heap)
        if d != dist[u]:
            continue
        if is_tgt is not None:
            if is_tgt[u]:
                ds = str(d)
                for i in targets[u]:
                    ans[i] = ds
                remaining -= 1
                if remaining == 0:
                    break
        else:
            lst = tget(u)
            if lst is not None:
                ds = str(d)
                for i in lst:
                    ans[i] = ds
                remaining -= 1
                if remaining == 0:
                    break
        for ei in range(start[u], start[u + 1]):
            v = to[ei]
            nd = d + wgt[ei]
            if nd < dist[v]:
                dist[v] = nd
                push(heap, (nd, v))
    if remaining:
        _finish_unreached(targets, ans)


def _bucket_heap(s, targets, remaining, ans, dist, touched, start, to, wgt,
                 fresh_dist, n):
    """Buckets keyed by exact distance (list stacks) + heap of active
    distances. Wins when small integer weights make many frontier nodes
    share a distance: the heap then holds one entry per distinct
    distance instead of one per node."""
    if fresh_dist:
        dist = [INF] * n
        touched = None
    dist[s] = 0
    if touched is not None:
        touched.append(s)
    buckets = {0: [s]}
    heap = [0]
    push = heappush
    pop = heappop
    tget = targets.get
    bget = buckets.get
    while heap and remaining:
        d = pop(heap)
        b = buckets.pop(d, None)
        if b is None:
            continue
        while b:
            u = b.pop()
            if dist[u] != d:
                continue
            lst = tget(u)
            if lst is not None:
                ds = str(d)
                for i in lst:
                    ans[i] = ds
                remaining -= 1
                if remaining == 0:
                    break
            for ei in range(start[u], start[u + 1]):
                v = to[ei]
                nd = d + wgt[ei]
                if nd < dist[v]:
                    if touched is not None and dist[v] == INF:
                        touched.append(v)
                    dist[v] = nd
                    nb = bget(nd)
                    if nb is None:
                        buckets[nd] = [v]
                        push(heap, nd)
                    else:
                        nb.append(v)
    if remaining:
        _finish_unreached(targets, ans)
    if touched is not None:
        for v in touched:
            dist[v] = INF
        del touched[:]


def _dial_circ(s, targets, remaining, ans, dist, touched, start, to, wgt,
               C, fresh_dist, n):
    """Circular-bucket Dial for max edge weight C <= 64 (list stacks).

    Bucket index is dist mod (C+1): every bucketed distance lies in
    [cur, cur+C], so a slot holds nodes of exactly one distance.

    Empty-bucket scanning costs at most the largest settled distance.
    If scanning dwarfs settled work (scanned > 1024 + 8*settled — the
    weight-64 chain shape), the remaining buckets convert to a binary
    heap and the search finishes as plain Dijkstra; no work is redone.
    """
    if fresh_dist:
        dist = [INF] * n
        touched = None
    dist[s] = 0
    if touched is not None:
        touched.append(s)
    size = C + 1
    buckets = [[] for _ in range(size)]
    buckets[0].append(s)
    cur = 0
    scanned = 0
    settled = 0
    pending = 1
    tget = targets.get
    while remaining and pending:
        b = buckets[cur % size]
        if not b:
            cur += 1
            scanned += 1
            if scanned > 1024 + 8 * settled:
                heap = []
                for slot in range(size):
                    dq = buckets[slot]
                    if dq:
                        d = cur + ((slot - cur) % size)
                        for u in dq:
                            heap.append((d, u))
                heapify(heap)
                if touched is None:
                    touched = []
                    # dist is fresh; _heap_loop resets touched only, and
                    # nothing else reads dist afterwards, so an empty
                    # touched list is safe here.
                _heap_loop(targets, remaining, ans, dist, touched,
                           start, to, wgt, heap)
                return
            continue
        while b:
            u = b.pop()
            pending -= 1
            if dist[u] != cur:
                continue
            settled += 1
            lst = tget(u)
            if lst is not None:
                ds = str(cur)
                for i in lst:
                    ans[i] = ds
                remaining -= 1
                if remaining == 0:
                    break
            for ei in range(start[u], start[u + 1]):
                v = to[ei]
                nd = cur + wgt[ei]
                if nd < dist[v]:
                    if touched is not None and dist[v] == INF:
                        touched.append(v)
                    dist[v] = nd
                    buckets[nd % size].append(v)
                    pending += 1
    if remaining:
        _finish_unreached(targets, ans)
    if touched is not None:
        for v in touched:
            dist[v] = INF
        del touched[:]


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    case_path = None
    case_id = None
    try:
        names = os.listdir(in_dir)
    except OSError:
        names = []
    for name in names:
        if name.endswith(".in"):
            case_path = os.path.join(in_dir, name)
            case_id = name[:-3]
            break
    if case_path is None:
        ans = solve(sys.stdin.buffer.read())
        sys.stdout.write("\n".join(ans))
        if ans:
            sys.stdout.write("\n")
        return
    with open(case_path, "rb") as f:
        data = f.read()
    # Short-lived process, no reference cycles: cyclic GC only costs time.
    gc.disable()
    try:
        ans = solve(data)
    finally:
        gc.enable()
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, case_id + ".out"), "w") as f:
        f.write("\n".join(ans))
        if ans:
            f.write("\n")


if __name__ == "__main__":
    main()
