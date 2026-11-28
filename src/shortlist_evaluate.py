"""Test sealed close-reading and numerical nominations against independent written judgments."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
from math import comb, isfinite
from pathlib import Path
from statistics import fmean

import numpy as np

from .quantitative_ending_functions import check, digest, read
from .written_rhyme_readers import join, read_judgments, verify_inputs
from .yu_review_baseline import save_sealed


METHODS = ('close', 'numerical', 'same_capacity')
ROLES = ('primary', 'second')
GENRES = ('fu', 'prose', 'all')
CUTOFF = 6.5
SIX_MARGIN = .10
DRAWS = 10000
SEED = 20261128


def keyed(rows):
    table = {r['id']: r for r in rows}
    check(len(table) == len(rows), 'Duplicate sentence ID')
    return table


def fraction(n, d):
    return n / d if d else None


def mcnemar(a_only, b_only):
    """Exact two-sided conditional binomial test on discordant sentences, pooled."""
    n = a_only + b_only
    tail = sum(comb(n, k) for k in range(min(a_only, b_only) + 1))
    return min(1., 2 * tail / (2 ** n))


def capacity(rows):
    """Match the close reader's quota in each work using descending unrounded score."""
    groups = defaultdict(list)
    for r in rows:
        groups[r['work_id']].append(r)
    chosen = set()
    for group in groups.values():
        n = sum(r['close'] for r in group)
        ordered = sorted(group, key=lambda r: (-r['numerical_score'], r['id']))
        chosen.update(r['id'] for r in ordered[:n])
    return chosen


def submissions(run):
    paths = {role: Path((run/'readers'/f'{role}.path').read_text().strip())/'ratings.tsv'
             for role in ('close', *ROLES)}
    for a, b in combinations(paths.values(), 2):
        check(not a.samefile(b), 'Nominating and reference readers must use independent submissions')
    return paths


def load_calls(run):
    inputs, results = run/'inputs', run/'results'
    verify_inputs(inputs)
    forecasts = read(results/'forecasts.json')
    check(forecasts['hashes']['corpus'] == digest(inputs/'corpus.json'), 'Changed forecast corpus')
    scores = keyed(forecasts['predictions'])
    nominations = keyed(read(results/'shortlist.json')['predictions'])
    targets = keyed([r for r in read(inputs/'corpus.json') if r['target']])
    check(targets.keys() == scores.keys() == nominations.keys() and targets, 'Incomplete nomination roster')
    works = read(inputs/'sources.json')['works']
    source = {w['work_id']:w for w in works}
    check(len(source) == len(works) and set(source) == {r['work_id'] for r in targets.values()},
          'Incomplete matched-work roster')
    blocks = defaultdict(list)
    for w in works:
        blocks[w['period_pair']].append(w['genre'])
    check(all(sorted(gn) == ['fu','prose'] for gn in blocks.values()),
          'Period matches must each have one rhapsody and one prose work')
    records = []
    for i, t in targets.items():
        a, b = scores[i], nominations[i]
        w = source[t['work_id']]
        check(a['work_id'] == b['work_id'] == t['work_id'] and
              a['genre'] == b['genre'] == t['genre'] == w['genre'], 'Changed work or genre')
        value = a['predictions']['current']
        grade = b['close_score']
        check(isfinite(value) and value == b['numerical_score'] and
              type(grade) is int and grade in range(1, 8), 'Invalid numerical or close-reading grade')
        check(b['close_selected'] is (grade == 7) and b['numerical_selected'] is (value >= CUTOFF),
              'Saved nomination differs from its declared cutoff')
        records.append(dict(id=i, work_id=w['work_id'], period_pair=w['period_pair'], genre=w['genre'],
                            numerical_score=value, close_score=grade, close=(grade == 7),
                            numerical=(value >= CUTOFF)))
    matched = capacity(records)
    return [dict(r, same_capacity=r['id'] in matched) for r in records]


