"""
lower_bound.py - evaluates how close our tours are to optimal.

For every instance it computes the Held-Karp (1-tree) lower bound with subgradient optimisation:
    L(pi) = min 1-tree under weights d_ij + pi_i + pi_j  -  2 * sum(pi)   <=  OPT   for every pi.
Because edge costs are integers, OPT is an integer, so ceil(L) is also a valid lower bound.
Combined with the best tour we found (upper bound UB) this gives a *guaranteed* gap:
    OPT is within (UB - LB) / LB  of our best tour.

Usage (from code/):  python lower_bound.py [extra_dir_with_sol_files ...]
Reads ../DATA/*.tsp and every ../output/*.sol (plus optional extra dirs) for the best known tour cost,
writes ../lower_bounds.csv.
"""
import os, sys, glob, csv, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")


def read_tsp(path):
    pts, on = [], False
    for line in open(path):
        s = line.strip()
        if s.startswith("NODE_COORD_SECTION"):
            on = True
        elif s.startswith("EOF"):
            break
        elif on and s:
            p = s.split()
            pts.append((float(p[1]), float(p[2])))
    return np.array(pts)


def dist_matrix(pts):
    diff = pts[:, None, :] - pts[None, :, :]
    return np.rint(np.sqrt((diff ** 2).sum(-1)))     # same rounding as tsp.py


def one_tree(w):
    """Min 1-tree of weight matrix w: MST on vertices 1..n-1 (Prim) + two cheapest edges at vertex 0.
    Returns (cost, degree array)."""
    n = len(w)
    deg = np.zeros(n)
    key = w[1].copy()
    par = np.ones(n, dtype=int)
    used = np.zeros(n, dtype=bool)
    used[0] = used[1] = True
    cost = 0.0
    for _ in range(n - 2):
        k = np.where(used, np.inf, key)
        u = int(np.argmin(k))
        cost += k[u]
        deg[u] += 1
        deg[par[u]] += 1
        used[u] = True
        better = (w[u] < key) & ~used
        key[better] = w[u][better]
        par[better] = u
    two = np.argsort(w[0][1:])[:2] + 1               # two cheapest edges from vertex 0
    for v in two:
        cost += w[0][v]
        deg[v] += 1
        deg[0] += 1
    return cost, deg


def held_karp_bound(d, ub, iters=3000):
    """Subgradient ascent on L(pi). Returns best lower bound found."""
    n = len(d)
    pi = np.zeros(n)
    best = -np.inf
    lam, stall = 2.0, 0
    for _ in range(iters):
        w = d + pi[:, None] + pi[None, :]
        np.fill_diagonal(w, np.inf)
        cost, deg = one_tree(w)
        L = cost - 2 * pi.sum()
        if L > best + 1e-9:
            best, stall = L, 0
        else:
            stall += 1
            if stall >= 30:                           # no progress: shrink the step
                lam *= 0.7
                stall = 0
        g = deg - 2
        gg = float((g ** 2).sum())
        if gg == 0:                                   # 1-tree is a tour -> bound is tight
            break
        if lam < 1e-6:
            break
        pi += lam * (ub - L) / gg * g
    return best


def best_known(extra_dirs):
    best = {}
    for dpath in [os.path.join(ROOT, "output")] + list(extra_dirs):
        for f in glob.glob(os.path.join(dpath, "*.sol")):
            name = os.path.basename(f).split("_")[0]
            c = float(open(f).readline())
            best[name] = min(best.get(name, c), c)
    return best


if __name__ == "__main__":
    ub = best_known(sys.argv[1:])
    rows = []
    for f in sorted(glob.glob(os.path.join(ROOT, "DATA", "*.tsp"))):
        name = os.path.basename(f)[:-4]
        d = dist_matrix(read_tsp(f))
        U = ub[name.lower()]
        L = held_karp_bound(d, U)
        LB = math.ceil(L - 1e-6)
        gap = 100.0 * (U - LB) / LB
        rows.append([name, len(d), "%.0f" % U, LB, "%.3f" % gap])
        print("%-14s n=%3d  best tour=%10.0f  lower bound=%10d  guaranteed gap <= %.3f%%" % (name, len(d), U, LB, gap), flush=True)
    rows.sort(key=lambda r: r[1])
    with open(os.path.join(ROOT, "lower_bounds.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["Dataset", "N", "BestTour", "HeldKarpLowerBound", "GuaranteedGapPct"])
        w.writerows(rows)
