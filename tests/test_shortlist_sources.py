import unittest
from unittest.mock import patch
from pathlib import Path
from src import shortlist_sources as source


class ShortlistSources(unittest.TestCase):
    def test_late_date_must_be_the_same_authors_note(self):
        raw='==[[Author:甲乙]]==\n乙，咸通五年進士。\n{{:初秋賦}}\n==[[Author:丙丁]]==\n丁仕後梁。\n{{:春山記}}'
        self.assertEqual(source.date_work(raw,'甲乙','初秋賦','初秋賦',805)['marker'],'咸通五年')
        self.assertEqual(source.date_stratum('咸通五年'),'Yizong-through-Aidi')
        with self.assertRaises(ValueError):
            source.date_work(raw,'丙丁','春山記','春山記',805)
        with self.assertRaises(ValueError):
            source.date_work(raw.replace('咸通五年進士','乾寧二年進士，入後梁'),'甲乙','初秋賦','初秋賦',805)

    def test_prespecified_catalogue_order_preserves_original_forms_and_spaced_targets(self):
        with patch.object(source.matched,'acquire') as draw:
            source.acquire(Path('/project'),Path('/project/results/run/screen'))
        opts=draw.call_args.kwargs
        self.assertEqual(sorted(opts['volume_order']),list(range(1,1001)))
        self.assertEqual(set(opts['volume_order'][:201]),set(range(800,1001)))
        self.assertEqual((opts['pair_count'],opts['count']),(12,8))
        self.assertTrue(opts['check_windows'] and opts['check_exact'])
        self.assertNotIn('all_eligible',opts)