def endpoint(rows, grade, block_ids, draws):
    cohort = [r for r in rows if r['grade'] == grade]
    grouped = defaultdict(list)
    for r in cohort:
        grouped[r['work_id']].append(r)
    rates = {w:[fmean(r[m] for r in members) for m in METHODS] for w, members in grouped.items()}
    mean = {m:fmean(v[j] for v in rates.values()) if rates else None for j,m in enumerate(METHODS)}
    block_n = np.zeros(len(block_ids), dtype=int)
    block_rates = np.zeros((len(block_ids), len(METHODS)))
    for w, group in grouped.items():
        i = block_ids.index(group[0]['period_pair'])
        block_n[i] += 1
        block_rates[i] += rates[w]
    denominator = block_n[draws].sum(axis=1)
    keep = denominator > 0
    good_blocks = int(np.count_nonzero(block_n))
    sample = block_rates[draws[keep]].sum(axis=1) / denominator[keep,None]
    comparisons = {}
    for j, m in enumerate(METHODS[1:], 1):
        a, b = sum(r['close'] and not r[m] for r in cohort), sum(r[m] and not r['close'] for r in cohort)
        comparisons[m] = dict(difference=mean['close']-mean[m] if cohort else None,
                              paired_95=np.quantile(sample[:,0]-sample[:,j], [.025,.975]).tolist()
                              if good_blocks >= 2 else None, close_only=a, comparator_only=b,
                              exact_mcnemar_two_sided=mcnemar(a,b) if cohort else None)
    return dict(reference_grade=grade, reference_n=len(cohort), eligible_works=len(grouped),
                eligible_blocks=good_blocks, valid_draws=int(keep.sum()), work_equal=mean, paired=comparisons,
                per_work={w:dict(n=len(grouped[w]), rates=dict(zip(METHODS,v))) for w,v in rates.items()})


def analyze(rows, draws=DRAWS):
    blocks = sorted({r['period_pair'] for r in rows})
    sampled = np.random.default_rng(SEED).integers(len(blocks), size=(draws, len(blocks)))
    hist = Counter(r['grade'] for r in rows)
    methods = {}
    for m in METHODS:
        picked = [r for r in rows if r[m]]
        by_grade = Counter(r['grade'] for r in picked)
        methods[m] = dict(nominated=len(picked), hits_7=by_grade[7], promoted_6=by_grade[6],
                          promoted_1_to_5=sum(by_grade[g] for g in range(1,6)),
                          pooled_recall_7=fraction(by_grade[7],hist[7]),
                          pooled_promotion_6=fraction(by_grade[6],hist[6]),
                          precision=fraction(by_grade[7],len(picked)), nomination_rate=len(picked)/len(rows),
                          nominated_by_grade={str(g):by_grade[g] for g in range(1,8)})
    return dict(sentences=len(rows), works=len({r['work_id'] for r in rows}), period_pairs=len(blocks),
                reference_histogram={str(g):hist[g] for g in range(1,8)}, methods=methods,
                seven_recall=endpoint(rows,7,blocks,sampled), six_promotion=endpoint(rows,6,blocks,sampled))


def criterion(group):
    recall, promo = group['seven_recall'], group['six_promotion']
    lo = recall['paired']['numerical']['paired_95']
    hi = promo['paired']['numerical']['paired_95']
    gates = dict(informative_works=min(recall['eligible_works'],promo['eligible_works']) >= 2,
                 superior_seven_recall=bool(lo and lo[0] > 0),
                 six_promotion_within_margin=bool(hi and hi[1] <= SIX_MARGIN + 1e-12))
    return {'criteria':gates, 'passes':all(gates.values())}


def aligned_grades(run, folder, path, rows):
    """Join an original anonymous submission and check every quoted item against source text."""
    packet_rows = read(folder/'reading.json')
    pkt = {r['blind_id']:r for r in packet_rows}
    key = read(folder/'reader-key.json')
    check(len(pkt) == len(packet_rows) and pkt.keys() == key.keys() and len(key) == len(rows)
          and set(key.values()) == rows.keys() and all(pkt[b]['text'] == rows[i]['text'] for b,i in key.items()),
          'Reader packet or crosswalk differs from the target text')
    return keyed(list(read_judgments(path,pkt,key).values()))


