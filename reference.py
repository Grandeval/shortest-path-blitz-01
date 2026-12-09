"""Baseline reference: straightforward Dijkstra (heapq), once per distinct
source, early stop when that source's targets are all settled.
Mirrors the reference program described in RULES.txt. Used ONLY as the
correctness oracle and the speed baseline to beat. NOT the entry.
Reads stdin, writes stdout (test harness convenience).
"""
import sys
import heapq


def solve(data: bytes) -> str:
    nums = list(map(int, data.split()))
    if not nums:
        return ""
    it = iter(nums)
    N, M, Q = next(it), next(it), next(it)
    adj = [[] for _ in range(N)]
    for _ in range(M):
        u, v, w = next(it), next(it), next(it)
        adj[u].append((v, w))
    queries = [(next(it), next(it)) for _ in range(Q)]

    by_src = {}
    for qi, (s, t) in enumerate(queries):
        by_src.setdefault(s, []).append((t, qi))

    INF = float("inf")
    ans = [""] * Q
    for s, qlist in by_src.items():
        targets = {}
        for t, qi in qlist:
            if s == t:
                ans[qi] = "0"
            else:
                targets.setdefault(t, []).append(qi)
        if not targets:
            continue
        dist = [INF] * N
        dist[s] = 0
        h = [(0, s)]
        remaining = len(targets)
        while h and remaining:
            d, u = heapq.heappop(h)
            if d != dist[u]:
                continue
            if u in targets:
                for qi in targets[u]:
                    ans[qi] = str(d)
                remaining -= 1
                if remaining == 0:
                    break
            for v, w in adj[u]:
                nd = d + w
                if nd < dist[v]:
                    dist[v] = nd
                    heapq.heappush(h, (nd, v))
        if remaining:
            for t, qlist2 in targets.items():
                if ans[qlist2[0]] == "":
                    for qi in qlist2:
                        ans[qi] = "-1"
    return "\n".join(ans) + ("\n" if ans else "")


def main():
    sys.stdout.write(solve(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
