# Traveling Salesman Problem Analysis

CSE 6140 / CX 4140 group project: solving the metric TSP on 13 city datasets with three algorithms
and comparing their running time and solution quality.

| Algorithm | Type | Idea |
|---|---|---|
| `BF` | exact | Depth-first search over all tours with pruning; returns best-so-far at the cutoff |
| `Approx` | 2-approximation | Prim MST + preorder walk (cost <= 2 x OPT) |
| `LS` | heuristic | Iterated local search (2-opt + Or-opt, double-bridge perturbation), seeded |

## Repository layout

```
code/                 solver, experiment runner, report and lower-bound scripts
  tsp.py              BF, Approx and LS implementations + command-line interface
  exec, exec.bat      launchers (Linux/macOS, Windows) that call tsp.py
  run_experiments.py  runs every algorithm on every dataset, writes output/
  make_report.py      builds results.csv, cutoff_plot.png and report.pdf
  lower_bound.py      Held-Karp 1-tree lower bound -> lower_bounds.csv
DATA/                 the 13 input instances (.tsp)
output/               one .sol file per run (+ runs.csv, the raw log of all runs)
results.csv           results table (time, quality, full tour, relative error)
lower_bounds.csv      best tour, lower bound and guaranteed gap per dataset
cutoff_plot.png       solution quality vs. LS cutoff time
report.pdf            the project report
```

## Usage

```
code/exec -inst DATA/Atlanta.tsp -alg [BF | Approx | LS] -time <cutoff_seconds> [-seed <n>]
```

Windows: `code\exec.bat ...`. Requires Python 3. The run writes
`<instance>_<method>_<cutoff>[_<seed>].sol` in the current directory:
line 1 is the tour cost, line 2 the comma-separated vertex IDs.

Examples: `atlanta_BF_300.sol`, `atlanta_Approx_42.sol`, `atlanta_LS_20_1.sol`.

## Reproducing the results

```
cd code
python run_experiments.py   # all runs -> ../output   (BF 300 s, LS 1/2/5/10/20 s x 10 seeds)
python lower_bound.py       # Held-Karp lower bounds -> ../lower_bounds.csv  (needs numpy)
python make_report.py       # results.csv, cutoff_plot.png, report.pdf        (needs matplotlib, reportlab)
```

## Results summary

- **LS** finds the best tour on every dataset (10 seeds); Berlin reaches the known optimum 7542.
- **Approx** is 8-42% above the best tour, within its 2x guarantee.
- **BF** is exact only on the two 10-city instances; elsewhere it times out and is 2-19% above LS.
- **Optimality evidence:** the Held-Karp lower bound proves 5 of 13 instances optimal (Cincinnati,
  UKansasState, Atlanta, Berlin, NYC) and bounds the rest within 1.2% (Roanoke: 3.1%, a loose bound).
  See `lower_bounds.csv` and section 4 of the report.

LS stops on a wall-clock cutoff, so for large instances the same seed can differ slightly between machines.
