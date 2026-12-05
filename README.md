# Traveling Salesman Problem Analysis

CSE 6140 / CX 4140 group project: solving the metric TSP on 13 city datasets with three algorithms
and comparing their running time and solution quality.

| Algorithm | Type | Idea |
|---|---|---|
| `BF` | exact | Depth-first search over all tours with pruning; returns best-so-far at the cutoff |
| `Approx` | 2-approximation | Prim MST + preorder walk (2x guarantee for metric distances) |
| `LS` | heuristic | Iterated local search (2-opt + Or-opt, adjacent-block swaps), seeded |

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
results.csv           results table (time, quality, full tour = valid tour found, relative error)
lower_bounds.csv      best tour, lower bound and guaranteed gap per dataset
cutoff_plot.png       solution quality vs. LS cutoff time
report.pdf            one-page project white paper
report_metadata.json  course, team names, and GT emails used by the report
deliverables/         final report, CSV, shared ZIP, and individual evaluation templates
requirements.txt      dependencies for rebuilding analysis and the report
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

- **LS** finds the best logged tour on every dataset across the experiment suite; at 20 seconds it matches the reference in 124 of 130 runs. Berlin reaches 7542, matching the computed lower bound.
- **Approx** is 8-42% above the best logged tour. Rounded distances violate the triangle inequality in 9 datasets, so the standard metric proof does not directly apply to every input. The saved Approx costs are nevertheless all at most twice their computed lower bounds.
- **BF** is exact only on the two 10-city instances; elsewhere it times out and is 2-19% above LS.
- **Optimality evidence:** the Held-Karp lower bound proves 5 of 13 instances optimal (Cincinnati,
  UKansasState, Atlanta, Berlin, NYC) and bounds the rest within 1.2% (Roanoke: 3.137%; the bound does not identify the true gap).
  See `lower_bounds.csv` and the findings in the report.

BF and LS are deterministic: the cutoff (seconds) is converted into a fixed amount of work
(`BF_NODES_PER_SEC` search nodes per second for BF; `30000 / n^0.64` perturbation rounds per
second for LS), so the same arguments always produce the same `.sol` file on any machine.
The constants are calibrated so the work takes about one second per cutoff second on the machine
used for the experiments. A wall-clock safety limit (5 x cutoff + 2 s) only guards against runaway
runs on a very slow machine and does not trigger in normal use.
Output cycles are normalized to start at the smallest vertex ID in the lexicographically
smaller direction.

The report uses the saved experiment data; rebuilding it does not rerun the solvers.
Edit `report_metadata.json` to update course or team details, then run `python code/make_report.py`.
Reported times exclude input parsing, distance-matrix construction, and output writing.
Experiments ran with 5 parallel worker processes (`python code/run_experiments.py 5`); the BF rows were re-run with `code/rerun_bf.py` after lowering BF_NODES_PER_SEC. Costs do not depend on the number of workers; only times do. Original machine details were not recorded.

## Submission

The `deliverables/` directory contains the files to submit:

- `report.pdf`: the final one-page group report.
- `results.csv`: the corresponding results table.
- `project.zip`: the same shared archive for all three students.
- `individual_evaluations/`: one named template per student. Each student must fill
  in their own scores (1-10) and justifications for all members, including themselves.
- `SUBMIT.txt`: submission instructions and the known reproducibility limitation.
- `manifest.json`: file checksums and validation counts; not a required upload.

The ZIP includes `code/` and `output/` at its root, plus the inputs, report, and
support files needed to reproduce the analysis. It excludes personal evaluations,
Git metadata, local test output, and caches. The Unix `code/exec` entry has executable
permissions. If an extraction tool does not preserve permissions, run
`chmod +x code/exec` before using it on Linux/macOS. Python 3 must be installed.
The solver itself needs no external Python packages.

Build and verify from the repository root:

```sh
python -m pip install -r requirements.txt
python code/make_report.py
python code/test_solver.py
python code/build_submission.py
python code/verify_submission.py --zip
```

The packager checks all saved tours and table averages, normalizes cycle orientation
without changing their edges or costs, copies the report and CSV, and preserves the
launcher permissions in the ZIP. Existing evaluation files are never overwritten.
The 676 measured runs (all with the deterministic stopping rule) are saved in `output/`.

The original experiment machine and Python version were not recorded. The report
is based on those saved measurements, not on timings from the validation checks.
The report's percentages use the raw averages; `results.csv` rounds relative gaps
to four decimal places as fractions, so display conversions can differ slightly.
