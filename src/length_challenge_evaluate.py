"""Score only the sealed, disjoint pairs on which reducing the length weight reverses a rank."""

import argparse
from collections import Counter, defaultdict
from itertools import product
from math import fsum, isclose, isfinite, lcm
from pathlib import Path

import numpy as np

from .quantitative_ending_functions import check, digest, read
from .written_rhyme_readers import join, read_judgments, verify_inputs
from .yu_review_baseline import save_sealed

METHODS = ('candidate', 'pairwise', 'current', 'always_6')
ENDPOINTS = ('seven_vs_six', 'seven_vs_five', 'all_unequal')
GENRES = ('fu', 'prose', 'all')
ROLES = {'primary': 'ratings.json', 'second': 'ratings-second.json'}
DRAWS = 10000
SEED = 20261128


def direction(a, b):
    return int(a > b) - int(a < b)


def index(rows, key):
    lookup = {r[key]: r for r in rows}
    check(len(lookup) == len(rows), f'Duplicate {key}')
    return lookup


def validate(forecast, works):
    predictions = index(forecast['predictions'], 'id')
    pairs = index(forecast['pairs'], 'pair_id')
    source = index(works, 'work_id')
    seen = set()
    per_work = Counter()
    blocks = defaultdict(set)
    members = {}
    for key, pair in pairs.items():
        wid = pair['work_id']
        work = source[wid]
        sides = (pair['left_id'], pair['right_id'])
        check(sides[0] != sides[1] and not seen.intersection(sides), f'Reused sentence in {key}')
        check(pair['genre'] == work['genre'] in ('fu', 'prose') and pair['period_pair'] == work['period_pair'],
              f'Mismatched source block for {key}')
        seen.update(sides)
        per_work[wid] += 1
        blocks[pair['period_pair']].add((wid, pair['genre']))
        for i in sides:
            row = predictions[i]
            v = row['predictions']
            check(row['genre'] == pair['genre'] and row['work_id'] == wid and set(v) == set(METHODS)
                  and all(isfinite(x) for x in v.values()) and v['always_6'] == 6, f'Invalid forecast for {i}')
        a, b = [predictions[i]['predictions'] for i in sides]
        signs = {m: direction(a[m], b[m]) for m in METHODS}
        check(signs['candidate'] == 1 and signs['pairwise'] == -1, f'Missing oriented strict reversal for {key}')
        members[key] = {**pair, 'forecast_signs': signs}
    check(max(per_work.values(), default=0) <= 4, 'More than four disjoint pairs in a work')
    check(all(len(s) == 2 and {g for _, g in s} == {'fu', 'prose'} for s in blocks.values()),
          'A selected period match lacks a companion genre')
    return members, seen


def qualify(pair, name):
    a, b = pair['grades']
    if name == 'all_unequal':
        return a != b
    return {a, b} == {7, 6 if name == 'seven_vs_six' else 5}


def swap_tail(weighted_signs):
    """Exact right-tail probability from all independent swaps of the two labels in each pair."""
    observed = sum(weighted_signs)
    dist = Counter({0: 1})
    for weight in map(abs, filter(None, weighted_signs)):
        nxt = Counter()
        for value, ways in dist.items():
            nxt[value + weight] += ways
            nxt[value - weight] += ways
        dist = nxt
    denominator = sum(dist.values())
    tail = sum(ways for value, ways in dist.items() if value >= observed)
    return {'one_sided_p': tail / denominator, 'nonzero_swaps': sum(v != 0 for v in weighted_signs),
            'tail_orientations': tail, 'distinct_flip_assignments': denominator}


def work_bootstrap(work_ids, work_rates, selected, seed, draws):
    # Retain even uninformative matched pairs in the sampling frame. Both genres in a
    # sampled period match always receive the same draw multiplicity.
    work_block = {r['work_id']: r['period_pair'] for r in selected}
    block_ids = sorted(set(work_block.values()))
    if not work_ids:
        return {}, 0, 0
    valid_blocks = {work_block[w] for w in work_ids}
    sums = np.zeros((len(block_ids), len(METHODS)))
    number = np.zeros(len(block_ids), dtype=int)
    block_index = {b: i for i, b in enumerate(block_ids)}
    for wid, rate in zip(work_ids, work_rates, strict=True):
        i = block_index[work_block[wid]]
        sums[i] += rate
        number[i] += 1
    rng = np.random.default_rng(seed)
    sampled = rng.integers(len(block_ids), size=(draws, len(block_ids)))
    denom = number[sampled].sum(axis=1)
    keep = denom > 0
    averages = sums[sampled[keep]].sum(axis=1) / denom[keep, None]
    intervals = {}
    for j, m in enumerate(METHODS[1:], 1):
        intervals[m] = (np.quantile(averages[:, 0] - averages[:, j], [.025, .975]).tolist()
                        if len(valid_blocks) >= 2 and keep.any() else None)
    return intervals, int(keep.sum()), len(valid_blocks)


