"""Halve one archived length coefficient and seal a blind challenge from actual reversals."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from itertools import combinations
from pathlib import Path

import numpy as np

from . import rank_miss_transfer as transfer
from . import within_work_replication as replay
from . import within_work_rank as rank
from .written_rhyme_sources import blind_packet

LAST = 'rank-miss-transfer-KhVMoUam'
LAST_FORECAST = '233a64891b7df74aa9d33651abdc6ec4d7b3424d26df8107f62d6c0f9db7fe7c'
LAST_SOURCE = '35b52d5af2596971f00ec4fd699aae3acf5acf2a03544a39c7a4916b5ead1819'
FEATURE = 'log_han_count'
WEIGHT_RATIO = .5
CAP = 4
SEED = 'written-length-half-v1'
EPSILON = 1e-10
read = replay.read
digest = replay.digest
save = rank.save_sealed


def reduced_model(model):
    index = model['names'].index(FEATURE)
    weights = list(model['weights'])
    if not np.isfinite(weights[index]) or weights[index] <= 0:
        raise ValueError('The archived length weight must be positive')
    weights[index] *= WEIGHT_RATIO
    return {**model, 'weights': weights}


def predictions(rows, features, models, gpu):
    baseline, old_cuda = replay.score(rows, features, models, gpu)
    reduced = reduced_model(models['pairwise'])
    changed, new_cuda = replay.score(rows, features, {**models, 'pairwise': reduced}, gpu)
    all_rows = {r['id']: r for r in rows}
    idx = reduced['names'].index(FEATURE)
    expected_change = reduced['weights'][idx] - models['pairwise']['weights'][idx]
    result = []
    for old, new in zip(baseline, changed, strict=True):
        r = all_rows[old['id']]
        n = sum(map(rank.context.base.han, r['text']))
        z = (np.log(n) - reduced['means'][idx]) / reduced['scales'][idx]
        observed = new['predictions']['pairwise'] - old['predictions']['pairwise']
        if (new['id'] != old['id'] or new['predictions']['current'] != old['predictions']['current']
                or abs(observed - z * expected_change) > EPSILON):
            raise ValueError('The ranking perturbation differs from changing the length coefficient alone')
        result.append({**old, 'han_count': n, 'predictions': {
            **old['predictions'], 'candidate': new['predictions']['pairwise']}})
    return result, {'original': old_cuda, 'candidate': new_cuda}


def all_reversals(work):
    """Orient each numerical reversal toward the reduced-length model's choice."""
    edges = []
    for a, b in combinations(sorted(work, key=lambda r: r['id']), 2):
        first, second = a['predictions'], b['predictions']
        delta = first['candidate'] - second['candidate']
        orig = first['pairwise'] - second['pairwise']
        if min(abs(delta), abs(orig)) <= EPSILON or (delta > 0) == (orig > 0):
            continue
        high, low = (a, b) if delta > 0 else (b, a)
        if high['han_count'] >= low['han_count']:
            raise ValueError('Reducing a positive length weight did not favor the shorter sentence')
        edges.append((high['id'], low['id']))
    return edges


def capped_matching(edges, cap=CAP):
    """First maximum-cardinality disjoint set up to cap in a fixed hashed ID order."""
    def priority(edge):
        payload = '\0'.join((SEED, *sorted(edge))).encode()
        return sha256(payload).digest(), tuple(sorted(edge))

    ordered = sorted(edges, key=priority)

    def find(choices, n):
        if n == 0:
            return ()
        # Every edge incident on a used endpoint disappears in the next search.
        # A branch can only succeed if at least two unused vertices remain per pair.
        if len(choices) < n or len({v for e in choices for v in e}) < 2 * n:
            return None
        for i, edge in enumerate(choices):
            if n == 1:
                return (edge,)
            suffix = [e for e in choices[i+1:] if edge[0] not in e and edge[1] not in e]
            rest = find(suffix, n - 1)
            if rest is not None:
                return (edge, *rest)
        return None

    for size in range(min(cap, len(ordered)), 0, -1):
        selected = find(ordered, size)
        if selected is not None:
            return list(selected)
    return []


