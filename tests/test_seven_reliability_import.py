import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src import seven_reliability_import as imp


def setup_run(base):
    inputs = base / 'inputs'
    inputs.mkdir()
    keys, hashes, corpus = {}, {}, []
    for wave in (1, 2):
        ids = [f'I{wave}0', f'I{wave}1']
        for uid, genre in zip(ids, ('fu', 'prose')):
            corpus.append(dict(id=uid, work_id='W' + uid, author='A' + uid, genre=genre,
                               text='文' + uid, before=[], after=[]))
        for judge in imp.JUDGES:
            for p in (1, 2, 3):
                name = f'{judge}/w{wave:02d}-p{p}-b01'
                rows = [dict(blind_id=f'X{wave}{p}{i:02}', item_id=uid) for i, uid in enumerate(ids)]
                keys[name] = rows
                texts = (f"{x['blind_id']}\nBefore: \nTarget: 文{x['item_id']}\nAfter: " for x in rows)
                prompt = (f'{name}\n\n' + '\n\n'.join(texts) + '\n').encode()
                reply = ('```tsv\nID Score\n' + '\n'.join(f"{r['blind_id']} {7-i}" for i, r in enumerate(rows)) + '\n```').encode()
                for folder in ('readers', 'prompts'):
                    (base / folder / judge).mkdir(exist_ok=True, parents=True)
                (base / 'prompts' / f'{name}.txt').write_bytes(prompt)
                (base / 'readers' / f'{name}.txt').write_bytes(reply)
                source = (f'https://claude.ai/chat/ID{wave}{p}002 Claude Opus 5.5 High' if judge == 'claude' else
                          f'https://aistudio.google.com/app/prompts/ID{wave}{p}002?authuser=0 Gemini High')
                meta = dict(source=source, packet_sha256=imp.sha(prompt), reply_sha256=imp.sha(reply))
                (base / 'readers' / f'{name}.metadata.json').write_bytes(imp.json_bytes(meta))
                hashes[name] = imp.sha(prompt)
    (inputs / 'corpus.json').write_bytes(imp.json_bytes(corpus))
    (inputs / 'packet-key.json').write_bytes(imp.json_bytes(keys))
    bound = {f'inputs/{n}': imp.sha((inputs/n).read_bytes()) for n in ('packet-key.json', 'corpus.json')}
    (inputs / 'packet-seal.json').write_bytes(imp.json_bytes({'packet_sha256': hashes, 'input_sha256':bound}))


class SevenImportTest(unittest.TestCase):
    def test_waves_exclude_future_submissions_and_recompute(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            setup_run(root)
            reply = root / 'readers/claude/w02-p2-b01.txt'
            reply.unlink()
            first = imp.import_run(root, 1)
            self.assertEqual((first['enrolled_items'], first['rows'], len(first['receipts'])), (2, 12, 6))
            self.assertEqual(imp.import_run(root, 1, True), first)
            with self.assertRaises(FileNotFoundError):
                imp.import_run(root, 2)
            self.assertFalse((root / 'results/w02').exists())
            canon = root / 'results/w01/ratings.tsv'
            canon.write_text(canon.read_text().replace('claude\t1\t7', 'claude\t1\t6', 1))
            with self.assertRaisesRegex(ValueError, 'differs from original'):
                imp.import_run(root, 1, True)

    def test_strict_packet_and_chat_binding(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            setup_run(root)
            path = root / 'readers/gemini/w01-p2-b01.metadata.json'
            meta = json.loads(path.read_bytes())
            meta['source'] = 'https://aistudio.google.com/prompts/ID11002?different=1 Gemini High'
            path.write_bytes(imp.json_bytes(meta))
            with self.assertRaisesRegex(ValueError, 'Reused provider chat'):
                imp.import_run(root, 1)
            meta['source'] = 'new_session_id'
            meta['reply_sha256'] = 'bad'
            path.write_bytes(imp.json_bytes(meta))
            with self.assertRaisesRegex(ValueError, 'Reply digest'):
                imp.import_run(root, 1)
            self.assertFalse((root / 'results').exists())

    def test_rosters_and_keys(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            setup_run(root)
            path = root / 'inputs/packet-key.json'
            keys = json.loads(path.read_bytes())
            keys['claude/w01-p1-b01'][1]['item_id'] = 'I20'
            path.write_bytes(imp.json_bytes(keys))
            with self.assertRaisesRegex(ValueError, 'Changed frozen input'):
                imp.import_run(root, 1)
            seal_file = root / 'inputs/packet-seal.json'
            seal = json.loads(seal_file.read_bytes())
            seal['input_sha256']['inputs/packet-key.json'] = imp.sha(path.read_bytes())
            seal_file.write_bytes(imp.json_bytes(seal))
            with self.assertRaisesRegex(ValueError, 'rosters differ'):
                imp.import_run(root, 1)

    def test_format_and_coverage(self):
        expected = ['X1234', 'X2345']
        table = '| ID | Grade |\n|---|:---:|\n| **X2345** | 7 |\n| X1234 | 6 |'
        self.assertEqual(imp.parse_reply(table.encode(), expected), {'X1234':6, 'X2345':7})
        for invalid in ('X1234 7', 'X1234 7\nX1234 6', 'X1234 seven\nX2345 5',
                        'X1234 7\nX2345 5\nThank you', '```\nX1234 7\nX2345 5'):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                imp.parse_reply(invalid.encode(), expected)
        self.assertEqual(imp.source_identity('fresh-chat 2026-12-03T15:04:05Z Gemini fresh window', 'gemini'),
                         'observed-session/2026-12-03T15:04:05+00:00')
        with self.assertRaises(ValueError):
            imp.source_identity('https://example.com/chat/123456', 'claude')
