"""Build deliverables/ with the report, CSV, shared ZIP, and individual templates.

Run after make_report.py. Saved cycles are normalized without changing their edges,
costs, or original timing measurements. The ZIP uses explicit Unix permissions.
Existing individual evaluation files are never overwritten.
"""
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

from tsp import canonical_tour
from verify_submission import validate, validate_zip

ROOT = Path(__file__).resolve().parent.parent


def main():
    for path in (ROOT / 'output').glob('*.sol'):
        lines = path.read_text().splitlines()
        route = canonical_tour(list(map(int, lines[1].split(','))))
        text = lines[0] + '\n' + ','.join(map(str, route)) + '\n'
        if path.read_text() != text:
            with path.open('w', newline='\n') as handle:
                handle.write(text)
    checks = validate()
    dest = ROOT / 'deliverables'
    dest.mkdir(exist_ok=True)
    for name in ('report.pdf', 'results.csv'):
        shutil.copyfile(ROOT / name, dest / name)
    files = []
    # Only what a reader needs: the solver and launchers, the scripts that produced the
    # results, and the saved outputs. Packaging, test and verification tools stay in the repo.
    submitted_code = ('tsp.py', 'exec', 'exec.bat', 'run_experiments.py', 'lower_bound.py', 'make_report.py')
    files.extend(ROOT / 'code' / name for name in submitted_code)
    files.extend(p for p in (ROOT / 'output').iterdir() if p.is_file()
                 and p.suffix not in ('.pyc', '.pyo'))
    with zipfile.ZipFile(dest / 'project.zip', 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(files):
            member = path.relative_to(ROOT).as_posix()
            info = zipfile.ZipInfo(member, date_time=(2026, 12, 5, 0, 0, 0))
            info.create_system = 3
            info.external_attr = (0o100755 if member == 'code/exec' else 0o100644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())
    metadata = json.loads((ROOT / 'report_metadata.json').read_text())
    evaluation_dir = dest / 'individual_evaluations'
    evaluation_dir.mkdir(exist_ok=True)
    for student in metadata['members']:
        path = evaluation_dir / ('evaluation_' + student['name'].lower().replace(' ', '_') + '.txt')
        if path.exists():
            continue
        lines = ['TEAM EVALUATION - COMPLETE BEFORE SUBMITTING',
                 metadata['course'] + ' | ' + metadata['course_title'],
                 'Project: Traveling Salesman Problem',
                 'Submitted by: ' + student['name'], 'GT email: ' + student['email'], '',
                 'Evaluate every member, including yourself. Give each a score from 1 to 10',
                 'and a specific justification based on their actual contributions.',
                 'Submit this evaluation individually; do not submit blank scores.', '']
        for member in metadata['members']:
            lines.extend(['Member: ' + member['name'] + (' (self)' if member == student else ''),
                          'GT email: ' + member['email'], 'Score (1-10): ',
                          'Contribution and justification: ', '', ''])
        path.write_text('\n'.join(lines), encoding='utf-8')
    (dest / 'SUBMIT.txt').write_text(
        'SUBMISSION FILES\n\n'
        'Group submission: report.pdf and results.csv.\n'
        'Each student: submit the same project.zip, without repacking it.\n'
        'Each student: complete and submit their own file in individual_evaluations/.\n'
        'The evaluation templates are not complete until scores and justifications are filled in.\n\n'
        'project.zip contains only code/ (with exec) and output/ (all saved solutions), as the\n'
        'assignment requires. report.pdf and results.csv are submitted separately.\n'
        'The ZIP excludes personal evaluations, Git data, caches, and local test output.\n\n'
        'Verification: python code/verify_submission.py --zip from the repository root.\n'
        'Rebuild: python code/make_report.py, then python code/build_submission.py.\n\n'
        'REPRODUCIBILITY\n'
        'BF and LS stop after a fixed amount of work derived from the cutoff, so the same\n'
        'arguments always give the same output file. See README.md for details.\n', encoding='utf-8')
    manifest = {'validation': checks,
        'experiment_provenance': 'All runs regenerated with the deterministic stopping rule.',
        'tour_normalization': 'Rotation and reversal only; edge sets and costs preserved.',
        'remaining_personal_work': 'Each student must complete their own evaluation.',
        'reproducibility': 'BF and LS stop on a deterministic work budget derived from the cutoff.',
        'sha256': {name: hashlib.sha256((dest / name).read_bytes()).hexdigest()
                   for name in ('report.pdf', 'results.csv', 'project.zip')}}
    (dest / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    validate_zip()
    print(json.dumps({'status': 'built and verified', 'destination': str(dest), **checks}, indent=2))


if __name__ == '__main__':
    main()