def pair_selection(works, forecasts, exclusions):
    groups, matched, diagnostics = defaultdict(list), defaultdict(list), {}
    for row in forecasts:
        groups[row['work_id']].append(row)
    if set(groups) != {w['work_id'] for w in works}:
        raise ValueError('Every screened work must supply eligible forecasts')
    for w in works:
        wid = w['work_id']
        matched[w['period_pair']].append(w)
        edges = all_reversals(groups[wid])
        selection = capped_matching(edges)
        n = len(groups[wid])
        diagnostics[wid] = {'period_pair': w['period_pair'], 'genre': w['genre'], 'eligible_sentences': n,
                            'possible_pairs': n * (n - 1) // 2, 'all_reversals': edges,
                            'capped_disjoint': selection}
    if set(exclusions) - matched.keys():
        raise ValueError('Unknown source exclusion')
    decisions, selected = {}, []
    for block, members in sorted(matched.items()):
        if (len(members) != 2 or {w['genre'] for w in members} != {'fu', 'prose'}
                or len({w['period_evidence']['stratum'] for w in members}) != 1):
            raise ValueError('Each source block must contain one period-matched pair')
        enough = all(diagnostics[w['work_id']]['capped_disjoint'] for w in members)
        keep = block not in exclusions and enough
        decisions[block] = {'source_excluded': block in exclusions, 'both_have_a_flip': enough, 'kept': keep}
        if keep:
            for w in members:
                for i, (short, long) in enumerate(diagnostics[w['work_id']]['capped_disjoint'], 1):
                    selected.append({'pair_id': f'{w["work_id"]}-F{i:02}', 'period_pair': block,
                                     'work_id': w['work_id'], 'genre': w['genre'],
                                     'left_id': short, 'right_id': long,
                                     'candidate_preferred': short, 'frozen_preferred': long})
    return selected, {'cap': CAP, 'seed': SEED, 'absolute_margin_tolerance': EPSILON,
                      'work_blocks': decisions, 'by_work': diagnostics}


def score_pool(root, run, gpu):
    source = run / 'screen/inputs'
    rank.verify_inputs(source)
    rows, works = read(source/'corpus.json'), read(source/'sources.json')['works']
    original, reference, lexicons, checks = transfer.verify_archives(root, rows, works, gpu)
    latest = root / 'results' / LAST
    latest_fit = replay.checked_json(latest/'results/forecasts.json', LAST_FORECAST, 'latest forecast')
    replay.checked_json(latest/'inputs/source-seal.json', LAST_SOURCE, 'latest source')
    rank.verify_inputs(latest/'inputs')
    archived = read(latest/'inputs/corpus.json')
    if latest_fit['models'] != original['models'] or latest_fit['hashes']['lexicons'] != original['hashes']['lexicons']:
        raise ValueError('Latest benchmark used different coefficients or dictionaries')
    replay.check_fresh(rows, works, archived, read(latest/'inputs/sources.json')['works'], reference)
    previous, previous_cuda = replay.score(archived, rank.earlier.features(archived, lexicons), original['models'], gpu)
    if len(previous) != 256:
        raise ValueError('Expected all 256 targets from the latest cohort')
    checks[LAST] = {'targets': len(previous), 'forecast_sha256': LAST_FORECAST, 'source_seal_sha256': LAST_SOURCE,
                    'maximum_absolute_errors': replay.check_replay(latest_fit['predictions'], previous),
                    'cuda': previous_cuda}
    feats = rank.earlier.features(rows, lexicons)
    forecasts, cuda = predictions(rows, feats, original['models'], gpu)
    model = original['models']['pairwise']
    idx = model['names'].index(FEATURE)
    reduced = reduced_model(model)
    artifact = {'models': {**original['models'], 'candidate': reduced}, 'feature': FEATURE, 'ratio': WEIGHT_RATIO,
                'original_weight': model['weights'][idx], 'reduced_weight': reduced['weights'][idx],
                'replay': checks, 'cuda': cuda, 'predictions': forecasts, 'context_rows': len(rows),
                'hashes': {**original['hashes'], 'corpus': digest(source/'corpus.json'),
                           'source_seal': digest(source/'source-seal.json'), 'scorer': digest(Path(__file__))}}
    save(run/'results/length-screen-forecasts.json', artifact)
    return artifact


