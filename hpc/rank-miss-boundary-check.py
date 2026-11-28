"""Independently reconstruct the semicolon forecast and recount both editorial readings."""

import argparse
from collections import Counter, defaultdict
import importlib.util
import json
import math
import os
from pathlib import Path
import re
from statistics import fmean
from tempfile import NamedTemporaryFile
from unicodedata import name as unicode_name


METHODS = ('candidate', 'pairwise', 'current', 'always_6')
SEALS = {
    'seals/pre-reading.sha256': 'd22887e2de3d7b44c90bd349769211bbeb8f248a6afee3406f927bfef4557382',
    'seals/boundary-pre-join.sha256': '9310cfb20546eef74c90325587d7182f68c185eacb6917eac320e55b82e74143',
}
OLD_RELEASE = 'a77faa1e5b41cfa3edecbe6c652e50523a9e38c1a54b090f02f94ef8040a530d'
STRICT_EXCLUSIONS = {3, 12, 14, 15}
BREAKS = re.compile(r"""[，,；;：:。.!！?？「」『』“”"‘’\n]""")
OUTCOMES = {-1: 'losses', 0: 'ties', 1: 'wins'}


def check_seal(audit, base, filename, pinned):
    path = base / filename
    audit.check(audit.digest(path) == pinned, f'Seal changed: {filename}')
    for line in path.read_text().splitlines():
        checksum, entry = line.split(maxsplit=1)
        audit.check(audit.digest(base / entry) == checksum, f'Sealed file changed: {entry}')


def group_sizes(text):
    groups = []
    for part in BREAKS.split(text):
        length = sum(ch == '〇' or unicode_name(ch, '').startswith(
            ('CJK UNIFIED IDEOGRAPH-', 'CJK COMPATIBILITY IDEOGRAPH-')) for ch in part)
        if length:
            groups.append(length)
    return groups


def substitute(text, model):
    sides = re.split('[；;]', text)
    if len(sides) != 2:
        return None
    left, right = map(group_sizes, sides)
    if not left or not right or len(left) == len(right):
        return None
    sizes = left + right
    half = len(sizes) // 2
    old = None
    if len(sizes) % 2 == 0:
        halves = list(zip(sizes[:half], sizes[half:]))
        old = sum(min(p) for p in halves) / sum(max(p) for p in halves)
    nleft, nright = sum(left), sum(right)
    new = min(nleft, nright) / max(nleft, nright)
    j = model['names'].index('internal_arm_balance')
    previous = model['means'][j] if old is None else old
    delta = (new - previous) * model['weights'][j] / model['scales'][j]
    return dict(counts=[len(left), len(right)], lengths=[nleft, nright], old=old, new=new, delta=delta)


def forecast_rows(audit, cohort, official, base, supplemental):
    originals = audit.index(base['predictions'])
    updates = audit.index(supplemental['predictions'])
    target = audit.index([r for r in audit.read(cohort / 'inputs/corpus.json') if r['target']])
    audit.check(originals.keys() == target.keys() == updates.keys(), 'Boundary roster mismatch')
    for key, row in updates.items():
        orig = originals[key]
        vals = row['predictions']
        audit.check(all(row[k] == orig[k] == target[key][k] for k in ('work_id', 'author', 'genre')),
                    f'Changed identity at {key}')
        audit.check(set(vals) == set(METHODS) and all(math.isfinite(v) for v in vals.values())
                    and all(vals[k] == orig['predictions'][k] for k in METHODS[1:]),
                    f'Changed baseline or invalid utility at {key}')
        move = substitute(target[key]['text'], base['models']['pairwise'])
        saved = row['boundary_change']
        audit.check((move is None) == (saved is None), f'Changed semicolon eligibility at {key}')
        if move is not None:
            audit.check(all(move[k] == saved[k] for k in ('counts', 'lengths'))
                        and all(audit.same(move[k], saved[k]) for k in ('old', 'new', 'delta')),
                        f'Different boundary calculation at {key}')
        expected = vals['pairwise'] + (move['delta'] if move is not None else 0.)
        audit.check(expected == vals['candidate'], f'Different boundary score at {key}')
    audit.check(supplemental['original_forecast'] == audit.digest(official), 'Original forecast mismatch')
    return updates


