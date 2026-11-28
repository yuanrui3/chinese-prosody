"""Evaluate a punctuation-based correction independently of the primary 兮 forecast."""

import argparse
from pathlib import Path
import re

from . import quantitative_editorial_context as context
from . import rank_miss_transfer as primary


def arm_change(text, model, lexicons):
    marks = list(re.finditer('[;；]', text))
    if len(marks) != 1:
        return None
    detail = context.base.measure(text, lexicons, detail=True)
    sides = [[], []]
    for end in detail['historical_endings']:
        if end['group_start_offset'] < marks[0].start() < end['offset']:
            raise ValueError('Semicolon falls inside an original punctuation group')
        side = int(end['group_start_offset'] > marks[0].start())
        sides[side].append(''.join(filter(context.base.han, end['group_text'])))
    if not all(sides) or len(sides[0]) == len(sides[1]):
        return None
    old = context.arm_balance(sides[0] + sides[1])
    lengths = [sum(map(len, s)) for s in sides]
    new = min(lengths) / max(lengths)
    idx = model['names'].index('internal_arm_balance')
    used = model['means'][idx] if old is None else old
    delta = (new - used) * model['weights'][idx] / model['scales'][idx]
    return {'counts': [len(side) for side in sides], 'lengths': lengths, 'old': old, 'new': new, 'delta': delta}


def corrected(root, corpus_dir, forecast_path):
    inputs = corpus_dir / 'inputs'
    primary.rank.verify_inputs(inputs)
    frozen = primary.read(forecast_path)
    rows = {r['id']: r for r in primary.read(inputs / 'corpus.json') if r['target']}
    lexicons, hashes = context.base.lexicon_data(root)
    if hashes != frozen['hashes']['lexicons'] or primary.digest(inputs / 'corpus.json') != frozen['hashes']['corpus']:
        raise ValueError('Changed source corpus or lexicons')
    output = []
    for row in frozen['predictions']:
        values = row['predictions']
        change = arm_change(rows[row['id']]['text'], frozen['models']['pairwise'], lexicons)
        value = values['pairwise'] if change is None else values['pairwise'] + change['delta']
        output.append({**row, 'boundary_change': change,
                       'predictions': {**values, 'candidate': value}})
    return {'original_forecast': primary.digest(forecast_path), 'code_sha256': primary.digest(Path(__file__)),
            'predictions': output}


def freeze(root, run):
    previous = root / 'results' / primary.LAST_RUN
    primary.replication.checked_json(previous / 'results/forecasts.json', primary.LAST_FORECAST_SHA, 'discovery forecasts')
    for folder, name in [(run, 'boundary-forecasts.json'), (previous, 'boundary-discovery.json')]:
        output = corrected(root, folder, folder / 'results/forecasts.json')
        primary.rank.save_sealed(run / 'results' / name, output)


def evaluate(run, gpu):
    results = run / 'results'
    frozen = primary.read(results / 'boundary-forecasts.json')
    if frozen['original_forecast'] != primary.digest(results / 'forecasts.json'):
        raise ValueError('Supplementary forecasts used a different original forecast')
    all_rows = frozen['predictions']
    sources = primary.read(run / 'inputs/sources.json')['works']
    summary = {}
    for subset, exclusions in [('full', set()), ('strict', {3, 12, 14, 15})]:
        works = {w['work_id'] for w in sources if w['period_pair'] not in exclusions}
        rows = [r for r in all_rows if r['work_id'] in works]
        ids = {r['id'] for r in rows}
        for role, file in [('primary', 'ratings.json'), ('second', 'ratings-second.json')]:
            labels = [r for r in primary.read(run / 'inputs' / file) if r['id'] in ids]
            analysis = primary.compare(rows, labels, gpu=gpu)
            summary[f'{subset}-{role}'] = analysis['groups']
    primary.rank.save_sealed(results / 'boundary-evaluation.json', summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('predict','evaluate'))
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('--gpu', action='store_true')
    args = parser.parse_args()
    if args.phase == 'predict':
        freeze(args.root, args.run)
    else:
        evaluate(args.run, args.gpu)
