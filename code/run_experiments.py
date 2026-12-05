"""
run_experiments.py - runs BF, Approx and LS (10 seeds, several cut-offs) on every instance
through the executable interface (tsp.py) and stores .sol files in ../output and a raw log
../output/runs.csv.  Run from the code/ folder:  python run_experiments.py [workers]
"""
import os, sys, glob, subprocess, csv, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "DATA")
OUT = os.path.join(HERE, "..", "output")
os.makedirs(OUT, exist_ok=True)
BF_CUT = 300
LS_CUTS = [1, 2, 5, 10, 20]
SEEDS = list(range(1, 11))

jobs = []
for f in sorted(glob.glob(os.path.join(DATA, "*.tsp"))):
    jobs.append((f, "BF", BF_CUT, None))
for f in sorted(glob.glob(os.path.join(DATA, "*.tsp"))):
    jobs.append((f, "Approx", None, 42))
    for c in reversed(LS_CUTS):
        for s in SEEDS:
            jobs.append((f, "LS", c, s))

def run(job):
    f, alg, cut, seed = job
    cmd = [sys.executable, os.path.join(HERE, "tsp.py"), "-inst", f, "-alg", alg, "-time", str(cut if cut else 0)]
    if seed is not None:
        cmd += ["-seed", str(seed)]
    out = subprocess.run(cmd, cwd=OUT, capture_output=True, text=True).stdout.split()
    kv = dict(x.split("=") for x in out[1:])
    return [os.path.basename(f)[:-4], alg, cut, seed, kv["cost"], kv["time"], kv["complete"]]

if __name__ == "__main__":
    workers = int(sys.argv[1]) if len(sys.argv) > 1 else 5   # fewer workers = less CPU contention = honest timings
    with ThreadPoolExecutor(workers) as ex:
        rows = list(ex.map(run, jobs))
    with open(os.path.join(OUT, "runs.csv"), "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dataset", "alg", "cutoff", "seed", "cost", "time", "complete"])
        w.writerows(rows)
    print("done", len(rows))