def coverage(rows):
    applicable = [r['id'] for r in rows if r['boundary_change'] is not None]
    changed = [r['id'] for r in rows if r['predictions']['candidate'] != r['predictions']['pairwise']]
    return dict(targets=len(rows), applicable=len(applicable), changed_scores=len(changed),
                changed_ids=sorted(changed))


def recount(audit, rows, grades, lower, official, discovery):
    verified_methods = METHODS[1:] if discovery else METHODS
    blocks = defaultdict(list)
    for r in rows:
        blocks[r['work_id']].append(r)
    per_work = audit.index(official['per_work'], 'work_id')
    audit.check(per_work.keys() == blocks.keys(), 'Work roster mismatch')
    totals = {m: Counter() for m in METHODS}
    rates = defaultdict(list)
    changes, transitions = [], Counter()
    n_seven = n_eligible_seven = n_pairs = exposed = 0
    for wid, block in sorted(blocks.items()):
        high = [r for r in block if grades[r['id']] == 7]
        low = [r for r in block if grades[r['id']] in lower]
        n = len(high) * len(low)
        saved = per_work[wid]
        audit.check((len(block), len(high), len(low), n) ==
                    tuple(saved[k] for k in ('targets','sevens','lower','pairs')), f'Wrong denominator for {wid}')
        n_seven += len(high)
        n_eligible_seven += len(high) if n else 0
        n_pairs += n
        counts = {m:Counter() for m in METHODS}
        for a in high:
            for b in low:
                signs = {}
                for m in METHODS:
                    x, y = a['predictions'][m], b['predictions'][m]
                    signs[m] = (x > y) - (x < y)
                    counts[m][OUTCOMES[signs[m]]] += 1
                before, after = signs['pairwise'], signs['candidate']
                transitions[f'{OUTCOMES[before]}_to_{OUTCOMES[after]}'] += 1
                exposed += any(r['predictions']['pairwise'] != r['predictions']['candidate'] for r in (a, b))
                if before != after:
                    changes.append(dict(work_id=wid, genre=a['genre'], seven_id=a['id'], lower_id=b['id'],
                                        lower_grade=grades[b['id']], signs=signs))
        for m, c in counts.items():
            totals[m].update(c)
            rate = (c['wins'] + .5*c['ties']) / n if n else None
            if n:
                rates[m].append(rate)
            if m in verified_methods:
                s = saved['methods'][m]
                audit.check(all(c[k] == s[k] for k in OUTCOMES.values()) and audit.same(rate,s['concordance']),
                            f'Different {wid} results for {m}')
    denominator = (len(blocks), len(rows), n_seven, n_eligible_seven, len(rates['candidate']), n_pairs)
    audit.check(denominator == tuple(official[k] for k in
                ('works','targets','sevens','eligible_sevens','eligible_works','pairs')), 'Wrong aggregate denominator')
    methods = {}
    for m, c in totals.items():
        calc = {k:c[k] for k in OUTCOMES.values()}
        calc.update(work_equal_concordance=fmean(rates[m]) if rates[m] else None,
                    pair_pooled_concordance=(c['wins']+.5*c['ties']) / n_pairs if n_pairs else None)
        if m in verified_methods:
            audit.check(all(audit.same(v, official['methods'][m][k]) for k,v in calc.items()),
                        f'Different aggregate for {m}')
        methods[m] = calc
    pivot = 'pairwise' if discovery else 'candidate'
    for comparator, record in official['paired'].items():
        deltas = [a-b for a,b in zip(rates[pivot],rates[comparator],strict=True)]
        audit.check(audit.same(fmean(deltas) if deltas else None, record['difference']),
                    f'Different paired gain against {comparator}')
    gains = sum(c['signs']['candidate'] > c['signs']['pairwise'] for c in changes)
    return dict(informative_works=len(rates['candidate']), pairs=n_pairs,
                pairs_with_a_changed_score=exposed, order_changes=len(changes), gains=gains,
                losses=len(changes)-gains, unchanged=n_pairs-len(changes),
                transitions=dict(sorted(transitions.items())), changed_pairs=changes, methods=methods)


