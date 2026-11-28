"""Check the new holdout's provenance and blind source selection entirely offline."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from src import rank_miss_sources as study
from src.yu_review_sources import digest, norm, save


class RankMissSourcesTest(unittest.TestCase):
    def test_reserves_latest_catalogue_only_authors_and_sparse_headers(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            data = root / 'results' / study.LAST / 'inputs'
            catalogs = data / 'catalog'
            catalogs.mkdir(parents=True)
            catalog = catalogs / '460-500.wiki'
            catalog.write_text('=某甲=\n==往事賦==\n{{:往事賦}}\n=某乙=\n==進謝表==\n{{:進謝表}}')
            works = [{'author': '某' + chr(0x5500+i), 'title': chr(0x5500+i)+'舊作'}
                     for i in range(32)]
            save(data/'sources.json', {'works': works, 'catalogs': {catalog.name: digest(catalog.read_bytes())},
                                       'screened': [['進謝表', 'author period unresolved']]})
            save(data/'fetched-revisions.json', {'往事賦': 660})
            save(data/'corpus.json', [{'text': '始知我者寡矣。'}])
            seal = data/'source-seal.json'
            save(seal, {p.name: digest(p.read_bytes()) for p in data.glob('*.json')})
            empty = (set(), set(), set(), {}, norm, set(), [])
            with patch.object(study.replication, 'previous', return_value=empty), \
                 patch.object(study, 'LAST_SOURCE_SHA256', digest(seal.read_bytes())):
                authors, titles, spans, files, _, revisions, missing = study.previous(root, root/'fresh')
                self.assertTrue({'某甲', '某乙'}.issubset(authors))
                self.assertNotIn('進謝表', authors)
                self.assertEqual(len(authors), 34)
                self.assertTrue({'往事賦', '進謝表'}.issubset(titles))
                self.assertIn('始知我者寡矣', spans)
                self.assertIn(str(seal.relative_to(root)), files)
                self.assertEqual(revisions, {660})
                self.assertEqual(missing, [str((data/'editions'/'660.wiki').relative_to(root))])
                save(data/'corpus.json', [])
                with self.assertRaisesRegex(ValueError, 'Changed previous source'):
                    study.previous(root, root/'fresh')

    def test_selected_targets_are_blind_work_and_author_disjoint(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            run = root/'results'/'holdout'
            inputs = run/'inputs'
            catalogs, editions = inputs/'catalog', inputs/'editions'
            catalogs.mkdir(parents=True)
            editions.mkdir()
            vol = 120 + study.VOLUME_OFFSET
            catalog = catalogs/f'{vol}-4.wiki'
            catalog_rows, revisions = [], {}
            shared = '甲乙丙丁戊己庚辛壬癸子丑'
            for i in range(34):
                tag = chr(0x5500+i)
                author = '某'+tag
                title = tag + ('古山賦（以「江山風月」為韻）' if i%2 == 0 else '登樓記')
                era = '開元' if i<18 else '貞元'
                catalog_rows.append(f'={author}=\n{era}進士。\n=={title}==\n{{{{:{title}}}}}\n')
                revision = 42500+i
                revisions[title] = revision
                body = ''.join(f'{tag}山峻兮望{ch}。' for ch in '甲乙丙丁戊己庚辛')
                if i == 0:
                    body += '我既見' + shared + '聿歸矣。'
                (editions/f'{revision}.wiki').write_text(
                    '{{Header|title='+title+'|author='+author+f'|times=唐|from=全唐文/卷{vol:04}|}}}}'
                    + '<onlyinclude>'+body+'</onlyinclude>')
            catalog.write_text(''.join(catalog_rows))
            save(inputs/'fetched-revisions.json', revisions)
            excluded = ({'某'+chr(0x5501)}, set(), {'既聞其言'+shared+'將以告吾友'}, {}, norm, set(), [])
            with patch.object(study, 'previous', return_value=excluded), \
                 patch.object(study.matched, 'catalogue', return_value={vol: catalog}), \
                 redirect_stdout(StringIO()):
                study.acquire(root, run)
            source = json.loads((inputs/'sources.json').read_bytes())
            works = source['works']
            self.assertEqual(len(works), 32)
            self.assertEqual(len({w['author'] for w in works}), 32)
            self.assertFalse({'某'+chr(0x5500), '某'+chr(0x5501)} & {w['author'] for w in works})
            self.assertIn('shared sequence of twelve or more written characters',
                          [reason for _, reason in source['screened']])
            for i in range(0, 32, 2):
                fu, prose = works[i:i+2]
                self.assertEqual((fu['genre'], prose['genre']), ('fu','prose'))
                self.assertEqual(fu['period_evidence']['stratum'], prose['period_evidence']['stratum'])
                self.assertEqual((fu['targets'], prose['targets']), (8,8))
            reading = json.loads((inputs/'reading.json').read_bytes())
            self.assertEqual(len({r['blind_id'] for r in reading}), 256)
            self.assertTrue(all(set(r) == {'blind_id', 'before', 'text', 'after'} for r in reading))
            for name, checksum in json.loads((inputs/'source-seal.json').read_bytes()).items():
                self.assertEqual(digest((inputs/name).read_bytes()), checksum)
