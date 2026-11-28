from unittest import TestCase, mock

from src import length_challenge_sources as study
from src.yu_review_sources import norm


class LengthChallengeSourceTests(TestCase):
    def test_all_unique_sentences_of_six_or_more_han_preserve_other_context(self):
        paragraphs = [['丁。', '長山青青獨徘徊。', '同文各地人相望。'],
                      ['長山青青獨徘徊。', '獨見樓中人未還。', '岡上猶聞歷歷聲。']]
        rows = study.matched.build_rows('W01', '甲乙', 'fu', paragraphs, norm, count=2, all_eligible=True)
        self.assertEqual(len(rows), 6)
        self.assertEqual([r['id'] for r in rows if r['target']], ['W01-S003', 'W01-S005', 'W01-S006'])
        spaced = study.matched.build_rows('W01', '甲乙', 'fu', paragraphs, norm, count=2)
        self.assertEqual([r['id'] for r in spaced if r['target']], ['W01-S003', 'W01-S006'])

    def test_source_screen_handles_song_credits_and_author_period(self):
        witness = '{{header|title=春臺記|author=甲乙|times=唐|from=全唐文/卷300}}'
        def screen(text, title='春臺記', raw=witness):
            study.screen_work(raw, title, title, 'prose', [text], {'stratum': 'Suzong-through-Xianzong'})
        screen(['元和三年，記於府。'])
        screen(['開元三年，此臺始建。', '余於今來觀。'])
        with self.assertRaisesRegex(ValueError, 'verse performance'):
            screen(['共詠登臨之樂，乃為謠曰：「山藏瑞靄兮非所求。」'])
        with self.assertRaisesRegex(ValueError, 'uncertain'):
            screen(['文。'], '春臺記（謹按是篇一作乙丙）')
        with self.assertRaisesRegex(ValueError, 'stratum'):
            screen(['余因登臨。', '大中三年六月，謹記。'])
        with self.assertRaisesRegex(ValueError, 'Tang dynasty header'):
            screen(['文。'], raw=witness.replace('=唐|', '=宋|'))

    def test_fixed_draw_never_uses_ratings_or_forecast(self):
        with mock.patch.object(study.matched, 'acquire') as acquire:
            study.acquire('/root', '/root/results/study/screen')
        kwargs = acquire.call_args.kwargs
        self.assertEqual(kwargs['pair_count'], 16)
        self.assertTrue(kwargs['all_eligible'] and kwargs['check_windows'] and kwargs['check_exact'])
        self.assertIs(kwargs['screen_work'], study.screen_work)