def evaluate(run):
    inputs, results = run/'inputs', run/'results'
    calls = load_calls(run)
    paths = submissions(run)
    targets = keyed([r for r in read(inputs/'corpus.json') if r['target']])
    close = aligned_grades(run,run/'close',paths['close'],targets)
    check(all(close[r['id']]['score'] == r['close_score'] for r in calls), 'Sealed close scores changed')
    join(run)
    roles = {}
    references = {}
    for role, file in zip(ROLES,('ratings.json','ratings-second.json')):
        labels = keyed(read(inputs/file))
        references[role] = {r['id'] for r in labels.values() if r['score'] == 7}
        rows = [dict(r, grade=labels[r['id']]['score']) for r in calls]
        groups = {g:analyze([r for r in rows if g == 'all' or r['genre'] == g]) for g in GENRES}
        roles[role] = {'groups':groups, 'decision':criterion(groups['fu'])}
    hashes = {role:digest(p) for role,p in paths.items()}
    hashes.update(forecast=digest(results/'forecasts.json'), shortlist=digest(results/'shortlist.json'),
                  source=digest(inputs/'source-seal.json'), close_packet=digest(run/'close/reading.json'),
                  close_key=digest(run/'close/reader-key.json'))
    shared = references['primary'] & references['second']
    both = {g:sum(r['id'] in shared for r in calls if r['genre'] == g or g=='all') for g in GENRES}
    counts = {'readers':roles, 'meets_primary_criteria':roles['primary']['decision']['passes'],
              'grade_6_margin':SIX_MARGIN, 'bootstrap_draws':DRAWS, 'bootstrap_seed':SEED,
              'reading_agreement':read(results/'reading-agreement.json')['agreement'], 'common_7s':both,
              'hashes':hashes}
    save_sealed(results/'shortlist-evaluation.json', counts)
    return counts


