"""Check the predeclared period, author and genre exclusions after the blind join."""

import argparse
from pathlib import Path

from src import rank_miss_transfer as transfer


def run_analysis(run):
    inputs, results = run / 'inputs', run / 'results'
    all_works = transfer.read(inputs / 'sources.json')['works']
    predictions = transfer.read(results / 'forecasts.json')['predictions']
    breakdown = {}
    for name, excluded in [('period_and_author', {3, 12, 15}), ('strict', {3, 12, 14, 15})]:
        works = {w['work_id'] for w in all_works if w['period_pair'] not in excluded}
        subset = [p for p in predictions if p['work_id'] in works]
        ids = {p['id'] for p in subset}
        if len(works) != 2 * (16 - len(excluded)) or len(subset) != 8 * len(works):
            raise ValueError('Unexpected paired sensitivity roster')
        output = {'excluded_pairs': sorted(excluded), 'targets': len(subset), 'works': len(works)}
        for role, file in [('primary', 'ratings.json'), ('second', 'ratings-second.json')]:
            labels = [r for r in transfer.read(inputs / file) if r['id'] in ids]
            estimates = transfer.compare(subset, labels, gpu=True)
            output[role] = {'decision': estimates['decision'],
                            'fu': estimates['groups']['fu']['seven_vs_six'],
                            'prose': estimates['groups']['prose']['seven_vs_six']}
        breakdown[name] = output
    transfer.rank.save_sealed(results / 'source-sensitivity.json', breakdown)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    run_analysis(parser.parse_args().run)
