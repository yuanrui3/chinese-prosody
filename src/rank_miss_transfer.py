"""Test a prospective repair of the frozen written musical-beauty ranker."""

import argparse
from pathlib import Path

import numpy as np

from . import quantitative_pattern_endings as ending
from . import within_work_rank as rank
from . import within_work_replication as replication
from .rank_miss_sources import LAST_SOURCE_SHA256

read = replication.read
digest = replication.digest
LAST_RUN = 'rank-replication-u1tb9xkg'
LAST_FORECAST_SHA = '59adc8a64f14f5e7b327803039b1ab93b4b886f8cd88e8fd1d0dd796f72f156d'
BASELINES = ('pairwise', 'current', 'always_6')


def medial_xi(text):
    """Adjacent equal-length clauses share 兮 at the same interior Han position."""
    clauses = [arm for part in ending.BREAK.split(text) if (arm := ending.han_text(part))]
    return int(any(len(a) == len(b) and any(x == y == '兮' for x, y in zip(a[1:-1], b[1:-1]))
                   for a, b in zip(clauses, clauses[1:])))


def fit_offset(rows, old_utilities):
    flags = np.array([medial_xi(r['text']) for r in rows])
    grades = np.array([r['score'] for r in rows])
    works = np.array([r['work_id'] for r in rows])
    differences, mass, by_work = rank.training_pairs(np.column_stack((old_utilities, flags)), grades, works)
    offset, delta = differences.T
    for work, details in by_work.items():
        at = works == work
        details['flagged_sentences'] = int(flags[at].sum())
        details['contrasts'] = {}
        for grade in (5, 6):
            d = flags[at & (grades == 7), None] - flags[at & (grades == grade)][None, :]
            details['contrasts'][str(grade)] = {
                'only_seven_flagged': int(np.sum(d == 1)), 'only_lower_flagged': int(np.sum(d == -1))}

    def gradient(beta):
        error = np.exp(-np.logaddexp(0., offset + beta * delta))
        return float(rank.PENALTY * beta - mass @ (delta * error))

    # The score derivative increases strictly because the ridge penalty is positive.
    # On a binary feature its data contribution has absolute value at most one.
    coefficient = 0.
    if gradient(0.) != 0.:
        left, right = -1. / rank.PENALTY, 1. / rank.PENALTY
        for _ in range(64):
            middle = (left + right) / 2.
            if gradient(middle) < 0:
                left = middle
            else:
                right = middle
        coefficient = (left + right) / 2.
    residual = abs(gradient(coefficient))
    if not np.isfinite(residual) or residual > 1e-9:
        raise ValueError('Single offset coefficient failed the stationarity check')
    return {'feature': 'same_medial_xi', 'coefficient': coefficient, 'penalty': rank.PENALTY,
            'intercept_adjustment': 0., 'legacy_weights_refitted': False,
            'works': len(by_work), 'sentences': len(rows), 'pairs': len(mass),
            'flagged_sentences': int(flags.sum()), 'informative_pairs': int(np.count_nonzero(delta)),
            'informative_works': sum(any(sum(s.values()) for s in w['contrasts'].values())
                                     for w in by_work.values()),
            'max_abs_gradient': residual, 'by_work': by_work}


def apply_offset(rows, original, coefficient):
    flags = {r['id']: medial_xi(r['text']) for r in rows if r['target']}
    if len(flags) != len(original) or set(flags) != {r['id'] for r in original}:
        raise ValueError('Target IDs differ between offset and baseline')
    estimates, by_work = [], {}
    for row in original:
        flag = flags[row['id']]
        values = row['predictions']
        candidate = values['pairwise'] + coefficient * flag
        estimates.append({**row, 'same_medial_xi': flag, 'predictions': {**values, 'candidate': candidate}})
        work = by_work.setdefault(row['work_id'], dict(genre=row['genre'], flagged_targets=0, targets=0))
        work['flagged_targets'] += flag
        work['targets'] += 1
    return estimates, by_work


