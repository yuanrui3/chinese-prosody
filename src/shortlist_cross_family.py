"""Compare the two frozen, equal-size shortlists against new blind Gemini and Claude ratings."""

import argparse
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

from . import shortlist_evaluate as study


EVALUATION_SHA = 'afac5a15c46b48f356672bcf12723ef360b29ca3c06ca91340a2fa758e677a2f'
FAMILIES = ('gemini', 'claude')
EQUAL_SIZE = ('close', 'same_capacity')


def frozen_archive(archive):
    """Bind targets, context, blind IDs, and selections to the published November checkpoint."""
    old = archive / 'results/shortlist-evaluation.json'
    study.check(study.digest(old) == EVALUATION_SHA, 'Wrong original evaluation archive')
    hashes = study.read(old)['hashes']
    files = {'shortlist': 'results/shortlist.json', 'forecast': 'results/forecasts.json',
             'source': 'inputs/source-seal.json'}
    for key, relative in files.items():
        study.check(study.digest(archive / relative) == hashes[key], f'Changed original {key}')
    nomination_hashes = study.read(archive / files['shortlist'])['hashes']
    for key, relative in {'reference_packet': 'reading.json', 'reference_key': 'reader-key.json',
                          'corpus': 'corpus.json'}.items():
        study.check(study.digest(archive / 'inputs' / relative) == nomination_hashes[key],
                    f'Changed original {key}')
    rows = study.load_calls(archive)
    per_work = defaultdict(list)
    for row in rows:
        per_work[row['work_id']].append(row)
    study.check(len(per_work) == 8 and all(len(work) == 8 for work in per_work.values()),
                'Expected eight target sentences in each of eight works')
    # Independently regenerate the top numerical IDs from raw scores and the frozen close quota.
    for work in per_work.values():
        k = sum(r['close'] for r in work)
        expected = sorted(work, key=lambda r: (-r['numerical_score'], r['id']))[:k]
        study.check({r['id'] for r in expected} == {r['id'] for r in work if r['same_capacity']},
                    'Numerical shortlist membership changed')
    study.check(Counter(r['genre'] for r in rows if r['close']) == {'fu': 5, 'prose': 1},
                'Expected the frozen five rhapsody and one prose nominations')
    return rows, {**{k: hashes[k] for k in files}, 'evaluation': EVALUATION_SHA,
                  'packet': nomination_hashes['reference_packet'], 'key': nomination_hashes['reference_key']}


def summarize(rows):
    """Preserve the archived work weighting, matched-block sampling, and tie convention."""
    original = study.analyze(rows)
    methods = {}
    lower_total = sum(r['grade'] <= 5 for r in rows)
    for method in EQUAL_SIZE:
        picked = [r for r in rows if r[method]]
        stats = original['methods'][method]
        methods[method] = {**stats, 'pooled_promotion_1_to_5': study.fraction(stats['promoted_1_to_5'], lower_total),
                           'pooled_mean_grade': fmean(r['grade'] for r in picked) if picked else None}
    result = {key: original[key] for key in ('works', 'sentences', 'period_pairs', 'reference_histogram')}
    result.update(methods=methods, reference_1_to_5=lower_total)
    for metric in ('seven_recall', 'six_promotion'):
        e = original[metric]
        result[metric] = {k: e[k] for k in ('reference_n', 'eligible_works', 'eligible_blocks', 'valid_draws')}
        result[metric].update(work_equal={m: e['work_equal'][m] for m in EQUAL_SIZE},
                              paired=e['paired']['same_capacity'])
    # The two means below use precisely the same, nonempty-list works.
    by_work = defaultdict(list)
    for r in rows:
        by_work[r['work_id']].append(r)
    grade_means = []
    for work in by_work.values():
        grades = [[r['grade'] for r in work if r[m]] for m in EQUAL_SIZE]
        study.check(len(grades[0]) == len(grades[1]), 'Unequal list sizes within work')
        if grades[0]:
            grade_means.append([fmean(g) for g in grades])
    result['work_equal_mean_grade'] = {m: fmean(v[i] for v in grade_means) if grade_means else None
                                      for i, m in enumerate(EQUAL_SIZE)}
    result['mean_grade_informative_works'] = len(grade_means)
    result['work_equal_mean_grade_difference'] = (fmean(a - b for a, b in grade_means)
                                                  if grade_means else None)
    cells = {'both': [], 'close_only': [], 'numerical_only': [], 'neither': []}
    memberships = {(True, True): 'both', (True, False): 'close_only',
                   (False, True): 'numerical_only', (False, False): 'neither'}
    for r in rows:
        if r['grade'] == 7:
            cells[memberships[r['close'], r['same_capacity']]].append(r['id'])
    result['reference_7_ids'] = cells
    return result


def evaluate(archive, run):
    archive, run = archive.resolve(), run.resolve()
    out = (run / 'results').resolve()
    study.check(run != archive and not run.is_relative_to(archive) and out.is_relative_to(run)
                and out != archive and not out.is_relative_to(archive), 'Use a separate output study directory')
    rows, hashes = frozen_archive(archive)
    study.check(study.digest(run / 'inputs/reading.json') == hashes['packet'],
                'New blinded packet differs from the frozen reference packet')
    targets = study.keyed([r for r in study.read(archive / 'inputs/corpus.json') if r['target']])
    paths = {f: run / 'readers' / f / 'ratings.tsv' for f in FAMILIES}
    study.check(not paths['gemini'].samefile(paths['claude']), 'Use separate original family submissions')
    hashes.update({family: study.digest(path) for family, path in paths.items()})
    readers = {}
    for family, path in paths.items():
        grades = study.aligned_grades(archive, archive / 'inputs', path, targets)
        scored = [dict(r, grade=grades[r['id']]['score']) for r in rows]
        readers[family] = {g: summarize([r for r in scored if g == 'all' or r['genre'] == g])
                           for g in study.GENRES}
    agreement = {}
    for g in study.GENRES:
        ids = [{i for v in readers[f][g]['reference_7_ids'].values() for i in v} for f in FAMILIES]
        shared = ids[0] & ids[1]
        neither = {r['id'] for r in rows if not r['close'] and not r['same_capacity']}
        agreement[g] = {'joint_7_ids': sorted(shared), 'joint_7s_both_methods_missed': sorted(shared & neither),
                        'gemini_only_7_ids': sorted(ids[0] - ids[1]), 'claude_only_7_ids': sorted(ids[1] - ids[0])}
    report = {'readers': readers, 'agreement': agreement, 'hashes': hashes,
              'grade_6_margin': study.SIX_MARGIN, 'bootstrap_draws': study.DRAWS, 'bootstrap_seed': study.SEED,
              'comparator': 'same_capacity is the released numerical ranker given the close reader’s quota in each work',
              'scope': 'Written 音律美 on the original four matched pairs. Intervals describe variation within this small archive.'}
    out.mkdir(exist_ok=True)
    study.save_sealed(out / 'cross-family.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='Frozen Gilbreth shortlist-transfer archive')
    parser.add_argument('run', type=Path, help='New study containing readers/{gemini,claude}/ratings.tsv')
    args = parser.parse_args()
    evaluate(args.archive, args.run)
