"""rerun_bf.py - re-runs only the BF jobs of run_experiments.py and updates the BF rows of ../output/runs.csv."""
import csv, os, sys
from concurrent.futures import ThreadPoolExecutor
import run_experiments as ex

bf_jobs = [j for j in ex.jobs if j[1] == "BF"]
with ThreadPoolExecutor(5) as pool:
    new = {(r[0], "BF"): r for r in pool.map(ex.run, bf_jobs)}
path = os.path.join(ex.OUT, "runs.csv")
rows = list(csv.reader(open(path)))
rows = [r if (r[0], r[1]) not in new else [str(x) for x in new[(r[0], r[1])]] for r in rows]
with open(path, "w", newline="") as fh:
    csv.writer(fh).writerows(rows)
print("updated", len(new), "BF rows")