def compare(predictions, ratings, gpu=False, draws=rank.DRAWS, shuffles=rank.SHUFFLES):
    """Run the released estimator on identical rows with identical random draws."""
    # Its first column is the candidate. The second is the comparator. Replay that
    # experiment for each nonconstant comparator using the identical ordering and seed.
    estimates = {}
    for comparator in ('current', 'pairwise'):
        projected = [{**row, 'predictions': {
            'pairwise': row['predictions']['candidate'],
            'current': row['predictions'][comparator],
            'always_6': row['predictions']['always_6']}} for row in predictions]
        estimates[comparator] = rank.compare(projected, ratings, gpu, draws, shuffles)

    analysis = estimates['current']
    for group, endpoints in analysis['groups'].items():
        for name, result in endpoints.items():
            alternate = estimates['pairwise']['groups'][group][name]
            for key in ('methods', 'shuffle'):
                if result[key]['pairwise'] != alternate[key]['pairwise']:
                    raise ValueError('Candidate estimates differ across paired comparator replays')
                result[key]['candidate'] = result[key]['pairwise']
                result[key]['pairwise'] = alternate[key]['current']
            if result['paired']['always_6'] != alternate['paired']['always_6']:
                raise ValueError('Resampling differs across paired comparator replays')
            result['paired']['pairwise'] = alternate['paired']['current']
            for work, other in zip(result['per_work'], alternate['per_work']):
                if work['work_id'] != other['work_id'] or work['pairs'] != other['pairs']:
                    raise ValueError('Work sampling differs across comparators')
                work['methods']['candidate'] = work['methods']['pairwise']
                work['methods']['pairwise'] = other['methods']['current']

    scores = {row['id']:row['score'] for row in ratings}
    analysis['joined'] = [{**row, 'score': scores[row['id']]} for row in predictions]
    primary = analysis['groups']['fu']['seven_vs_six']
    criteria = {'at_least_two_informative_fu_works': primary['eligible_works'] >= 2,
                'positive_lower_bounds_against_all_three': all(
                    primary['paired'][m]['paired_95'] is not None
                    and primary['paired'][m]['paired_95'][0] > 0 for m in BASELINES)}
    analysis['decision'] = {'primary': 'fu.seven_vs_six', 'criteria': criteria,
                            'passes': all(criteria.values())}
    return analysis


def verify_archives(root, rows, works, gpu):
    """Authenticate old forecasts and recompute all 384 original target rankings."""
    original = root / 'results' / replication.PRIOR
    previous = root / 'results' / LAST_RUN
    first = replication.checked_json(original/'results/forecasts.json', replication.FORECAST_SHA,
                                     'original forecast')
    second = replication.checked_json(previous/'results/forecasts.json', LAST_FORECAST_SHA,
                                      'replication forecast')
    if first['models'] != second['models']:
        raise ValueError('Replication models differ from the original coefficients')
    replication.checked_json(original/'inputs/source-seal.json', replication.SOURCE_SEAL,
                             'original source seal')
    replication.checked_json(previous/'inputs/source-seal.json', LAST_SOURCE_SHA256, 'replication source seal')
    archive = root/'results/grammatical-training-expansion-20261122/results'
    reference = replication.checked_json(archive/'enriched-reference.json', first['hashes']['training'],
                                         'training reference')
    release = replication.checked_json(archive/'fresh-expanded-results.json', first['hashes']['fit'],
                                       'released model')
    models = first['models']
    if (release['models']['context_grammar'] != models['current']
            or models['pairwise']['names'] != list(rank.baseline.FULL)
            or models['pairwise']['intercept'] != 0
            or any(models['pairwise'][k] != models['current'][k] for k in ('names','means','scales'))):
        raise ValueError('Released model or feature scheme differs from archived ranker')
    lexicons, lex_hash = rank.context.base.lexicon_data(root)
    if lex_hash != first['hashes']['lexicons'] or lex_hash != second['hashes']['lexicons']:
        raise ValueError('Changed historical dictionaries')
    checks = {}
    for checkpoint, manifest, count in ((original, first, 128), (previous, second, 256)):
        inputs = checkpoint/'inputs'
        rank.verify_inputs(inputs)
        old_rows = replication.checked_json(inputs/'corpus.json', manifest['hashes']['corpus'],
                                            'archived corpus')
        replication.check_fresh(rows, works, old_rows, read(inputs/'sources.json')['works'], reference)
        forecasts, cuda = replication.score(old_rows, rank.earlier.features(old_rows, lexicons), models, gpu)
        if len(forecasts) != count:
            raise ValueError('Incomplete archived forecast replay')
        checks[checkpoint.name] = {'targets': count, 'forecast_sha256': digest(checkpoint/'results/forecasts.json'),
                                   'source_seal_sha256': digest(inputs/'source-seal.json'),
                                   'maximum_absolute_errors': replication.check_replay(manifest['predictions'], forecasts),
                                   'cuda': cuda}
    return first, reference, lexicons, checks


