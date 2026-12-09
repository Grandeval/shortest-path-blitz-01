"""Local timing + correctness harness for the Shortest Path Blitz entry.

- Generates test cases (random sparse, chain, fan-out, 0/1/2 ties, disconnected,
  zero weights, repeated pairs, many sources, parallel edges, self-loops, s==t).
- Runs reference.py (oracle + speed baseline) and main.py (entry) on each case
  via the SAME /input/<id>.in -> /output/<id>.out file protocol the grader uses,
  compares outputs byte-for-byte, and reports wall time of each (median of runs).
- Also runs the 4 public kit examples against examples/reference/.

Usage: python3 test_solver.py [--cases a,b,c] [--runs N] [--keep]
Exit code 0 only if every case is correct AND main.py is not slower than
reference on any case (speedup >= 1.0 everywhere; target >= 2x on big cases).
"""
import os
import random
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.join(HERE, "..",
                   "u-hamsyh-shortest-path-blitz-fastest-solver-wins-2c8a95d6-kit")
TMP = os.path.join(HERE, "tmp-harness")
PY = sys.executable


def gen_random_sparse(rng, n=15000, m=30000, q=15000, nsrc=2, wmax=10**9):
    edges = []
    for _ in range(m):
        edges.append((rng.randrange(n), rng.randrange(n), rng.randrange(wmax + 1)))
    srcs = rng.sample(range(n), nsrc)
    queries = [(rng.choice(srcs), rng.randrange(n)) for _ in range(q)]
    return n, edges, queries


def gen_chain(rng, n=20000, q=10001, nsrc=3):
    edges = []
    for i in range(n - 1):
        edges.append((i, i + 1, rng.randrange(10**11, 10**12 + 1)))
    for _ in range(300):  # dearer shortcuts + edges back
        a = rng.randrange(n - 1)
        b = rng.randrange(a + 1, n)
        edges.append((a, b, rng.randrange(10**12, 10**13)))
        edges.append((b, a, rng.randrange(10**12, 10**13)))
    srcs = [0, 1, 2][:nsrc]
    queries = [(rng.choice(srcs), rng.randrange(n)) for _ in range(q)]
    return n, edges, queries


def gen_fanout(rng, n=21003, q=10001, nsrc=2):
    edges = []
    hub = 0
    for i in range(1, 15001):
        edges.append((hub, i, rng.randrange(1, 1000)))
    for i in range(1, 15001):
        edges.append((i, 15000 + (i % 6000), rng.randrange(1, 1000)))
    for _ in range(2000):
        edges.append((rng.randrange(1, 15001), rng.randrange(15001, 21003),
                      rng.randrange(1, 1000)))
    # second hub + fan-in
    for i in range(15001, 21003):
        edges.append((i, 21002, rng.randrange(1, 100)))
    # extra cross edges to reach the hidden test's ~52,120 edges
    for _ in range(13118):
        edges.append((rng.randrange(1, 15001), rng.randrange(15001, 21003),
                      rng.randrange(1, 1000)))
    srcs = [0, 15001][:nsrc]
    queries = [(rng.choice(srcs), rng.randrange(n)) for _ in range(q)]
    return n, edges, queries


def gen_ties(rng, n=12345, m=35249, q=10000, nsrc=3):
    edges = []
    for _ in range(m):
        edges.append((rng.randrange(n), rng.randrange(n), rng.choice([0, 1, 2])))
    # hidden test: 8 shortcuts of weight up to 64 (these push max_w past 2,
    # so the plain dict-Dial must NOT fire — the circular Dial must handle it)
    for _ in range(8):
        edges.append((rng.randrange(n), rng.randrange(n),
                      rng.randrange(3, 65)))
    srcs = rng.sample(range(n), nsrc)
    queries = [(rng.choice(srcs), rng.randrange(n)) for _ in range(q)]
    return n, edges, queries


def gen_repeated_pairs(rng, n=7500, m=17500, q=50000):
    edges = []
    for _ in range(m):
        edges.append((rng.randrange(n), rng.randrange(n), rng.randrange(10**6 + 1)))
    pairs = [(rng.randrange(n), rng.randrange(n)) for _ in range(25)]
    queries = [rng.choice(pairs) for _ in range(q)]
    return n, edges, queries


