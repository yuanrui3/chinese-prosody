"""Recompute the two shortlist endpoints on the strictly unseen-author sensitivity set."""

import argparse
from pathlib import Path

from src import shortlist_evaluate as study


def check(run):
    inputs, results = run / 'inputs', run / 'results'
    # Match the original sealed witness revisions; tier labels and new pair numbers can change.
    archive = run / 'strict-archive'
    old = archive / 'screen/inputs'
    if not old.is_dir():
        old = run / 'screen/inputs'
    study.verify_inputs(old)
    strict_revs = {w['revision'] for w in study.read(old/'sources.json')['works']}
    works = study.read(inputs/'sources.json')['works']
    strict_works = {w['work_id'] for w in works if w['revision'] in strict_revs}
    strict_pairs = {w['period_pair'] for w in works if w['work_id'] in strict_works}
    study.check(len(strict_pairs)*2 == len(strict_works), 'Strict subset split a period pair')
    records = study.load_calls(run)
    saved = {}
    for role, file in zip(study.ROLES, ('ratings.json','ratings-second.json')):
        grades = study.keyed(study.read(inputs/file))
        rows = [dict(r, grade=grades[r['id']]['score']) for r in records if r['work_id'] in strict_works]
        saved[role] = {g: study.analyze([r for r in rows if r['genre'] == g])
                       for g in ('fu','prose')} if rows else {}
    data = {'strict_screen_sha256':study.digest(old/'source-seal.json'),
            'qualified_strict_works':sorted(strict_works), 'qualified_strict_period_pairs':sorted(strict_pairs),
            'qualified_strict_targets':sum(r['work_id'] in strict_works for r in records), 'readers':saved}
    study.save_sealed(results/'strict-sensitivity.json', data)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    check(parser.parse_args().run)
