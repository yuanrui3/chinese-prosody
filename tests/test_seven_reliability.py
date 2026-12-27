import tempfile
import unittest
from pathlib import Path

from src import seven_reliability as study


def samples(fu):
    prose = [study.Item('p1', 'wp', 'ap', 'prose', ((5, 6, 6), (6, 5, 6)))]
    return [study.Item(f'i{i}', w, a, 'fu', (g, c))
            for i, (w, a, g, c) in enumerate(fu)] + prose


class SevenReliabilityTest(unittest.TestCase):
    def test_complete_repetition_and_conditioned_null(self):
        seven, six = (7, 7, 7), (6, 6, 6)
        rows = [(w, w, seven if i == 0 else six, seven if i == 0 else six)
                for w in ('A', 'B') for i in range(3)]
        a = study.analyze(samples(rows), draws=999)['genres']
        self.assertEqual(a['fu']['repeat']['gemini']['both_later'], 2)
        self.assertEqual(a['fu']['cross']['gemini_as_reference']['all_pass_pairs'],
                         {'hits': 18, 'opportunities': 18, 'rate': 1})
        self.assertEqual(a['fu']['cross']['distinct_ever_seven_by_both'], 2)
        self.assertAlmostEqual(a['fu']['chance']['expected_joint_assignments'], 6)
        self.assertLess(a['fu']['chance']['p_greater_equal'], 0.05)
        # Keeping stable profiles, two shared picks across independent three-item
        # works match by chance with probability 1/9. Chance changes even though
        # both shuffles have exactly the same expected overlap.
        profile = a['fu']['intact_profile_chance']
        self.assertAlmostEqual(profile['expected_joint_assignments'], 6)
        self.assertAlmostEqual(profile['p_greater_equal'], 1 / 9, delta=0.035)
        self.assertEqual(profile['distinct_simulated_totals'], 3)
        self.assertEqual(a['fu']['uncertainty']['repeat_gemini']['author_cluster_95'], [1.0, 1.0])
        self.assertIsNone(a['prose']['repeat']['claude']['pooled_later_given_1']['rate'])
        self.assertIsNone(a['prose']['chance']['p_greater_equal'])

    def test_asymmetric_passes_and_partial_eligibility(self):
        rows = [('W', 'A', (7, 6, 7), (6, 5, 5)),
                ('W', 'A', (6, 7, 7), (7, 7, 6)),
                ('W', 'A', (4, 4, 4), (6, 6, 7))]
        f = study.analyze(samples(rows), draws=99)['genres']['fu']
        self.assertEqual(f['repeat']['gemini']['sevens_each_pass'], [1, 1, 2])
        self.assertEqual(f['repeat']['gemini']['exactly_one_later'], 1)
        self.assertEqual(f['repeat']['gemini']['pooled_later_given_1']['rate'], 0.5)
        self.assertEqual(f['cross']['pooled_joint_assignments'], 4)
        self.assertEqual(f['cross']['gemini_as_reference']['all_pass_pairs']['rate'], 4 / 12)
        self.assertEqual(f['cross']['claude_as_reference']['all_pass_pairs']['rate'], 4 / 9)
        self.assertEqual(f['cross']['gemini_as_reference']['first_pass_only']['rate'], 0)
        # Per sentence: Gemini expected frequency 2,2,0; Claude 1/3,4/3,4/3.
        self.assertAlmostEqual(f['chance']['expected_joint_assignments'], 10 / 3)
        self.assertIsNone(f['uncertainty']['cross_given_claude']['author_cluster_95'])

    def test_forced_eligibility_gives_chance_and_unavailable_reference(self):
        same = [('W', 'A', (7, 7, 7), (7, 7, 7)), ('W', 'A', (4, 4, 4), (3, 3, 3))]
        f = study.analyze(samples(same), draws=43)['genres']['fu']
        self.assertEqual(f['chance']['simulated_95'], [9, 9])
        self.assertEqual(f['chance']['p_greater_equal'], 1)
        self.assertEqual(f['chance']['expected_joint_assignments'], 9)
        self.assertEqual(f['intact_profile_chance']['simulated_95'], [9, 9])
        self.assertEqual(f['intact_profile_chance']['distinct_simulated_totals'], 1)
        solo = [('W', 'A', (7, 7, 7), (6, 6, 6))]
        f = study.analyze(samples(solo), draws=10)['genres']['fu']
        self.assertIsNone(f['cross']['claude_as_reference']['all_pass_pairs']['rate'])
        self.assertEqual(f['cross']['gemini_as_reference']['all_pass_pairs']['rate'], 0)
        self.assertIsNone(f['chance']['p_greater_equal'])

    def test_input_contract(self):
        base = ['\t'.join((i, 'w', 'a', 'fu', j, p, '7'))
                for i in ('a', 'b') for j in study.JUDGES for p in ('1', '2', '3')]
        header = '\t'.join(study.FIELDS)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'ratings.tsv'
            path.write_text('\n'.join([header] + base) + '\n')
            self.assertEqual(len(study.read_items(path)), 2)
            for chunk, msg in [(base[:-1], 'Incomplete'), (base + base[:1], 'Duplicate'),
                               ([base[0].replace('\tw\t', '\tX\t')] + base[1:], 'Conflicting'),
                               ([base[0][:-1] + '8'] + base[1:], 'Invalid')]:
                with self.subTest(msg=msg):
                    path.write_text('\n'.join([header] + chunk) + '\n')
                    with self.assertRaisesRegex(ValueError, msg):
                        study.read_items(path)
