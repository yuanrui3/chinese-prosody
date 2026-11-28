from copy import deepcopy
from itertools import combinations
from math import log
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest import TestCase

from src import length_challenge as trial


class LengthChallengeTests(TestCase):
    def test_only_positive_length_coefficient_is_reduced(self):
        pairwise = {'names': ['other', 'log_han_count'], 'means': [2., 1.],
                    'scales': [1.5, 2.], 'weights': [-3., 8.], 'intercept': 0.}
        current = {**pairwise, 'weights': [.3, .8], 'intercept': 6.3}
        models = {'pairwise': pairwise, 'current': current}
        snapshot = deepcopy(models)
        rows = [dict(id=str(i), work_id='W', author='某甲', genre='fu', text=t, target=i != 1)
                for i,t in enumerate(('日，自出。', '兮！', '遠望蒼茫雨。'))]
        features = [{'other': None, 'log_han_count': log(n)} for n in (3, 1, 5)]
        actual, _ = trial.predictions(rows, features, models, gpu=False)
        self.assertEqual(models, snapshot)
        self.assertEqual(trial.reduced_model(pairwise), {**pairwise, 'weights': [-3., 4.]})
        self.assertEqual([r['han_count'] for r in actual], [3, 5])
        for row in actual:
            z = (log(row['han_count']) - 1) / 2
            self.assertAlmostEqual(row['predictions']['pairwise'], 8*z)
            self.assertAlmostEqual(row['predictions']['candidate'], 4*z)
            self.assertAlmostEqual(row['predictions']['current'], 6.3+.8*z)
            self.assertEqual(row['predictions']['always_6'], 6.)

    def test_seeded_capped_matching_reaches_maximum_even_on_nonbipartite_graphs(self):
        rng = Random(17)
        for size in (3, 4, 6, 8):
            for _ in range(16):
                edges = [e for e in combinations('abcdefgh'[:size], 2) if rng.random() < .48]
                selected = trial.capped_matching(edges)
                self.assertEqual(selected, trial.capped_matching(list(reversed(edges))))
                k = min(4, size//2)
                maximum = next(n for n in range(k, -1, -1) if any(
                    len({v for e in match for v in e}) == 2*n for match in combinations(edges, n)))
                self.assertEqual(len(selected), maximum)
                self.assertEqual(len(set(sum((list(e) for e in selected), []))), 2*maximum)

    def test_freeze_keeps_only_matched_disagreements_and_masks_identities(self):
        works, corpus, pred = [], [], []
        for p in (1, 2, 3):
            for g in ('fu', 'prose'):
                w = f'{g}{p}'
                works.append({'work_id': w, 'period_pair': p, 'genre': g, 'period_evidence': {'stratum': 'Tang'}})
                for i,n in enumerate([4, 9, 12]):
                    row = dict(id=f'{w}-{i}', work_id=w, genre=g, section='P1',
                               text='山'*n+'。', target=True, author=w)
                    corpus.append(row)
                    # Block 3 prose offers a numerical near tie, never a qualifying reversal.
                    cand = [3., 2., 4.] if (p,g) != (3,'prose') else [2.+1e-12, 2., 4.]
                    pred.append({**{k:row[k] for k in ('id','work_id','genre','author')},
                                 'han_count': n, 'predictions': dict(candidate=cand[i],
                                 pairwise=[1.,2.,4.][i], current=6., always_6=6.)})
        with TemporaryDirectory() as folder:
            run = Path(folder)
            raw, out, results = run/'screen/inputs', run/'inputs', run/'results'
            for path in (raw,out,results):
                path.mkdir(parents=True)
            trial.save(raw/'corpus.json', corpus)
            trial.save(raw/'sources.json', {'works': works})
            trial.save(raw/'source-seal.json', {n:trial.digest(raw/n) for n in ('corpus.json','sources.json')})
            excluded = run/'qualified.json'
            trial.save(excluded, {'exclude_period_pairs': [2]})
            pool = dict(predictions=pred, models={}, feature=trial.FEATURE, ratio=.5, original_weight=1.,
                        reduced_weight=.5, replay={}, cuda={}, hashes={'scorer': trial.digest(Path(trial.__file__)),
                        'source_seal':trial.digest(raw/'source-seal.json'), 'corpus':trial.digest(raw/'corpus.json')})
            trial.save(results/'length-screen-forecasts.json', pool)
            sealed = trial.seal_challenge(run, pool, excluded)
            self.assertEqual([p['work_id'] for p in sealed['pairs']], ['fu1','prose1'])
            self.assertEqual(sealed['targets'], 4)
            self.assertEqual(sealed, trial.seal_challenge(run, pool, excluded))
            details = trial.read(results/'flip-pairs.json')
            self.assertTrue(details['work_blocks']['2']['source_excluded'])
            self.assertFalse(details['work_blocks']['3']['both_have_a_flip'])
            packet = trial.read(out/'reading.json')
            self.assertEqual(len(packet), 4)
            self.assertTrue(all(set(p) == {'blind_id','before','text','after'} for p in packet))
            self.assertEqual(len(trial.read(out/'corpus.json')), 6)
            trial.rank.verify_inputs(out)
