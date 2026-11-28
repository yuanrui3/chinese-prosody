from importlib.util import find_spec
import unittest

if find_spec('numpy'):
    from src import rank_miss_boundary as boundary


@unittest.skipUnless(find_spec('numpy'), 'The ranking models require NumPy')
class WrittenBoundaryTests(unittest.TestCase):
    model = {'names': ['internal_arm_balance'], 'weights': [1.], 'means': [.75], 'scales': [1.]}

    def test_printed_break_follows_four_triplets(self):
        lexicons = {'guangyun': {}, 'pingshui': {}}
        text = '波旬下，回祿升，爍寶刹，炘金繩；忽星透而泉噴，遂煙消而氣澄。'
        change = boundary.arm_change(text, self.model, lexicons)
        self.assertEqual(change['counts'], [4, 2])
        self.assertEqual(change['lengths'], [12, 12])
        self.assertEqual(change['old'], .6)
        self.assertEqual(change['new'], 1.)
        self.assertAlmostEqual(change['delta'], .4)

    def test_original_imputation_and_unchanged_cases(self):
        lexicons = {'guangyun': {}, 'pingshui': {}}
        record = boundary.arm_change('天光，地色；水遠。', self.model, lexicons)
        self.assertIsNone(record['old'])
        self.assertEqual(record['new'], .5)
        self.assertEqual(record['delta'], -.25)
        for text in ['天光，地色。', '天光；地色。', '天光；地色；江雨。', '；天光。']:
            self.assertIsNone(boundary.arm_change(text, self.model, lexicons))
