"""Validate saved tours, logged runs, result averages, and the submission ZIP.

Run from any directory: python code/verify_submission.py [--zip].
Uses only the Python standard library and the project's solver helpers.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from statistics import mean
import zipfile

from tsp import canonical_tour, dist_matrix, read_tsp, tour_cost

ROOT = Path(__file__).resolve().parent.parent


def solution_name(run):
    name = run['dataset'].lower()
    if run['alg'] == 'BF':
        return f"{name}_BF_{run['cutoff']}.sol"
    if run['alg'] == 'Approx':
        return f"{name}_Approx_{run['seed']}.sol"
    return f"{name}_LS_{run['cutoff']}_{run['seed']}.sol"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def validate():
    matrices = {}
    for path in sorted((ROOT / 'DATA').glob('*.tsp')):
        ids, coords = read_tsp(path)
        matrices[path.stem] = (ids, dist_matrix(coords))
    check(len(matrices) == 13, 'Expected 13 input instances')
    names = {name.lower(): name for name in matrices}
    solutions = {}
    for path in sorted((ROOT / 'output').glob('*.sol')):
        name = names[path.name.split('_')[0]]
        ids, distances = matrices[name]
        lines = path.read_text().splitlines()
        check(len(lines) == 2, f'{path.name}: expected two lines')
        cost = int(lines[0])
        route = list(map(int, lines[1].split(',')))
        check(sorted(route) == sorted(ids), f'{path.name}: invalid vertex list')
        index = {vertex: i for i, vertex in enumerate(ids)}
        actual = tour_cost([index[v] for v in route], distances)
        check(actual == cost, f'{path.name}: cost mismatch')
        check(route == canonical_tour(route), f'{path.name}: noncanonical route')
        solutions[path.name] = cost

    with (ROOT / 'output/runs.csv').open(newline='') as handle:
        runs = list(csv.DictReader(handle))
    check(len(runs) == 676, 'Expected 676 logged experimental runs')
    check(len({solution_name(r) for r in runs}) == len(runs), 'Duplicate runs')
    for run in runs:
        check(solutions.get(solution_name(run)) == int(run['cost']),
              f'Missing or inconsistent logged solution: {solution_name(run)}')
    with (ROOT / 'results.csv').open(newline='') as handle:
        rows = list(csv.DictReader(handle))
    check(len(rows) == 13, 'Expected 13 result rows')
    check({r['Dataset'][:-4] for r in rows} == set(matrices), 'Dataset mismatch')
    for row in rows:
        name = row['Dataset'][:-4]
        group = [r for r in runs if r['dataset'] == name]
        bf = [r for r in group if r['alg'] == 'BF']
        ap = [r for r in group if r['alg'] == 'Approx']
        check(len(bf) == len(ap) == 1, f'{name}: expected one BF/Approx run')
        bf, ap = bf[0], ap[0]
        check(bf['cutoff'] == '300', f'{name}: incorrect BF cutoff')
        for cutoff in (1, 2, 5, 10, 20):
            ls = [r for r in group if r['alg'] == 'LS' and int(r['cutoff']) == cutoff]
            check(sorted(int(r['seed']) for r in ls) == list(range(1, 11)),
                  f'{name}: expected ten distinct seeds at cutoff {cutoff}')
        ls = [r for r in group if r['alg'] == 'LS' and int(r['cutoff']) == 20]
        reference = int(bf['cost']) if bf['complete'] == 'True' else min(int(r['cost']) for r in group)
        check(int(row['N']) == len(matrices[name][0]), f'{name}: city count')
        for alg, cost, elapsed, cost_digits, time_digits in (
            ('BF', int(bf['cost']), float(bf['time']), 0, 2),
            ('Approx', int(ap['cost']), float(ap['time']), 0, 3),
            ('LS', mean(int(r['cost']) for r in ls), mean(float(r['time']) for r in ls), 1, 2),
        ):
            check(row[f'{alg} Sol.Quality'] == f'{cost:.{cost_digits}f}', f'{name}: {alg} cost')
            check(row[f'{alg} Time(s)'] == f'{elapsed:.{time_digits}f}', f'{name}: {alg} time')
            check(row[f'{alg} RelError'] == f'{(cost-reference)/reference:.4f}', f'{name}: {alg} gap')
            expected = ('Yes' if bf['complete'] == 'True' else 'No') if alg == 'BF' else 'Yes'
            check(row[f'{alg} Full Tour'] == expected, f'{name}: {alg} full-tour/completion flag')
    return {'datasets': len(matrices), 'logged_runs': len(runs),
            'validated_tours': len(solutions), 'result_rows': len(rows)}


def validate_zip():
    package = ROOT / 'deliverables/project.zip'
    with zipfile.ZipFile(package) as archive:
        check(archive.testzip() is None, 'ZIP CRC failure')
        names = set(archive.namelist())
        required = {'code/exec', 'code/exec.bat', 'code/tsp.py'}
        check(required <= names, 'Missing required ZIP contents')
        check(all(n.startswith(('code/', 'output/')) for n in names),
              'ZIP must contain only code/ and output/')
        for member in names:
            check(not member.startswith('/') and '..' not in Path(member).parts,
                  f'Unsafe ZIP path: {member}')
            check(archive.read(member) == (ROOT / member).read_bytes(),
                  f'Stale ZIP entry: {member}')
        check(archive.getinfo('code/exec').external_attr >> 16 & 0o111,
              'ZIP must preserve executable permission on code/exec')
        for path in (ROOT / 'output').glob('*'):
            if path.is_file() and path.suffix in ('.sol', '.csv'):
                check(path.relative_to(ROOT).as_posix() in names, f'Missing output: {path.name}')
    for name in ('report.pdf', 'results.csv'):
        check((ROOT / 'deliverables' / name).read_bytes() == (ROOT / name).read_bytes(),
              f'Stale deliverable: {name}')
    manifest = json.loads((ROOT / 'deliverables/manifest.json').read_text())
    for name, expected in manifest['sha256'].items():
        actual = hashlib.sha256((ROOT / 'deliverables' / name).read_bytes()).hexdigest()
        check(actual == expected, f'Deliverable checksum mismatch: {name}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--zip', action='store_true', help='Also validate packaged deliverables')
    args = parser.parse_args()
    summary = validate()
    if args.zip:
        validate_zip()
    print(json.dumps({'status': 'passed', **summary, 'zip_checked': args.zip}, indent=2))
