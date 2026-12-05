"""
tsp.py - Traveling Salesman Problem solver (CSE 6140 project).

Usage (single dash arguments, see exec / exec.bat wrappers):
    exec -inst <filename> -alg [BF | Approx | LS] -time <cutoff_in_seconds> [-seed <random_seed>]

Algorithms
    BF     : exact brute force (depth-first enumeration of all tours with a fixed start
             vertex, nearest-neighbour-first child order and a simple partial-cost bound).
             Stops when its work budget (cutoff x BF_NODES_PER_SEC search nodes) is used up
             and reports the best tour found so far.
    Approx : classic 2-approximation: Prim MST + preorder walk with shortcutting
             (valid for metric TSP, cost <= 2 * OPT).
    LS     : Iterated Local Search: 2-opt + Or-opt local search (neighbour lists and a
             work queue), adjacent-block-swap perturbation, accept-if-not-worse.
             Randomised through -seed; runs for a fixed number of perturbation rounds
             derived from the cutoff.

Reproducibility
    The cutoff (seconds) is converted into a fixed amount of work (search nodes for BF,
    perturbation rounds for LS) using constants calibrated to roughly 1 second per cutoff
    second. The stopping rule therefore does not depend on machine speed, so the same
    arguments always give the same output file. A wall-clock safety limit of
    SAFETY_FACTOR x cutoff only exists to stop runaway runs on a very slow machine;
    it does not trigger in normal use.

Output file (written to the current working directory):
    <instance>_<method>_<cutoff>[_<seed>].sol      (instance name lower-case)
      line 1: tour cost (sum of rounded Euclidean edge lengths, closed cycle)
      line 2: comma-separated vertex IDs, normalized for rotation and reversal
    Approx omits the cutoff; BF omits the seed.
"""
import sys
import os
import math
import time
import random

# Work budget per cutoff second (calibrated so the work takes about one second per cutoff
# second on the machine the experiments ran on).
BF_NODES_PER_SEC = 100000   # DFS nodes per cutoff second (conservative: BF stays within the cutoff even on a loaded machine)
LS_RATE_NUM = 30000.0  # LS rounds per cutoff second = LS_RATE_NUM / n**LS_RATE_EXP
LS_RATE_EXP = 0.64
SAFETY_FACTOR = 5      # wall-clock safety limit = SAFETY_FACTOR x cutoff + 2 s


# ----------------------------------------------------------------- input / helpers
def read_tsp(path):
    """Parse a .tsp file; returns (ids, coords)."""
    ids, pts = [], []
    in_coords = False
    with open(path) as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if s.startswith("NODE_COORD_SECTION"):
                in_coords = True
                continue
            if s.startswith("EOF"):
                break
            if in_coords:
                p = s.split()
                ids.append(int(p[0]))
                pts.append((float(p[1]), float(p[2])))
    return ids, pts


def dist_matrix(pts):
    """Euclidean distances rounded to the nearest integer."""
    n = len(pts)
    d = [[0] * n for _ in range(n)]
    for i in range(n):
        xi, yi = pts[i]
        for j in range(i + 1, n):
            v = int(round(math.hypot(xi - pts[j][0], yi - pts[j][1])))
            d[i][j] = d[j][i] = v
    return d


def tour_cost(t, d):
    return sum(d[t[i]][t[i - 1]] for i in range(len(t)))


def canonical_tour(t):
    """Write a symmetric cycle consistently, independent of rotation or direction.

    Start at the smallest vertex ID and use the lexicographically smaller direction.
    This removes equivalent representations; a wall-clock cutoff can still change
    which cycle is found. No search steps or tour costs are changed.
    """
    if not t:
        return []
    start = t.index(min(t))
    forward = t[start:] + t[:start]
    backward = [forward[0]] + forward[:0:-1]
    return min(forward, backward)


