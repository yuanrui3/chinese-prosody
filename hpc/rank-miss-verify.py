"""Recount the four rankings and feature-exposed pairs from the two original blind submissions."""

import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
from statistics import mean


def load_prior_verifier():
    path = Path(__file__).with_name('within-work-rank-summary.py')
    spec = importlib.util.spec_from_file_location('rank_audit', path)
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    audit.METHODS = ('candidate', 'pairwise', 'current', 'always_6')
    return audit


def recount(audit, blocks, grades, lower, official):
    totals, work_rates = {m: Counter() for m in audit.METHODS}, {m: [] for m in audit.METHODS}
    informative = exposed = changed = improved = harmed = 0
    examples = []
    for wid, rows in blocks.items():
        high = [r for r in rows if grades[r['id']] == 7]
        low = [r for r in rows if grades[r['id']] in lower]
        if not high or not low:
            continue
        informative += 1
        points = Counter()
        for a in high:
            for b in low:
                signs = {}
                for method in audit.METHODS:
                    x, y = a['predictions'][method], b['predictions'][method]
                    signs[method] = (x > y) - (x < y)
                    points[method] += (1 + signs[method]) / 2
                    totals[method][signs[method]] += 1
                if a['same_medial_xi'] != b['same_medial_xi']:
                    exposed += 1
                    examples.append([wid, a['id'], b['id'], signs['pairwise'], signs['candidate']])
                if signs['pairwise'] != signs['candidate']:
                    audit.check(a['same_medial_xi'] != b['same_medial_xi'], 'Unexposed pair changed order')
                    changed += 1
                    improved += signs['candidate'] > signs['pairwise']
                    harmed += signs['candidate'] < signs['pairwise']
        for m in audit.METHODS:
            work_rates[m].append(points[m] / (len(high) * len(low)))
    n = sum(totals['candidate'].values())
    audit.check((informative, n) == (official['eligible_works'], official['pairs']), 'Wrong denominator')
    for method, results in totals.items():
        rates = work_rates[method]
        record = official['methods'][method]
        audit.check(tuple(results[x] for x in (1, 0, -1)) == tuple(record[k] for k in ('wins','ties','losses')),
                    f'Incorrect pair counts for {method}')
        audit.check(audit.same(mean(rates) if rates else None, record['work_equal_concordance']),
                    f'Incorrect work-average for {method}')
        if method != 'candidate':
            diffs = [x-y for x,y in zip(work_rates['candidate'], rates)]
            audit.check(audit.same(mean(diffs) if diffs else None, official['paired'][method]['difference']),
                        f'Incorrect paired difference for {method}')
    return dict(works=informative, pairs=n, exposed=exposed, changed=changed, improved=improved,
                harmed=harmed, exposed_pair_ids=examples, methods=official['methods'],
                intervals=official['paired'], shuffle=official['shuffle'])


def main(run):
    audit = load_prior_verifier()
    results = run / 'results'
    forecast = audit.read(results / 'forecasts.json')
    rows, blocks, _, packet, key, source = audit.source_packet(run, forecast)
    audit.check(len(rows) == 256 and len(blocks) == 32 and source['period_pairs'] == 16,
                'Unexpected cohort size')
    beta = forecast['training']['coefficient']
    for r in rows.values():
        v = r['predictions']
        audit.check(r['same_medial_xi'] in (0, 1) and
                    v['candidate'] == v['pairwise'] + beta * r['same_medial_xi'], 'Changed offset')
    agreement = audit.read(results / 'reading-agreement.json')
    audit.check(agreement['forecasts_sha256'] == audit.digest(results / 'forecasts.json') and
                agreement['packet_sha256'] == audit.digest(run / 'inputs/reading.json'), 'Changed blind packet')
    summary = {'context_rows': source['context_rows'], 'forecasts_sha256': agreement['forecasts_sha256'],
               'source_seal_sha256': source['source_seal_sha256'], 'agreement': agreement['agreement'],
               'replay': forecast['replay'], 'training': forecast['training']}
    for role, suffix in [('primary', ''), ('second', '-second')]:
        grades = audit.checked_grades(run, packet, key, role, suffix, agreement)
        analysis = audit.read(results / f'evaluation{suffix}.json')
        audit.check(analysis['hashes']['forecast'] == agreement['forecasts_sha256'] and
                    analysis['hashes']['ratings'] == audit.digest(run / f'inputs/ratings{suffix}.json'),
                    'Evaluation used different forecasts or grades')
        summary[role] = {'decision': analysis['decision']}
        for genre in ('fu', 'prose', 'all'):
            subgroup = {wid: v for wid, v in blocks.items() if genre == 'all' or v[0]['genre'] == genre}
            counts = {}
            for endpoint, lower in audit.ENDPOINTS.items():
                counts[endpoint] = recount(audit, subgroup, grades, lower, analysis['groups'][genre][endpoint])
            summary[role][genre] = counts
    text = json.dumps(summary, ensure_ascii=False, allow_nan=False, indent=2) + '\n'
    path = results / 'verification.json'
    if path.exists():
        audit.check(path.read_text() == text, 'Verification changed on replay')
    else:
        with path.open('x') as out:
            out.write(text)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    main(parser.parse_args().run)
