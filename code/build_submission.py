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
    for directory in ('code', 'output'):
        files.extend(p for p in (ROOT / directory).iterdir() if p.is_file()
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
        'KNOWN LIMITATION\n'
        'Tour output is normalized to remove rotation/reversal differences. However,\n'
        'BF and LS stop by elapsed time, so identical inputs are not guaranteed to\n'
        'produce identical tours on every run or machine. This remains relevant to\n'
        'the rubric reproducibility requirement; a seed does not control execution speed.\n'
        'See README.md for experiment provenance and execution instructions.\n', encoding='utf-8')
    manifest = {'validation': checks,
        'experiment_provenance': 'Existing measured runs; no experiment timings were regenerated.',
        'tour_normalization': 'Rotation and reversal only; edge sets and costs preserved.',
        'remaining_personal_work': 'Each student must complete their own evaluation.',
        'reproducibility_limit': 'Time-limited search can explore different numbers of steps.',
        'sha256': {name: hashlib.sha256((dest / name).read_bytes()).hexdigest()
                   for name in ('report.pdf', 'results.csv', 'project.zip')}}
    (dest / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    validate_zip()
    print(json.dumps({'status': 'built and verified', 'destination': str(dest), **checks}, indent=2))


if __name__ == '__main__':
    main()
