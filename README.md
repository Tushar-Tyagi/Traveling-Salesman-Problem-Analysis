# Traveling Salesman Problem Analysis

CSE 6140 / CX 4140 group project: solving the metric TSP on 13 city datasets with three algorithms
and comparing their running time and solution quality.

| Algorithm | Type | Idea |
|---|---|---|
| `BF` | exact | Depth-first search over all tours with pruning; returns best-so-far at the cutoff |
| `Approx` | 2-approximation | Prim MST + preorder walk (2x guarantee for metric distances) |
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
report_metadata.json  course, team names, and GT emails used by the report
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

- **LS** finds the best logged tour on every dataset across the experiment suite; at 20 seconds it matches the reference in 123 of 130 runs. Berlin reaches 7542, matching the computed lower bound.
- **Approx** is 8-42% above the best logged tour. Rounded distances violate the triangle inequality in 9 datasets, so the standard metric proof does not directly apply to every input. The saved Approx costs are nevertheless all at most twice their computed lower bounds.
- **BF** is exact only on the two 10-city instances; elsewhere it times out and is 2-19% above LS.
- **Optimality evidence:** the Held-Karp lower bound proves 5 of 13 instances optimal (Cincinnati,
  UKansasState, Atlanta, Berlin, NYC) and bounds the rest within 1.2% (Roanoke: 3.137%; the bound does not identify the true gap).
  See `lower_bounds.csv` and section 5 of the report.

LS stops on a wall-clock cutoff, so for large instances the same seed can differ slightly between machines.

The report uses the saved experiment data; rebuilding it does not rerun the solvers.
Edit `report_metadata.json` to update course or team details, then run `python code/make_report.py`.
Reported times exclude input parsing, distance-matrix construction, and output writing.
The experiment runner permits 14 concurrent processes; original machine details were not recorded.
