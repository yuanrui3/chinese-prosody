import random
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from src.intoner_boundaries import evaluate, examples, load_table, parse_lines


class IntoningBoundaries(unittest.TestCase):
    def test_excludes_line_ends_and_punctuation(self):
        text = '甲乙丙丁戊，己庚辛壬癸。'
        lines = parse_lines(text, '010011000111')
        self.assertEqual(lines, parse_lines(text, '0100100011'))
        rows = list(examples([('demo', 'five', lines)]))
        self.assertEqual(len(rows), 8)
        self.assertEqual([p[-1] for _, p, _, y in rows if y], [2, 4])
        with self.assertRaises(ValueError):
            parse_lines(text, '01')

    def test_punctuated_flags_and_held_out_invalid_rows(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'fixture.csv'
            path.write_text('诗词|体裁|停顿\n' + '甲乙，丙丁。|demo|10，01。\n' * 2
                            + '甲丙，乙丁。|demo|0\n', encoding='utf-8')
            poems, held, skipped = load_table(path, lambda ch: '平')
        self.assertEqual(len(poems), 1)
        self.assertEqual(held, {'甲乙丙丁', '甲丙乙丁'})
        self.assertEqual(skipped, 1)

    def test_signal_and_split(self):
        def poem(i):
            tone = '平仄平仄平' if i % 2 else '仄平仄平仄'
            flags = ''.join('1' if v == '平' else '0' for v in tone)
            return str(i), 'fixture', [(tone, flags)] * 4
        train = [poem(i) for i in range(81)]
        test = [poem(i) for i in range(80, 100)]
        result = evaluate(train, test, draws=19, boot=100)
        self.assertEqual(result['excluded'], 1)
        scores = result['results']['overall']
        self.assertEqual(scores['historical']['f1'], 1)
        self.assertLess(scores['shuffled_mean'], 0.8)
        self.assertGreater(scores['delta'], 0)
        with self.assertRaises(ValueError):
            evaluate(train, test + test[:1])

    def test_unknown_positions_fixed(self):
        tones = ['平', 'ambiguous', 'missing', '仄']
        rows = list(examples([('demo', 'four', [(tones, '0100')])], random.Random(12)))
        self.assertEqual(rows[1][2], ('ambiguous', 'missing'))