def seal_challenge(run, pool, exclude_file):
    source, out, results = run/'screen/inputs', run/'inputs', run/'results'
    rank.verify_inputs(source)
    if (pool['hashes']['source_seal'] != digest(source/'source-seal.json')
            or pool['hashes']['scorer'] != digest(Path(__file__))):
        raise ValueError('Cached forecasts use a different source packet or procedure')
    manifest, rows = read(source/'sources.json'), read(source/'corpus.json')
    excluded = read(exclude_file)
    if isinstance(excluded, dict):
        excluded = excluded['exclude_period_pairs']
    if (not isinstance(excluded, list) or any(type(p) is not int for p in excluded)
            or len(set(excluded)) != len(excluded)):
        raise ValueError('Use a JSON list of unique integer period-pair exclusions')
    pairs, diagnostics = pair_selection(manifest['works'], pool['predictions'], excluded)
    selected_ids = {p[k] for p in pairs for k in ('left_id', 'right_id')}
    counts = Counter(p['work_id'] for p in pairs)
    if len(selected_ids) != 2 * len(pairs):
        raise ValueError('One sentence appeared in multiple challenge pairs')
    corpus = [dict(r, target=r['id'] in selected_ids) for r in rows if r['work_id'] in counts]
    cards = [dict(w, targets=2*counts[w['work_id']]) for w in manifest['works'] if w['work_id'] in counts]
    predictions = [p for p in pool['predictions'] if p['id'] in selected_ids]
    packet, key = blind_packet(corpus)
    if len(packet) != len(selected_ids) or set(key.values()) != selected_ids:
        raise ValueError('Blind packet lost selected targets')
    files = {'corpus.json': corpus, 'sources.json': {**manifest, 'works': cards},
             'reading.json': packet, 'reader-key.json': key}
    for name, value in files.items():
        save(out/name, value)
    save(out/'source-seal.json', {name: digest(out/name) for name in files})
    save(results/'flip-pairs.json', {**diagnostics, 'pairs': pairs, 'source_exclusions': excluded,
                                    'source_review_sha256': digest(exclude_file),
                                    'all_forecasts_sha256': digest(results/'length-screen-forecasts.json')})
    result = {k: pool[k] for k in ('models','feature','ratio','original_weight','reduced_weight','replay','cuda')}
    result.update(targets=len(predictions), predictions=predictions, pairs=pairs, hashes={
        **pool['hashes'], 'screened_corpus': pool['hashes']['corpus'], 'corpus': digest(out/'corpus.json'),
        'screened_source_seal': pool['hashes']['source_seal'], 'source_seal': digest(out/'source-seal.json'),
        'flip_pairs': digest(results/'flip-pairs.json'), 'reading': digest(out/'reading.json')})
    save(results/'forecasts.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('score','predict'))
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('--gpu', action='store_true')
    parser.add_argument('--exclude-pairs', type=Path)
    args = parser.parse_args()
    if args.phase == 'predict' and not args.exclude_pairs:
        parser.error('Supply the independent source review with --exclude-pairs')
    if not args.run.resolve().is_relative_to(args.root.resolve()):
        parser.error('Use a study directory on the Gilbreth project volume')
    for folder in ('inputs', 'results'):
        (args.run/folder).mkdir(exist_ok=True, parents=True)
    cache = args.run/'results/length-screen-forecasts.json'
    pool = read(cache) if cache.is_file() else score_pool(args.root, args.run, args.gpu)
    if args.gpu and not pool['cuda']['candidate']:
        raise ValueError('Cached forecasts lack the requested GPU verification')
    if args.phase == 'predict':
        frozen = seal_challenge(args.run, pool, args.exclude_pairs)
        print('Sealed challenge pairs', len(frozen['pairs']), 'blind targets', frozen['targets'])
    else:
        print('Sealed eligible forecasts', len(pool['predictions']))