def endpoint(selected, name, seed, draws):
    pairs = [p for p in selected if qualify(p, name)]
    by_work = defaultdict(list)
    for p in pairs:
        by_work[p['work_id']].append(p)
    work_ids = sorted(by_work)
    common = lcm(*(len(v) for v in by_work.values()))
    weighted = {m: [] for m in METHODS}
    totals = {m: Counter() for m in METHODS}
    bywork = {}
    for w in work_ids:
        group = by_work[w]
        bywork[w] = {'pairs': len(group), 'methods': {}}
        for m in METHODS:
            signs = [p['judgment_sign'] * p['forecast_signs'][m] for p in group]
            totals[m].update(signs)
            bywork[w]['methods'][m] = (sum(signs) / len(group) + 1) / 2
            weighted[m].extend(sign * (common // len(group)) for sign in signs)
    work_rates = [[bywork[w]['methods'][m] for m in METHODS] for w in work_ids]
    intervals, kept, informative_blocks = work_bootstrap(work_ids, work_rates, selected, seed, draws)
    metrics, paired = {}, {}
    for j, m in enumerate(METHODS):
        c = totals[m]
        avg = fsum(r[j] for r in work_rates) / len(work_rates) if pairs else None
        metrics[m] = {'work_equal_concordance': avg,
                      'pooled_concordance': (c[1] + .5 * c[0]) / len(pairs) if pairs else None,
                      'wins': c[1], 'ties': c[0], 'losses': c[-1],
                      'conditional_swap_test': swap_tail(weighted[m]) if pairs else None}
        if j:
            difference = metrics['candidate']['work_equal_concordance'] - avg if pairs else None
            delta = [a-b for a,b in zip(weighted['candidate'], weighted[m], strict=True)]
            paired[m] = {'difference': difference, 'paired_95': intervals.get(m),
                         'conditional_swap_test': swap_tail(delta) if pairs else None}
    return {'selected_pairs': len(selected), 'selected_works': len({p['work_id'] for p in selected}),
            'pairs': len(pairs), 'eligible_works': len(work_ids), 'eligible_period_pairs': informative_blocks,
            'equal_grade_pairs': sum(p['judgment_sign'] == 0 for p in selected),
            'ineligible_pairs': len(selected)-len(pairs), 'valid_bootstraps': kept, 'bootstrap_seed': seed,
            'methods': metrics, 'paired': paired, 'per_work': bywork,
            'pair_ids': [p['pair_id'] for p in pairs]}


def compare(members, grades, draws=DRAWS):
    rows = []
    for p in members.values():
        a, b = grades[p['left_id']], grades[p['right_id']]
        check(all(type(x) is int and 1 <= x <= 7 for x in (a,b)), 'A grade is outside 1–7')
        rows.append({**p, 'grades': [a, b], 'judgment_sign': direction(a,b)})
    groups = {}
    for i, genre in enumerate(GENRES):
        selected = [p for p in rows if genre == 'all' or p['genre'] == genre]
        groups[genre] = {name: endpoint(selected, name, SEED + 10*i + j, draws)
                         for j, name in enumerate(ENDPOINTS)}
    primary = groups['fu']['seven_vs_six']
    passes = primary['eligible_works'] >= 2 and all(v['paired_95'] and v['paired_95'][0] > 0
                                                     for v in primary['paired'].values())
    return {'groups': groups, 'pairs': rows, 'meets_primary_criteria': bool(passes)}


def agree_on_pairs(members, grades):
    counts = {}
    for genre in GENRES:
        pairs = [p for p in members.values() if genre == 'all' or p['genre'] == genre]
        both = same = primary_only = second_only = 0
        for p in pairs:
            orientations = []
            for role in ROLES:
                g = grades[role]
                a, b = g[p['left_id']], g[p['right_id']]
                orientations.append(direction(a,b) if {a,b} == {7,6} else 0)
            if all(orientations):
                both += 1
                same += orientations[0] == orientations[1]
            elif orientations[0]:
                primary_only += 1
            elif orientations[1]:
                second_only += 1
        counts[genre] = {'both_eligible': both, 'both_same_orientation': same,
                         'primary_only': primary_only, 'second_only': second_only}
    return counts


def evaluate(run):
    inputs, results = run/'inputs', run/'results'
    join(run)
    f = results/'forecasts.json'
    members, ids = validate(read(f), read(inputs/'sources.json')['works'])
    packet_ids = set(read(inputs/'reader-key.json').values())
    check(ids == packet_ids, 'The set of disjoint paired endpoints differs from the masked packet')
    hashes = {'forecasts': digest(f), 'packet': digest(inputs/'reading.json'),
              'source': digest(inputs/'source-seal.json')}
    roles, grades = {}, {}
    for role, filename in ROLES.items():
        labels = index(read(inputs/filename), 'id')
        check(set(labels) == ids, 'Reader labels differ from selected pair endpoints')
        grades[role] = {i: row['score'] for i, row in labels.items()}
        hashes[role] = digest(inputs/filename)
        roles[role] = compare(members, grades[role])
    result = {'hashes': hashes, 'readers': roles, 'bootstrap_draws': DRAWS,
              'bootstrap_unit': 'resample whole selected matched period pairs',
              'randomization': 'exact one-sided, exchange the two grades independently within each eligible pair',
              'promotion': roles['primary']['meets_primary_criteria'],
              'agreement_on_7v6_pairs': agree_on_pairs(members, grades),
              'reading_agreement': read(results/'reading-agreement.json')['agreement']}
    save_sealed(results/'length-evaluation.json', result)
    return result


def verify(run):
    inputs, results = run/'inputs', run/'results'
    verify_inputs(inputs)
    saved = read(results/'length-evaluation.json')
    forecast = read(results/'forecasts.json')
    preds = index(forecast['predictions'], 'id')
    roster = index(forecast['pairs'], 'pair_id')
    key = read(inputs/'reader-key.json')
    packet = index(read(inputs/'reading.json'), 'blind_id')
    check(saved['hashes']['forecasts'] == digest(results/'forecasts.json')
          and saved['hashes']['source'] == digest(inputs/'source-seal.json')
          and saved['hashes']['packet'] == digest(inputs/'reading.json'), 'Changed analysis inputs')
    originals = {}
    report = {'checks': {}, 'evaluation_sha256': digest(results/'length-evaluation.json')}
    for role, filename in ROLES.items():
        path = Path((run/'readers'/f'{role}.path').read_text().strip())/'ratings.tsv'
        raw = read_judgments(path, packet, key)
        records = index(list(raw.values()), 'id')
        check(records == index(read(inputs/filename), 'id') and saved['hashes'][role] == digest(inputs/filename),
              'Grades or quotations changed after the independent reading')
        originals[role] = {i: r['score'] for i,r in records.items()}
        estim = saved['readers'][role]
        paired = index(estim['pairs'], 'pair_id')
        check(paired.keys() == roster.keys(), 'Recount found different selected pairs')
        seen = set()
        for k, p in roster.items():
            a, b = p['left_id'], p['right_id']
            check(a != b and not seen.intersection([a,b]), 'Selected pairs overlap')
            seen.update([a,b])
            check(paired[k]['grades'] == [records[a]['score'], records[b]['score']] and
                  all(preds[i]['work_id'] == p['work_id'] and preds[i]['genre'] == p['genre'] for i in (a,b)),
                  'Incorrect pair grades or work assignment')
            check(preds[a]['predictions']['candidate'] > preds[b]['predictions']['candidate'] and
                  preds[a]['predictions']['pairwise'] < preds[b]['predictions']['pairwise'],
                  'Missing frozen model reversal')
        check(seen == records.keys(), 'Recount did not use every blind rating exactly once')
        check_counts = {}
        for genre in GENRES:
            group = [p for p in roster.values() if genre == 'all' or genre == p['genre']]
            blocks = sorted({p['period_pair'] for p in group})
            check_counts[genre] = {}
            for kind in ENDPOINTS:
                table = estim['groups'][genre][kind]
                ids, points = [], defaultdict(list)
                for p in group:
                    a, b = p['left_id'], p['right_id']
                    if records[a]['score'] < records[b]['score']:
                        a,b = b,a
                    scores = (records[a]['score'], records[b]['score'])
                    wanted = {'seven_vs_six': scores == (7,6), 'seven_vs_five': scores == (7,5),
                              'all_unequal': scores[0] > scores[1]}
                    if not wanted[kind]:
                        continue
                    ids.append(p['pair_id'])
                    win = []
                    for m in METHODS:
                        hi, lo = preds[a]['predictions'][m], preds[b]['predictions'][m]
                        win.append(1. if hi > lo else 0. if hi < lo else .5)
                    points[(p['period_pair'],p['work_id'])].append(win)
                check(ids == table['pair_ids'] and len(ids) == table['pairs'] and len(group) == table['selected_pairs']
                      and len(points) == table['eligible_works'], 'Different 7-versus-lower denominator')
                check_counts[genre][kind] = [len(ids), len(points)]
                all_points = [row for work in points.values() for row in work]
                stats = table['methods']
                by_work = {k: np.mean(v, axis=0) for k,v in points.items()}
                for j, m in enumerate(METHODS):
                    a = [v[j] for v in all_points]
                    check([a.count(v) for v in [1.,.5,0.]] == [stats[m][k] for k in ['wins','ties','losses']],
                          'Wrong observed wins, ties or losses')
                    for label, correct in [('work_equal_concordance', [r[j] for r in by_work.values()]),
                                           ('pooled_concordance', a)]:
                        val = stats[m][label]
                        check(isclose(val, fsum(correct)/len(correct), abs_tol=1e-12) if correct else val is None,
                              'Wrong independent concordance')
                if not ids:
                    check(all(v['paired_95'] is None and v['difference'] is None for v in table['paired'].values()),
                          'An interval was reported without eligible comparisons')
                    continue
                for (block,wid), rates in by_work.items():
                    check(all(isclose(table['per_work'][wid]['methods'][m],rates[j],abs_tol=1e-12)
                              for j,m in enumerate(METHODS)), 'Wrong within-work rates')
                rng = np.random.default_rng(table['bootstrap_seed'])
                sampled = rng.integers(len(blocks), size=(saved['bootstrap_draws'],len(blocks)))
                # Recount each work's multiplicity directly for each entire matched-block draw.
                wt = np.column_stack([(sampled == blocks.index(b)).sum(axis=1) for b,_ in by_work])
                denom = wt.sum(axis=1)
                check(int((denom>0).sum()) == table['valid_bootstraps'], 'Wrong bootstrap coverage')
                rates = np.array(list(by_work.values()))
                draws = wt[denom>0] @ rates / denom[denom>0,None]
                for j,m in enumerate(METHODS[1:], 1):
                    record = table['paired'][m]
                    check(isclose(record['difference'], (rates[:,0]-rates[:,j]).mean(), abs_tol=1e-12),
                          'Wrong difference in work-average rates')
                    if len({b for b,_ in by_work}) < 2:
                        check(record['paired_95'] is None, 'Single-block uncertainty is not identifiable')
                    else:
                        expected = np.quantile(draws[:,0]-draws[:,j], [.025,.975])
                        check(np.allclose(expected,record['paired_95'],rtol=0,atol=1e-12), 'Incorrect paired interval')
                if kind == 'seven_vs_six' and len(ids) <= 15:
                    # Directly enumerate all grade orientations for independently checked exact p-values.
                    w = np.array([[(v-.5)/len(rows) for v in r] for rows in points.values() for r in rows])
                    trials = np.array(list(product((-1,1), repeat=len(w)))) @ w
                    observed = w.sum(axis=0)
                    for j,m in enumerate(METHODS):
                        p = float((trials[:,j] >= observed[j]-1e-12).mean())
                        check(isclose(p,stats[m]['conditional_swap_test']['one_sided_p']), 'Incorrect exact swap p')
                        if j:
                            p = float((trials[:,0]-trials[:,j] >= observed[0]-observed[j]-1e-12).mean())
                            check(isclose(p,table['paired'][m]['conditional_swap_test']['one_sided_p']),
                                  'Incorrect exact paired-difference swap p')
        report['checks'][role] = check_counts
    check(saved['agreement_on_7v6_pairs'] == agree_on_pairs(roster, originals), 'Different cross-editor pair agreement')
    for genre in GENRES:
        ids = [i for i in key.values() if genre == 'all' or preds[i]['genre'] == genre]
        delta = [abs(originals['primary'][i]-originals['second'][i]) for i in ids]
        ref = saved['reading_agreement'][genre]
        check([len(ids),delta.count(0),sum(d <= 1 for d in delta)] == [ref[k] for k in ('n','exact','within_one')],
              'Different cross-editor sentence agreement')
    save_sealed(results/'length-verification.json', report)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['evaluate','verify'])
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    if args.phase == 'evaluate':
        payload = evaluate(args.run)
        primary = payload['readers']['primary']['groups']['fu']['seven_vs_six']
        print('Primary 7-versus-6 pairs',primary['pairs'],'informative works',primary['eligible_works'])
    else:
        print(verify(args.run)['checks'])