# ----------------------------------------------------------------- exact: brute force
def brute_force(d, cutoff):
    """DFS over all permutations (vertex 0 fixed first). Returns (tour, cost, completed)."""
    n = len(d)
    t0 = time.time()
    order = [sorted((j for j in range(n) if j != i), key=lambda j: d[i][j]) for i in range(n)]
    best = [list(range(n)), tour_cost(list(range(n)), d)]
    path = [0]
    visited = [False] * n
    visited[0] = True
    state = {"timeout": False, "cnt": 0}
    max_nodes = int(cutoff * BF_NODES_PER_SEC)      # deterministic work budget
    safety = SAFETY_FACTOR * cutoff + 2

    def rec(cur, cost):
        if state["timeout"]:
            return
        state["cnt"] += 1
        if state["cnt"] > max_nodes or (state["cnt"] & 1023 == 0 and time.time() - t0 > safety):
            state["timeout"] = True
            return
        if len(path) == n:
            tot = cost + d[cur][0]
            if tot < best[1]:
                best[0], best[1] = path[:], tot
            return
        for nx in order[cur]:
            if not visited[nx]:
                c = cost + d[cur][nx]
                if c >= best[1]:      # bound: partial path already no better
                    continue
                visited[nx] = True
                path.append(nx)
                rec(nx, c)
                path.pop()
                visited[nx] = False
                if state["timeout"]:
                    return

    if n > 1:
        rec(0, 0)
    return best[0], best[1], not state["timeout"]


# ----------------------------------------------------------------- approx: MST 2-approx
def mst_approx(d):
    """Prim's MST, then preorder DFS traversal (shortcut Euler tour)."""
    n = len(d)
    INF = float("inf")
    key = [INF] * n
    par = [-1] * n
    used = [False] * n
    key[0] = 0
    children = [[] for _ in range(n)]
    for _ in range(n):
        u = min((i for i in range(n) if not used[i]), key=lambda i: key[i])
        used[u] = True
        if par[u] >= 0:
            children[par[u]].append(u)
        for v in range(n):
            if not used[v] and d[u][v] < key[v]:
                key[v] = d[u][v]
                par[v] = u
    tour, stack = [], [0]
    while stack:                      # iterative preorder walk
        u = stack.pop()
        tour.append(u)
        stack.extend(sorted(children[u], reverse=True))
    return tour, tour_cost(tour, d)