def forecast(root, run, gpu=False):
    inputs, results = run/'inputs', run/'results'
    rank.verify_inputs(inputs)
    rows, works = read(inputs/'corpus.json'), read(inputs/'sources.json')['works']
    first, training, lexicons, checks = verify_archives(root, rows, works, gpu)
    models = first['models']
    train_features = rank.earlier.features(training, lexicons)
    old = rank.standardized(models['pairwise'], train_features) @ models['pairwise']['weights']
    trained = fit_offset(training, old)
    if (trained['works'] != 7 or len(training) != first['training']['units']
            or trained['pairs'] != first['training']['pairs']):
        raise ValueError('Offset training roster differs from the archived pairwise training roster')
    baseline, cuda = replication.score(rows, rank.earlier.features(rows, lexicons), models, gpu)
    estimates, support = apply_offset(rows, baseline, trained['coefficient'])
    hashes = {**first['hashes'], 'corpus': digest(inputs/'corpus.json'),
              'source_seal': digest(inputs/'source-seal.json'), 'scoring_code': digest(Path(__file__)),
              'original_forecasts': replication.FORECAST_SHA, 'replication_forecasts': LAST_FORECAST_SHA}
    frozen = {'targets': len(estimates), 'predictions': estimates, 'models': models, 'training': trained,
              'feature_support': support, 'hashes': hashes, 'replay': checks, 'cuda': cuda}
    results.mkdir(parents=True, exist_ok=True)
    rank.save_sealed(results/'forecasts.json', frozen)
    return frozen


def evaluate(run, ratings_file, output_file, gpu=False):
    if any(Path(s).name != s or not s.endswith('.json') for s in (ratings_file, output_file)):
        raise ValueError('Use plain JSON filenames inside this study')
    inputs, results = run/'inputs', run/'results'
    rank.verify_inputs(inputs)
    forecasts, labels = results/'forecasts.json', inputs/ratings_file
    frozen = read(forecasts)
    if frozen['hashes']['corpus'] != digest(inputs/'corpus.json'):
        raise ValueError('Changed fresh forecast corpus')
    analysis = compare(frozen['predictions'], read(labels), gpu)
    analysis['hashes'] = {'forecast': digest(forecasts), 'ratings': digest(labels)}
    rank.save_sealed(results/output_file, analysis)
    return analysis


def retrospective(root, run):
    """Record training-only offset effects on the prior diagnostic set, after freezing."""
    results = run/'results'
    file = results/'forecasts.json'
    frozen = read(file)
    previous = root/'results'/LAST_RUN
    archive = replication.checked_json(previous/'results/forecasts.json', LAST_FORECAST_SHA,
                                       'replication forecast')
    inputs = previous/'inputs'
    replication.checked_json(inputs/'source-seal.json', LAST_SOURCE_SHA256, 'replication source seal')
    rank.verify_inputs(inputs)
    rows = replication.checked_json(inputs/'corpus.json', archive['hashes']['corpus'], 'replication corpus')
    estimates, by_work = apply_offset(rows, archive['predictions'], frozen['training']['coefficient'])
    pairs = {}
    for label in ('ratings.json', 'ratings-second.json'):
        labels = read(inputs/label)
        scores = {r['id']: r['score'] for r in labels}
        if len(scores) != len(labels) or scores.keys() != {e['id'] for e in estimates}:
            raise ValueError('Incomplete archive grades')
        work_pairs = []
        for seven in estimates:
            if seven['genre'] != 'fu' or scores[seven['id']] != 7:
                continue
            for six in estimates:
                if six['work_id'] != seven['work_id'] or scores[six['id']] != 6:
                    continue
                margins = {m: seven['predictions'][m] - six['predictions'][m]
                           for m in ('candidate', *BASELINES)}
                work_pairs.append({'work_id': seven['work_id'], 'seven': seven['id'], 'six': six['id'],
                                   'seven_indicator': seven['same_medial_xi'], 'six_indicator': six['same_medial_xi'],
                                   'margins': margins})
        pairs[label] = {'grades_sha256': digest(inputs/label), 'pairs': work_pairs}
    report = {'role': 'retrospective diagnostic set only', 'fresh_forecast_sha256': digest(file),
              'archived_forecast_sha256': LAST_FORECAST_SHA, 'feature_support': by_work, 'readers': pairs}
    rank.save_sealed(results/'retrospective.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('predict','evaluate','retrospective'))
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('--gpu', action='store_true')
    parser.add_argument('--ratings', default='ratings.json')
    parser.add_argument('--output', default='evaluation.json')
    args = parser.parse_args()
    if not args.run.resolve().is_relative_to(args.root.resolve()):
        parser.error('Use a run directory on the Gilbreth project volume')
    if args.phase == 'predict':
        result = forecast(args.root, args.run, args.gpu)
        print('Frozen targets', result['targets'], 'coefficient', result['training']['coefficient'])
    elif args.phase == 'retrospective':
        result = retrospective(args.root, args.run)
        print('Retrospective comparisons', {k: len(v['pairs']) for k, v in result['readers'].items()})
    else:
        result = evaluate(args.run, args.ratings, args.output, args.gpu)
        print(result['decision'])