def verify(run):
    """Independent grade/nomination recount, including paired whole-block percentiles."""
    inputs, results = run/'inputs', run/'results'
    records = keyed([r for r in read(inputs/'corpus.json') if r['target']])
    score = keyed(read(results/'forecasts.json')['predictions'])
    ref = read(results/'shortlist-evaluation.json')
    shortlist = read(results/'shortlist.json')
    declared = keyed(shortlist['predictions'])
    check(records.keys() == score.keys() == declared.keys(), 'Prediction and target rosters differ')
    paths = submissions(run)
    for name, path in {'forecasts':results/'forecasts.json', 'corpus':inputs/'corpus.json',
                       'source_seal':inputs/'source-seal.json', 'close_packet':run/'close/reading.json',
                       'close_key':run/'close/reader-key.json', 'close_tsv':paths['close'],
                       'reference_packet':inputs/'reading.json','reference_key':inputs/'reader-key.json'}.items():
        check(shortlist['hashes'][name] == digest(path), f'Changed pre-reference nominee input {name}')
    for name, path in {**paths, 'forecast':results/'forecasts.json','shortlist':results/'shortlist.json',
                       'source':inputs/'source-seal.json','close_packet':run/'close/reading.json',
                       'close_key':run/'close/reader-key.json'}.items():
        check(ref['hashes'][name] == digest(path), f'Changed evaluation input {name}')
    original = {role:aligned_grades(run,run/'close' if role == 'close' else inputs,path,records)
                for role,path in paths.items()}
    groups = defaultdict(set)
    for i,r in records.items():
        groups[r['work_id']].add(i)
    close = {i for i in records if original['close'][i]['score'] == 7}
    numerical = {i for i in records if score[i]['predictions']['current'] >= CUTOFF}
    check(close == {i for i,r in declared.items() if r['close_selected']} and
          numerical == {i for i,r in declared.items() if r['numerical_selected']}, 'Frozen calls changed')
    score_order = sorted(records, key=lambda i: (-score[i]['predictions']['current'], i))
    matched = set()
    for members in groups.values():
        matched.update([i for i in score_order if i in members][:len(members & close)])
    selections = dict(close=close, numerical=numerical, same_capacity=matched)
    sources = {w['work_id']:w for w in read(inputs/'sources.json')['works']}
    verified = {}
    for role, file in zip(ROLES,('ratings.json','ratings-second.json')):
        check(original[role] == keyed(read(inputs/file)), 'Joined ratings differ from the original submission')
        verified[role] = {}
        for genre in GENRES:
            works = {w:ids for w,ids in groups.items() if genre=='all' or sources[w]['genre']==genre}
            ids = set.union(*works.values())
            seven = {i for i in ids if original[role][i]['score']==7}
            six = {i for i in ids if original[role][i]['score']==6}
            table = ref['readers'][role]['groups'][genre]
            for m,p in selections.items():
                t = table['methods'][m]
                check([len(s) for s in (p&ids, p&seven, p&six, (p&ids)-seven-six)] ==
                      [t[k] for k in ('nominated','hits_7','promoted_6','promoted_1_to_5')], 'Incorrect case counts')
                check(t['precision'] == fraction(len(p&seven),len(p&ids)) and
                      t['pooled_recall_7'] == fraction(len(p&seven),len(seven)) and
                      t['pooled_promotion_6'] == fraction(len(p&six),len(six)), 'Incorrect pooled rates')
            for grade, eligible, metric in [(7,seven,'seven_recall'),(6,six,'six_promotion')]:
                # Reuse only random coordinates; independently calculate work contrasts and their draw multiplicities.
                t = table[metric]
                valid = [w for w,roster in works.items() if roster & eligible]
                block_ids = sorted({sources[w]['period_pair'] for w in works})
                contributors = {sources[w]['period_pair'] for w in valid}
                check((len(eligible),len(valid),len(contributors)) ==
                      (t['reference_n'],t['eligible_works'],t['eligible_blocks']), 'Incorrect denominator')
                for m,p in selections.items():
                    a = [len(works[w]&eligible&p)/len(works[w]&eligible) for w in valid]
                    check(t['work_equal'][m] == (fmean(a) if a else None), 'Incorrect equal-work rate')
                for m in METHODS[1:]:
                    pair = t['paired'][m]
                    a, b = len((close-selections[m])&eligible), len((selections[m]-close)&eligible)
                    check((a,b) == (pair['close_only'],pair['comparator_only']), 'Incorrect paired discordance')
                    if a+b:
                        probs = [comb(a+b,k) for k in range(a+b+1)]
                        exact = sum(v for v in probs if v <= comb(a+b,a)) / (2**(a+b))
                    else:
                        exact = 1. if eligible else None
                    check(exact == pair['exact_mcnemar_two_sided'], 'Incorrect exact paired test')
                    if not valid:
                        check(pair['paired_95'] is None and pair['difference'] is None, 'Empty endpoint has a result')
                        continue
                    diff = np.array([(len(works[w]&eligible&close) - len(works[w]&eligible&selections[m]))
                                     /len(works[w]&eligible) for w in valid])
                    check(abs(float(diff.mean()) - pair['difference']) < 1e-12, 'Incorrect paired difference')
                    sampled = np.random.default_rng(SEED).integers(len(block_ids),size=(DRAWS,len(block_ids)))
                    wt = np.column_stack([(sampled == block_ids.index(sources[w]['period_pair'])).sum(axis=1)
                                          for w in valid])
                    n = wt.sum(axis=1)
                    check(int((n>0).sum()) == t['valid_draws'], 'Incorrect resampling coverage')
                    if len(contributors) < 2:
                        check(pair['paired_95'] is None, 'Interval with only one informative period match')
                    else:
                        ci = np.quantile((wt[n>0] @ diff) / n[n>0], [.025,.975])
                        check(np.allclose(ci,pair['paired_95'],atol=1e-12,rtol=0), 'Incorrect paired interval')
            verified[role][genre] = {'n':len(ids), 'sevens':len(seven), 'sixes':len(six)}
    check(ref['meets_primary_criteria'] == criterion(ref['readers']['primary']['groups']['fu'])['passes'],
          'Incorrect primary decision')
    result = {'evaluation_sha256':digest(results/'shortlist-evaluation.json'), 'verified':verified}
    save_sealed(results/'shortlist-verification.json', result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=['evaluate','verify'])
    parser.add_argument('run',type=Path)
    args = parser.parse_args()
    if args.phase == 'evaluate':
        print('Primary advancement criterion',evaluate(args.run)['meets_primary_criteria'])
    else:
        print(verify(args.run)['verified'])