def main(root, run):
    # Reuse only the independent packet/grade verification routines. Rebuild all scores
    # affected by the intervention and all ranking comparisons with this script.
    helper = run / 'code/hpc/within-work-rank-summary.py'
    spec = importlib.util.spec_from_file_location('rank_packet_audit', helper)
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    for path, sha in SEALS.items():
        check_seal(audit, run, path, sha)
    previous = root / 'results/rank-replication-u1tb9xkg'
    check_seal(audit, previous, 'seals/release.sha256', OLD_RELEASE)
    result = {'forecast_seals': SEALS, 'discovery_release_seal': OLD_RELEASE, 'cohorts': {}}
    results = run / 'results'
    fresh_evaluation = audit.read(results / 'boundary-evaluation.json')
    for discovery, cohort, filename in [(True, previous, 'boundary-discovery.json'),
                                        (False, run, 'boundary-forecasts.json')]:
        original = cohort / 'results/forecasts.json'
        base = audit.read(original)
        audit.METHODS = METHODS[1:] if discovery else METHODS
        _, _, _, packet, key, _ = audit.source_packet(cohort, base)
        supplementary = audit.read(results / filename)
        updates = forecast_rows(audit, cohort, original, base, supplementary)
        agreement = audit.read(cohort / 'results/reading-agreement.json')
        audit.check(agreement['forecasts_sha256'] == audit.digest(original)
                    and agreement['packet_sha256'] == audit.digest(cohort / 'inputs/reading.json'),
                    'Different original blinded scoring packet')
        sources = audit.index(audit.read(cohort / 'inputs/sources.json')['works'], 'work_id')
        grades = {}
        old_evals = {}
        for role, suffix in [('primary',''), ('second','-second')]:
            grades[role] = audit.checked_grades(cohort, packet, key, role, suffix, agreement)
            if discovery:
                old_evals[role] = audit.read(cohort / f'results/evaluation{suffix}.json')['groups']
        for subset, excluded in ([('discovery', set())] if discovery else
                                 [('full',set()), ('strict',STRICT_EXCLUSIONS)]):
            included = {k for k,w in sources.items() if w['period_pair'] not in excluded}
            rows = [r for r in updates.values() if r['work_id'] in included]
            audit.check(len(included) == 32-2*len(excluded) and len(rows) == 8*len(included), 'Subset size mismatch')
            series = dict(excluded_period_pairs=sorted(excluded), forecast_sha256=audit.digest(results/filename),
                          coverage={}, primary={}, second={})
            for genre in ('all','fu','prose'):
                group = [r for r in rows if genre == 'all' or r['genre'] == genre]
                series['coverage'][genre] = coverage(group)
                for role, labels in grades.items():
                    off = old_evals[role] if discovery else fresh_evaluation[f'{subset}-{role}']
                    series[role][genre] = {name:recount(audit,group,labels,lower,off[genre][name],discovery)
                                           for name, lower in audit.ENDPOINTS.items()}
            result['cohorts'][subset] = series
    data = (json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode()
    output = results/'boundary-check.json'
    with NamedTemporaryFile(dir=results) as tmp:
        tmp.write(data)
        tmp.flush()
        try:
            os.link(tmp.name, output)
        except FileExistsError:
            audit.check(output.read_bytes() == data, 'Different verification result already exists')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    main(args.root, args.run)
