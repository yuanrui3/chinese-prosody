"""Replicate the blind source draw without any network, model predictions, or grades."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src import within_work_replication_sources as study
from src import work_weighted_sources as matched
from src.yu_review_sources import digest, norm, save


class WithinWorkReplicationSourcesTest(unittest.TestCase):
    def test_pinned_prior_packet_is_required(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            inputs = root/'results'/study.ORIGINAL_RANK/'inputs'
            inputs.mkdir(parents=True)
            save(inputs/'source-seal.json', {})
            with self.assertRaisesRegex(ValueError, 'original frozen ranking'):
                study.previous(root, root/'results'/'new')

    def test_known_credits_include_prefetch_and_catalogue_only_memorials(self):
        with TemporaryDirectory() as temp:
            inputs = Path(temp)
            catalog = inputs/'catalog'/'621-1.wiki'
            catalog.parent.mkdir()
            catalog.write_text('=甲乙=\n==古橋賦==\n{{:古橋賦}}\n'
                               '=某丙=\n==謝恩表==\n{{:謝恩表}}\n'
                               '=某丁=\n==未選山記==\n{{:未選山記}}\n')
            save(inputs/'fetched-revisions.json', {'古橋賦': 2})
            manifest = {'catalogue_revisions': {catalog.name: digest(catalog.read_bytes())},
                        'screened': [['prose', '謝恩表', 'missing witness']]}
            save(inputs/'sources.json', manifest)
            authors, titles = set(), set()
            study.reserve_credits(inputs, authors, titles, norm)
            self.assertEqual(authors, {'甲乙', '某丙'})
            self.assertEqual(titles, {'古橋賦', '謝恩表'})
            catalog.write_text('replacement')
            with self.assertRaisesRegex(ValueError, 'Changed previously screened'):
                study.reserve_credits(inputs, authors, titles, norm)

    def test_independent_thirty_two_work_sample_with_256_blind_targets(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            run = root/'results'/'fresh'
            inputs = run/'inputs'
            catalog = inputs/'catalog'/'611-128.wiki'
            catalog.parent.mkdir(parents=True)
            editions = inputs/'editions'
            editions.mkdir()
            catalog_rows, revisions = [], {}
            for i in range(33):
                # Index zero is the reserved author. Follow with alternating genre pairs.
                symbol = chr(0x5400 + i)
                author = '某' + symbol
                form = '記' if i % 2 == 0 else '賦（以「日月山川」為韻）'
                title = symbol + '登山' + form
                era = '開元' if i <= 16 else '貞元'
                catalog_rows.append(f'={author}=\n{era}進士。\n=={title}==\n{{{{:{title}}}}}\n')
                revisions[title] = 1001+i
                body = ''.join(f'{symbol}山峻兮望{ch}。' for ch in '甲乙丙丁戊己庚辛')
                (editions/f'{1001+i}.wiki').write_text(
                    '{{Header|title=' + title + '|author=' + author +
                    '|times=唐|from=全唐文/卷0611|}}<onlyinclude>' + body + '</onlyinclude>')
            catalog.write_text(''.join(catalog_rows))
            save(inputs/'fetched-revisions.json', revisions)
            reserved_author = '某' + chr(0x5400)
            excluded = ({reserved_author}, set(), set(), {}, norm, set(), [])
            with patch.object(study, 'previous', return_value=excluded), \
                 patch.object(matched, 'catalogue', return_value={611:catalog}), \
                 redirect_stdout(StringIO()):
                study.acquire(root, run)
            manifest = json.loads((inputs/'sources.json').read_bytes())
            works = manifest['works']
            self.assertEqual(len(works), 32)
            self.assertEqual(len({w['author'] for w in works}), 32)
            self.assertNotIn(reserved_author, {w['author'] for w in works})
            for pair in range(1, 17):
                members = [w for w in works if w['period_pair'] == pair]
                self.assertEqual({w['genre'] for w in members}, {'fu', 'prose'})
                self.assertEqual(len({w['period_evidence']['stratum'] for w in members}), 1)
                self.assertEqual({w['targets'] for w in members}, {8})
            blind = json.loads((inputs/'reading.json').read_bytes())
            key = json.loads((inputs/'reader-key.json').read_bytes())
            self.assertEqual([r['blind_id'] for r in blind], [f'B{i:03}' for i in range(1,257)])
            self.assertEqual(len(set(key.values())), 256)
            self.assertTrue(all(set(r) == {'blind_id','text','before','after'} for r in blind))
            for name, checksum in json.loads((inputs/'source-seal.json').read_bytes()).items():
                self.assertEqual(digest((inputs/name).read_bytes()), checksum)
