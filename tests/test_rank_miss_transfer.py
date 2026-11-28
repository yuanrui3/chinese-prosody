from importlib.util import find_spec
import unittest

if find_spec('numpy'):
    from src import rank_miss_transfer as transfer


@unittest.skipUnless(find_spec('numpy'), 'The release scoring environment uses NumPy')
class RankMissTransferTests(unittest.TestCase):
    def test_same_medial_xi_uses_punctuation_and_any_adjacent_clauses(self):
        for text in ('晝夜移。', '雲兮、風兮。', '兮雲起，兮風生。', '雲兮遠，風起兮。',
                     '春江兮漲，柳兮垂。', '風兮至，夜已深，雲兮歸。'):
            with self.subTest(text=text):
                self.assertEqual(transfer.medial_xi(text), 0)
        for text in ('江水漸淥兮山雨將霽，川風乍起兮暮雲欲收。',
                     '其辭曰：「雨兮來，風兮去。」', '天兮地兮開；春風至兮回。'):
            with self.subTest(text=text):
                self.assertEqual(transfer.medial_xi(text), 1)

    def test_offset_uses_fixed_logit_original_work_weighting_and_support(self):
        flagged, plain = '風兮起，雲兮飛。', '天已明。'
        rows = [{'work_id': w, 'score': g, 'text': t} for w,g,t in (
            ('A',7,flagged), ('A',6,plain), ('A',5,plain), ('B',7,plain), ('B',6,flagged))]
        null = transfer.fit_offset(rows, [0.] * 5)
        self.assertEqual(null['informative_pairs'], 3)
        self.assertEqual(null['informative_works'], 2)
        self.assertAlmostEqual(null['coefficient'], 0.)
        trained = transfer.fit_offset(rows, [-2., 0., 0., 2., 0.])
        self.assertGreater(trained['coefficient'], 0)
        self.assertLess(trained['max_abs_gradient'], 1e-10)
        self.assertEqual(trained['by_work']['B']['contrasts']['6']['only_lower_flagged'], 1)
        self.assertEqual(trained['by_work']['A']['contrasts']['5']['only_seven_flagged'], 1)
        no_contrast = transfer.fit_offset([dict(r, text=flagged) for r in rows], [0.] * 5)
        self.assertEqual(no_contrast['informative_works'], 0)
        self.assertEqual(no_contrast['informative_pairs'], 0)
        self.assertEqual(no_contrast['coefficient'], 0.)
        labeled = [dict(id='A1', text=flagged, target=True), dict(id='A2', text=plain, target=False)]
        forecasts = [dict(id='A1', work_id='A', genre='fu',
                          predictions=dict(pairwise=-9., current=4.5, always_6=6))]
        result, support = transfer.apply_offset(labeled, forecasts, .4)
        self.assertEqual(result[0]['predictions'], {'candidate':-8.6, **forecasts[0]['predictions']})
        self.assertEqual(support['A'], dict(genre='fu', flagged_targets=1, targets=1))

    def test_same_work_draws_for_candidate_and_three_comparators(self):
        predictions, ratings = [], []
        for genre, work, labels, scores in (
                ('fu', 'A', [7, 6, 5], [(4, 1, 5), (3, 2, 4), (4, 3, 4)]),
                ('fu', 'B', [6, 7], [(4, 1, 4), (5, 1, 3)]),
                ('prose', 'C', [5, 6], [(1, 2, 4), (2, 3, 5)])):
            for i, (grade, (new, old, released)) in enumerate(zip(labels, scores)):
                target = work + str(i)
                ratings.append({'id': target, 'score': grade})
                predictions.append({'id': target, 'work_id': work, 'genre': genre, 'predictions': {
                    'candidate': new, 'pairwise': old, 'current': released, 'always_6': 6}})
        result = transfer.compare(predictions, ratings, draws=137, shuffles=61)
        primary = result['groups']['fu']['seven_vs_six']
        self.assertEqual(result['decision']['primary'], 'fu.seven_vs_six')
        self.assertEqual(primary['pairs'], 2)
        self.assertEqual({m: t['work_equal_concordance'] for m, t in primary['methods'].items()},
                         {'candidate': 1., 'pairwise': .25, 'current': .5, 'always_6': .5})
        self.assertEqual(primary['paired']['always_6']['paired_95'], [.5, .5])
        self.assertEqual(primary['paired']['pairwise']['paired_95'], [.5, 1.])
        self.assertEqual(primary['paired']['current']['paired_95'], [0., 1.])
        self.assertFalse(result['decision']['passes'])
        self.assertEqual(result['joined'][0]['predictions'], predictions[0]['predictions'])
        for method in transfer.BASELINES:
            projected = [{**r, 'predictions': {'pairwise': r['predictions']['candidate'],
                                               'current': r['predictions'][method], 'always_6': 6}}
                         for r in predictions]
            expected = transfer.rank.compare(projected, ratings, draws=137, shuffles=61)['groups']
            for genre, endpoints in result['groups'].items():
                for name, endpoint in endpoints.items():
                    self.assertEqual(endpoint['paired'][method], expected[genre][name]['paired']['current'])
                    self.assertEqual(endpoint['shuffle'][method], expected[genre][name]['shuffle']['current'])
                    self.assertEqual(endpoint['methods'][method], expected[genre][name]['methods']['current'])
