"""Run small correctness and command-line tests without overwriting saved results.

Usage: python code/test_solver.py. All generated solutions use temporary folders.
These checks do not establish deterministic termination for time-limited searches.
"""
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tsp import canonical_tour, dist_matrix, brute_force, mst_approx, tour_cost

ROOT = Path(__file__).resolve().parent.parent


class SolverTests(unittest.TestCase):
    def test_canonical_cycle(self):
        tour = [4, 8, 1, 9, 3]
        expected = canonical_tour(tour)
        for cycle in (tour, tour[::-1]):
            for offset in range(len(cycle)):
                self.assertEqual(canonical_tour(cycle[offset:] + cycle[:offset]), expected)
        self.assertEqual(tour, [4, 8, 1, 9, 3])
        self.assertEqual(canonical_tour([]), [])
        self.assertEqual(canonical_tour([7]), [7])

    def test_bf_matches_independent_enumeration(self):
        distances = dist_matrix([(0, 0), (7, 1), (9, 8), (3, 10), (2, 4)])
        expected = min(tour_cost([0] + list(order), distances)
                       for order in itertools.permutations(range(1, 5)))
        route, cost, finished = brute_force(distances, 10)
        self.assertTrue(finished)
        self.assertEqual(sorted(route), list(range(5)))
        self.assertEqual(cost, expected)
        self.assertEqual(tour_cost(route, distances), cost)

    def test_mst_metric_bound(self):
        # Manhattan distances are integral and satisfy the triangle inequality.
        points = [(0, 0), (3, 2), (7, 1), (6, 8), (1, 6)]
        distances = [[abs(a[0]-b[0]) + abs(a[1]-b[1]) for b in points] for a in points]
        optimal = min(tour_cost([0] + list(order), distances)
                      for order in itertools.permutations(range(1, 5)))
        route, cost = mst_approx(distances)
        self.assertEqual(sorted(route), list(range(5)))
        self.assertEqual(tour_cost(route, distances), cost)
        self.assertLessEqual(cost, 2 * optimal)

    def test_cli_files_and_repeated_output(self):
        # This small input finishes before cutoff. It checks interface determinism,
        # not cross-machine determinism when the search is interrupted by time.
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            instance = path / 'tiny.tsp'
            instance.write_text('NAME: tiny\nDIMENSION: 5\nNODE_COORD_SECTION\n'
                                '1 0 0\n2 7 1\n3 9 8\n4 3 10\n5 2 4\nEOF\n')
            for method, name in [('BF', 'tiny_BF_1.sol'), ('Approx', 'tiny_Approx_42.sol'),
                                 ('LS', 'tiny_LS_1_42.sol')]:
                files = []
                for _ in range(2):
                    result = subprocess.run([sys.executable, str(ROOT/'code/tsp.py'),
                        '-inst', str(instance), '-alg', method, '-time', '1', '-seed', '42'],
                        cwd=folder, capture_output=True, text=True, check=True)
                    self.assertIn('cost=', result.stdout)
                    data = (path / name).read_bytes()
                    lines = data.decode().splitlines()
                    self.assertEqual(len(lines), 2)
                    float(lines[0])
                    route = list(map(int, lines[1].split(',')))
                    self.assertEqual(sorted(route), list(range(1, 6)))
                    self.assertEqual(route, canonical_tour(route))
                    files.append(data)
                self.assertEqual(*files)

    def test_real_instances_are_deterministic_under_load(self):
        """Same arguments give identical output even when the CPU is busy (budget-based cutoff)."""
        data = ROOT / 'DATA'
        if not (data / 'Roanoke.tsp').exists():
            self.skipTest('DATA folder not available')
        for inst, method, extra in [('Roanoke', 'LS', ['-seed', '3']), ('Atlanta', 'BF', [])]:
            outputs = []
            for _ in range(2):
                with tempfile.TemporaryDirectory() as folder:
                    busy = subprocess.Popen([sys.executable, '-c', 'while True: pass'])
                    try:
                        subprocess.run([sys.executable, str(ROOT/'code/tsp.py'), '-inst',
                            str(data / (inst + '.tsp')), '-alg', method, '-time', '1'] + extra,
                            cwd=folder, capture_output=True, text=True, check=True)
                    finally:
                        busy.kill()
                    outputs.append([p.read_bytes() for p in sorted(Path(folder).glob('*.sol'))])
            self.assertEqual(outputs[0], outputs[1], inst)


if __name__ == '__main__':
    unittest.main()
