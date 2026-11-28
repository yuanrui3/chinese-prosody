"""Independently enumerate reversal opportunities and check the selected disjoint challenges."""

import argparse
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json
from math import isclose, log
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def has_matching(edges, needed):
    if needed <= 0:
        return True
    if len(edges) < needed or len(set().union(*edges)) < 2 * needed:
        return False
    # In any matching the pivot vertex is either unused or paired with one of its neighbors.
    pivot = Counter(x for edge in edges for x in edge).most_common(1)[0][0]
    remainder = [e for e in edges if pivot not in e]
    for e in edges:
        if pivot in e and has_matching([f for f in remainder if e.isdisjoint(f)], needed - 1):
            return True
    return has_matching(remainder, needed)


def verify(run):
    results = run / 'results'
    pool = read(results / 'length-screen-forecasts.json')
    picks = read(results / 'flip-pairs.json')
    forecasts = read(results / 'forecasts.json')
    works = read(run / 'screen/inputs/sources.json')['works']
    corpus = read(run / 'screen/inputs/corpus.json')
    selected = forecasts['pairs']
    require(selected == picks['pairs'], 'Packet and enumeration differ')
    model, reduced = (pool['models'][m] for m in ('pairwise', 'candidate'))
    idx = model['names'].index('log_han_count')
    require(model.keys() == reduced.keys() and all(model[k] == reduced[k] for k in model if k != 'weights'),
            'Non-weight model parameter changed')
    require([v/2 if j == idx else v for j,v in enumerate(model['weights'])] == reduced['weights'],
            'Expected exactly one coefficient to be halved')
    rows = {r['id']: r for r in pool['predictions']}
    require(set(rows) == {r['id'] for r in corpus if r['target']}, 'Pool and source targets differ')
    for r in rows.values():
        d = -model['weights'][idx] / 2 * (log(r['han_count']) - model['means'][idx]) / model['scales'][idx]
        v = r['predictions']
        require(isclose(v['candidate'] - v['pairwise'], d, abs_tol=1e-10) and v['always_6'] == 6,
                'Replay of the change using character count failed')
    counts, exclusions = {}, read(run / 'audit/source-exclusions.json')['exclude_period_pairs']
    cap = 4
    coverage = {}
    for w in works:
        wid = w['work_id']
        group = [r for r in rows.values() if r['work_id'] == wid]
        edges = set()
        for a,b in combinations(group, 2):
            va, vb = a['predictions'], b['predictions']
            old, new = va['pairwise'] - vb['pairwise'], va['candidate'] - vb['candidate']
            if (old > 1e-10 and new < -1e-10) or (new > 1e-10 and old < -1e-10):
                edges.add((a['id'], b['id']) if new > 0 else (b['id'], a['id']))
        listing = picks['by_work'][wid]
        require(len(edges) == len(listing['all_reversals']) and edges == set(map(tuple,listing['all_reversals'])),
                'Recount of all strict reversal edges failed')
        chosen = list(map(tuple,listing['capped_disjoint']))
        require(set(chosen) <= edges and len(set(x for e in chosen for x in e)) == len(chosen)*2,
                'Invalid disjoint selection')
        require(len(chosen) <= cap and (len(chosen) == cap or
                not has_matching([frozenset(e) for e in edges],len(chosen)+1)), 'Larger matching exists')
        counts[wid] = len(chosen)
        coverage[wid] = {'period_pair':w['period_pair'], 'genre':w['genre'], 'eligible':len(group),
                         'possible_pairs':len(group)*(len(group)-1)//2, 'strict_flips':len(edges)}
    for w in works:
        block, wid = w['period_pair'], w['work_id']
        expected = block not in exclusions and all(counts[b['work_id']] for b in works if b['period_pair']==block)
        pred = [(p['left_id'],p['right_id']) for p in selected if p['work_id'] == wid]
        require(pred == (list(map(tuple,picks['by_work'][wid]['capped_disjoint'])) if expected else []),
                'An expected eligible source block or challenge pair was lost')
        coverage[wid]['selected'] = len(pred)
        coverage[wid]['source_excluded'] = block in exclusions
    data = {'forecast_sha256':sha256((results/'forecasts.json').read_bytes()).hexdigest(),
            'screened_works':len(works), 'screened_rows':len(corpus), 'eligible':len(rows),
            'selected_pairs':len(selected),'works':coverage}
    path = results / 'length-screen-check.json'
    payload = json.dumps(data, indent=2, ensure_ascii=False) + '\n'
    if path.exists():
        require(path.read_text() == payload, 'Recount changed on replay')
    else:
        with path.open('x') as out:
            out.write(payload)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    verify(parser.parse_args().run)