# ----------------------------------------------------------------- local search: ILS
class LocalSearch:
    """Iterated local search with 2-opt + Or-opt moves."""

    K = 10  # neighbour-list size

    def __init__(self, d, rng):
        self.d = d
        self.n = len(d)
        self.rng = rng
        n = self.n
        self.nbr = [sorted((j for j in range(n) if j != i), key=lambda j: d[i][j])[: self.K]
                    for i in range(n)]
        self.tour = []
        self.pos = [0] * n

    def set_tour(self, t):
        self.tour = t
        for i, c in enumerate(t):
            self.pos[c] = i

    def init_nn(self):
        """Nearest-neighbour tour from a random start."""
        n, d = self.n, self.d
        cur = self.rng.randrange(n)
        seen = [False] * n
        seen[cur] = True
        t = [cur]
        for _ in range(n - 1):
            nx = min((j for j in range(n) if not seen[j]), key=lambda j: d[cur][j])
            seen[nx] = True
            t.append(nx)
            cur = nx
        self.set_tour(t)

    def _reverse(self, i, j):
        """2-opt move: reverse tour[i+1..j] (i<j)."""
        t, pos = self.tour, self.pos
        a, b = i + 1, j
        while a < b:
            t[a], t[b] = t[b], t[a]
            pos[t[a]] = a
            pos[t[b]] = b
            a += 1
            b -= 1

    def _improve_city(self, a):
        """Try one improving move around city a. Returns list of touched cities or None."""
        d, t, pos, n = self.d, self.tour, self.pos, self.n
        i = pos[a]
        # ---- 2-opt, successor and predecessor variants
        for direction in (1, -1):
            b = t[(i + direction) % n]
            dab = d[a][b]
            for c in self.nbr[a]:
                dac = d[a][c]
                if dac >= dab:
                    break
                e = t[(pos[c] + direction) % n]
                if c == b or e == a:
                    continue
                if d[a][c] + d[b][e] - dab - d[c][e] < 0:
                    if direction == 1:
                        i1, j1 = pos[a], pos[c]
                    else:
                        i1, j1 = pos[b], pos[e]
                    if i1 > j1:
                        i1, j1 = j1, i1
                    self._reverse(i1, j1)
                    return [a, b, c, e]
        # ---- Or-opt: move segment starting at a (length 1..3) next to a neighbour of a
        for L in (1, 2, 3):
            if L + 2 >= n:
                break
            seg = [t[(i + k) % n] for k in range(L)]
            e = seg[-1]
            p = t[(i - 1) % n]
            nx = t[(i + L) % n]
            remove_gain = d[p][a] + d[e][nx] - d[p][nx]
            if remove_gain <= 0:
                continue
            segset = set(seg)
            for c in self.nbr[a]:
                if c in segset:
                    continue
                dac = d[a][c]
                if dac >= remove_gain:
                    break
                ic = pos[c]
                sc = t[(ic + 1) % n]
                pc = t[(ic - 1) % n]
                # option 1: c, a..e, sc
                if sc not in segset and dac + d[e][sc] - d[c][sc] < remove_gain:
                    self._or_move(i, L, c, False)
                    return [a, e, p, nx, c, sc]
                # option 2: pc, e..a, c
                if pc not in segset and dac + d[e][pc] - d[pc][c] < remove_gain:
                    self._or_move(i, L, c, True)
                    return [a, e, p, nx, c, pc]
        return None

    def _or_move(self, i, L, c, before):
        """Rebuild tour with segment (pos i, length L) inserted after c (reversed before c)."""
        t, n = self.tour, self.n
        rot = t[i:] + t[:i]
        seg, rest = rot[:L], rot[L:]
        k = rest.index(c)
        if before:
            new = rest[:k] + seg[::-1] + rest[k:]
        else:
            new = rest[: k + 1] + seg + rest[k + 1:]
        self.set_tour(new)

    def run_queue(self, queue):
        inq = set(queue)
        while queue:
            a = queue.pop()
            inq.discard(a)
            while True:
                r = self._improve_city(a)
                if r is None:
                    break
                for x in r:
                    if x not in inq:
                        inq.add(x)
                        queue.append(x)

    def solve(self, cutoff, t0):
        n, d, rng = self.n, self.d, self.rng
        self.init_nn()
        self.run_queue(list(self.tour))
        best_t = self.tour[:]
        best_c = tour_cost(best_t, d)
        if n < 8:
            return best_t, best_c
        lmax = max(1, min(50, n // 3))
        max_rounds = int(cutoff * LS_RATE_NUM / n ** LS_RATE_EXP)   # deterministic budget
        safety = SAFETY_FACTOR * cutoff + 2
        for rnd in range(max_rounds):
            if rnd & 63 == 0 and time.time() - t0 > safety:
                break
            # Perturbation: swap two adjacent segments at a random place.
            s = rng.randrange(n)
            l1 = rng.randint(1, lmax)
            l2 = rng.randint(1, lmax)
            if l1 + l2 >= n - 1:
                continue
            rot = best_t[s:] + best_t[:s]
            new = rot[l1:l1 + l2] + rot[:l1] + rot[l1 + l2:]
            self.set_tour(new)
            touched = [new[0], new[l2 - 1], new[l2], new[l1 + l2 - 1], new[l1 + l2], new[-1]]
            self.run_queue(touched)
            c = tour_cost(self.tour, d)
            if c <= best_c:
                best_c, best_t = c, self.tour[:]
        return best_t, best_c


# ----------------------------------------------------------------- main
def main(argv):
    args = {}
    i = 0
    while i < len(argv):
        if argv[i].startswith("-") and i + 1 < len(argv):
            args[argv[i][1:]] = argv[i + 1]
            i += 2
        else:
            i += 1
    if "inst" not in args or "alg" not in args:
        sys.exit("usage: exec -inst <filename> -alg [BF|Approx|LS] -time <cutoff_in_seconds> [-seed <random_seed>]")
    alg = args["alg"]
    cutoff = float(args.get("time", 300))
    seed = args.get("seed")
    ids, pts = read_tsp(args["inst"])
    d = dist_matrix(pts)
    inst = os.path.splitext(os.path.basename(args["inst"]))[0].lower()
    t0 = time.time()
    if alg == "BF":
        tour, cost, done = brute_force(d, cutoff)
        name = "%s_BF_%g.sol" % (inst, cutoff)
    elif alg == "Approx":
        tour, cost = mst_approx(d)
        done = True
        name = "%s_Approx%s.sol" % (inst, "_" + seed if seed is not None else "")
    elif alg == "LS":
        rng = random.Random(int(seed) if seed is not None else 0)
        tour, cost = LocalSearch(d, rng).solve(cutoff, t0)
        done = True
        name = "%s_LS_%g_%s.sol" % (inst, cutoff, seed if seed is not None else "0")
    else:
        sys.exit("unknown algorithm: " + alg)
    elapsed = time.time() - t0
    output_tour = canonical_tour([ids[v] for v in tour])
    with open(name, "w", newline="\n") as f:
        f.write("%d\n%s\n" % (cost, ",".join(map(str, output_tour))))
    # diagnostic line for the experiment harness (not part of the .sol file)
    print("%s alg=%s cost=%d time=%.3f complete=%s" % (inst, alg, cost, elapsed, done))


if __name__ == "__main__":
    main(sys.argv[1:])
