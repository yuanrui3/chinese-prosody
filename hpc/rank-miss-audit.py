"""Explain the sealed replication's within-work fu 7/6 orderings against both editorial readings.

Run on Gilbreth with the replication's code directory on PYTHONPATH. The JSON contains
reader judgments and must stay in the private study directory on Gilbreth.
"""

import argparse
from collections import Counter
from itertools import permutations
from pathlib import Path

import numpy as np

from src import within_work_replication as replication


SOURCE = 'rank-replication-u1tb9xkg'
IDENTITIES = {
    'results/forecasts.json': '59adc8a64f14f5e7b327803039b1ab93b4b886f8cd88e8fd1d0dd796f72f156d',
    'inputs/source-seal.json': 'ba985357e30a43ce4803e651aa0336d7f2cd8c26f6124a0ebebb1951422b3dee',
    'inputs/ratings.json': '0c37d35a4a86714220a171317a20b8678a2dffa44ffc2b498a6cb1f4961c5c7f',
    'inputs/ratings-second.json': 'b6155c5121ada45dca9cb57b2fa057e150161d436d4669e2df4f4a78da5191fe',
}


def audit(root, run):
    prior = root / 'results' / SOURCE
    if run.resolve() == prior.resolve() or not run.resolve().is_relative_to((root / 'results').resolve()):
        raise ValueError('Use a different study archive under the project results directory')
    checked = {name: replication.checked_json(prior / name, sha, name) for name, sha in IDENTITIES.items()}
    replication.original.verify_inputs(prior / 'inputs')
    archive = checked['results/forecasts.json']
    rows = replication.read(prior / 'inputs/corpus.json')
    editions = replication.read(prior / 'inputs/sources.json')['works']
    lexicons, lex_hash = replication.original.context.base.lexicon_data(root)
    if lex_hash != archive['hashes']['lexicons']:
        raise ValueError('Historical dictionaries changed')
    features = replication.original.earlier.features(rows, lexicons)
    replay, _ = replication.score(rows, features, archive['models'])
    error = replication.check_replay(archive['predictions'], replay)
    model = archive['models']['pairwise']
    contribution = replication.original.standardized(model, features) * model['weights']
    parts = {r['id']: v for r, v in zip(rows, contribution, strict=True)}
    text = {r['id']: r['text'] for r in rows}
    scores = {r['id']: r['predictions'] for r in archive['predictions']}
    readers = {reader: {r['id']: r for r in checked[f'inputs/{filename}']}
               for reader, filename in [('primary', 'ratings.json'), ('second', 'ratings-second.json')]}
    if any(set(record) != set(scores) for record in readers.values()):
        raise ValueError('Labels and forecast rosters differ')

    pairs, works = [], []
    for edition in editions:
        if edition['genre'] != 'fu':
            continue
        wid = edition['work_id']
        targets = [r['id'] for r in rows if r['work_id'] == wid and r['target']]
        counts = {reader: Counter() for reader in readers}
        for high, low in permutations(targets, 2):
            eligible = [reader for reader, labels in readers.items()
                        if (labels[high]['score'], labels[low]['score']) == (7, 6)]
            if not eligible:
                continue
            margins = {m: scores[high][m] - scores[low][m] for m in replication.original.METHODS}
            components = dict(zip(model['names'], (parts[high] - parts[low]).tolist(), strict=True))
            if not np.isclose(sum(components.values()), margins['pairwise'], rtol=0, atol=1e-10):
                raise ValueError(f'Pair contributions failed to reconstruct {high} / {low}')
            for reader in eligible:
                for method, delta in margins.items():
                    outcome = 'win' if delta > 0 else 'loss' if delta < 0 else 'tie'
                    counts[reader][method, outcome] += 1
            pairs.append(dict(work=wid, high=high, low=low, high_text=text[high], low_text=text[low],
                              eligible=eligible, readers={name:[labels[high], labels[low]]
                                                          for name, labels in readers.items()},
                              margins=margins, pairwise_feature_differences=components))
        works.append(dict(work=wid, title=edition['title'], url=edition['source_url'],
                          targets=len(targets), methods={r:{m:{s:c[m,s] for s in ('win','loss','tie')}
                                                            for m in replication.original.METHODS}
                                                        for r,c in counts.items()}))
    output = dict(source=SOURCE, input_sha256=IDENTITIES, replay_max_abs_error=error,
                  works=works, pairs=pairs)
    destination = run / 'audit' / 'prior-fu-seven-six.json'
    destination.parent.mkdir(parents=True, exist_ok=True)
    replication.original.save_sealed(destination, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    audit(args.root, args.run)