def gen_many_sources(rng, ncomp=150, q=1054):
    # 150 small components of 40..200 nodes each, concatenated into one case
    n_total = 0
    edges = []
    queries = []
    for _ in range(ncomp):
        cn = rng.randrange(40, 201)
        base = n_total
        cm = rng.randrange(cn, 3 * cn)
        for _ in range(cm):
            edges.append((base + rng.randrange(cn), base + rng.randrange(cn),
                          rng.randrange(10**6 + 1)))
        for _ in range(max(1, q // ncomp)):
            queries.append((base + rng.randrange(cn), base + rng.randrange(cn)))
        n_total += cn
    return n_total, edges, queries


def gen_disconnected(rng, n=5000, m=2000, q=5000, nsrc=5):
    edges = []
    for _ in range(m):  # only inside first half; second half unreachable
        edges.append((rng.randrange(n // 2), rng.randrange(n // 2),
                      rng.randrange(10**6 + 1)))
    srcs = rng.sample(range(n // 2), nsrc)
    queries = [(rng.choice(srcs), rng.randrange(n)) for _ in range(q)]
    return n, edges, queries


def gen_edge_cases(rng):
    # hand-made edge graphs in one case: self-loop, parallel edges, zero cycle,
    # s==t, one-way edge, longer-but-lighter path, 10^9+1 / 2^31 answers
    n = 12
    edges = [
        (0, 0, 5),          # self-loop; query 0->0 must be 0
        (1, 2, 10), (1, 2, 3), (1, 2, 7),   # parallel, lightest in middle
        (3, 4, 0), (4, 3, 0), (4, 5, 1),    # zero cycle
        (6, 7, 100), (6, 8, 1), (8, 7, 1),  # longer path lighter
        (9, 10, 10**9 + 1), (10, 11, 2**31),
        (9, 11, 2 * 10**13),                  # direct dearer than via 10
    ]
    queries = [(0, 0), (1, 2), (3, 5), (3, 4), (6, 7), (9, 11), (9, 10),
               (5, 3), (11, 9), (2, 1), (7, 6), (4, 4)]
    return n, edges, queries


def gen_no_edges(rng, n=1000, q=603):
    queries = [(rng.randrange(n), rng.randrange(n)) for _ in range(q)]
    for _ in range(190):  # s==t sprinkled in
        s = rng.randrange(n)
        queries.append((s, s))
    return n, [], queries


def gen_dial_abort(rng, n=25000, q=1):
    # Chain of weight-64 edges: settled distances reach ~1.6M, past the
    # circular-Dial scan budget (200k) -> must fall back to the heap
    # mid-search and still answer exactly.
    edges = [(i, i + 1, 64) for i in range(n - 1)]
    queries = [(0, n - 1)]
    return n, edges, queries


def gen_grid(rng, side=115, q=10000, nsrc=3):
    n = side * side
    edges = []
    for y in range(side):
        for x in range(side):
            u = y * side + x
            if x + 1 < side:
                edges.append((u, u + 1, rng.randrange(1, 1001)))
            if y + 1 < side:
                edges.append((u, u + side, rng.randrange(1, 1001)))
            if rng.random() < 0.5 and x > 0:
                edges.append((u, u - 1, rng.randrange(1, 1001)))
            if rng.random() < 0.5 and y > 0:
                edges.append((u, u - side, rng.randrange(1, 1001)))
    for _ in range(20):  # highways
        a = rng.randrange(n)
        b = rng.randrange(n)
        edges.append((a, b, rng.randrange(1000, 27693)))
    srcs = [0, n - 1, n // 2][:nsrc]
    queries = [(rng.choice(srcs), rng.randrange(n)) for _ in range(q)]
    return n, edges, queries


CASES = {
    "random-sparse": lambda r: gen_random_sparse(r),
    "chain": lambda r: gen_chain(r),
    "fanout": lambda r: gen_fanout(r),
    "ties-012": lambda r: gen_ties(r),
    "repeated-pairs": lambda r: gen_repeated_pairs(r),
    "many-sources": lambda r: gen_many_sources(r),
    "disconnected": lambda r: gen_disconnected(r),
    "edge-cases": lambda r: gen_edge_cases(r),
    "no-edges": lambda r: gen_no_edges(r),
    "grid": lambda r: gen_grid(r),
    "dial-abort": lambda r: gen_dial_abort(r),
}


def write_case(n, edges, queries):
    lines = ["%d %d %d" % (n, len(edges), len(queries))]
    lines += ["%d %d %d" % e for e in edges]
    lines += ["%d %d" % q for q in queries]
    return ("\n".join(lines) + "\n").encode()


def run_entry(script, case_id, runs=1):
    """Run a solver script under the grader's file protocol (/input, /output);
    return (out, secs)."""
    inp_dir = "/input"
    out_dir = "/output"
    os.makedirs(inp_dir, exist_ok=True)
    os.makedirs(out_dir, exist_ok=True)
    for f in os.listdir(inp_dir):
        os.remove(os.path.join(inp_dir, f))
    for f in os.listdir(out_dir):
        os.remove(os.path.join(out_dir, f))
    shutil.copy(os.path.join(HERE, "tmp-case.in"),
                os.path.join(inp_dir, case_id + ".in"))
    best = None
    out = b""
    for _ in range(runs):
        for f in os.listdir(out_dir):
            os.remove(os.path.join(out_dir, f))
        t0 = time.perf_counter()
        p = subprocess.run([PY, script], cwd=TMP,
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=120)
        dt = time.perf_counter() - t0
        if p.returncode != 0:
            raise RuntimeError("solver %s crashed on %s: %s" %
                               (script, case_id, p.stderr.decode()[:500]))
        out = open(os.path.join(out_dir, case_id + ".out"), "rb").read()
        best = dt if best is None else min(best, dt)
    return out, best


def run_reference_stdin(case_bytes, runs=1):
    best = None
    out = b""
    for _ in range(runs):
        t0 = time.perf_counter()
        p = subprocess.run([PY, os.path.join(HERE, "reference.py")],
                           input=case_bytes, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=120)
        dt = time.perf_counter() - t0
        if p.returncode != 0:
            raise RuntimeError("reference crashed: %s" % p.stderr.decode()[:500])
        out = p.stdout
        best = dt if best is None else min(best, dt)
    return out, best


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", default=",".join(CASES))
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--seed", type=int, default=20261209)
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()

    main_py = os.path.join(HERE, "main.py")
    if not os.path.exists(main_py):
        print("FAIL: main.py does not exist yet (TDD: harness runs before code)")
        return 1

    os.makedirs(TMP, exist_ok=True)
    rng = random.Random(args.seed)
    names = [c for c in args.cases.split(",") if c in CASES]
    all_ok = True
    print("%-16s %10s %10s %8s  %s" % ("case", "ref(s)", "main(s)", "speedup", "verdict"))
    for name in names:
        n, edges, queries = CASES[name](rng)
        case_bytes = write_case(n, edges, queries)
        with open(os.path.join(HERE, "tmp-case.in"), "wb") as f:
            f.write(case_bytes)
        ref_out, ref_t = run_reference_stdin(case_bytes, runs=args.runs)
        main_out, main_t = run_entry(main_py, name, runs=args.runs)
        ok = (ref_out == main_out)
        speedup = ref_t / main_t if main_t > 0 else float("inf")
        print("%-16s %10.3f %10.3f %8.2fx  %s" %
              (name, ref_t, main_t, speedup, "OK" if ok else "MISMATCH"))
        if not ok:
            all_ok = False
            rl, ml = ref_out.decode().splitlines(), main_out.decode().splitlines()
            for i, (a, b) in enumerate(zip(rl, ml)):
                if a != b:
                    print("  first diff line %d: ref=%s main=%s" % (i, a, b))
                    break
            print("  lines ref=%d main=%d" % (len(rl), len(ml)))
        if speedup < 1.0:
            print("  WARNING: main.py slower than reference on %s" % name)
            all_ok = False

    # public kit examples
    ex_in = os.path.join(KIT, "examples", "input")
    ex_ref = os.path.join(KIT, "examples", "reference")
    for fn in sorted(os.listdir(ex_in)):
        cid = fn[:-3]
        with open(os.path.join(ex_in, fn), "rb") as f:
            case_bytes = f.read()
        with open(os.path.join(HERE, "tmp-case.in"), "wb") as f:
            f.write(case_bytes)
        main_out, main_t = run_entry(main_py, cid, runs=1)
        exp = open(os.path.join(ex_ref, cid + ".out"), "rb").read()
        ok = main_out == exp
        print("%-16s %10s %10.3f %8s  %s" %
              ("kit:" + cid, "-", main_t, "-", "OK" if ok else "MISMATCH"))
        if not ok:
            all_ok = False
            print("  expected %r got %r" % (exp[:200], main_out[:200]))

    if not args.keep:
        shutil.rmtree(TMP, ignore_errors=True)
    print("ALL OK" if all_ok else "FAILURES PRESENT")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
