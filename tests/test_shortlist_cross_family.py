from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

if find_spec('numpy'):
    from src import shortlist_cross_family as model
    from src import shortlist_cross_submission as submit


@unittest.skipUnless(find_spec('numpy'), 'The evaluation environment uses NumPy')
class CrossFamilyTest(unittest.TestCase):
    def test_import_preserves_provider_grades_and_rejects_unanchored_quotes(self):
        packet = {'B001':'遲遲鐘鼓', 'B002':'明日何如', 'B003':'春風動', 'B004':'日出有光'}
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'provider-batch.txt'
            text = ('```tsv\n| ID | Grade | Quote | Reason |\n| --- | --- | --- | --- |\n'
                    '| **B001** | 6 | 「鐘鼓」 | 重落。 |\n'
                    'B002\\t5\\t明日\\t領起。\nB003  4  春風  短頓。\n'
                    'B004\t7\t日出\t重落。\n```\n')
            path.write_text(text)
            rows, changed = submit.parse_batch(path, packet)
            self.assertEqual(changed, ['B001','B002','B003'])
            self.assertEqual(rows['B001'], ('B001','6','鐘鼓','重落。'))
            for before, after in [('鐘鼓','鼓聲'), ('B003  4','B003  8'), ('B004','B001')]:
                path.write_text(text.replace(before, after))
                with self.assertRaises(ValueError):
                    submit.parse_batch(path, packet)

    def test_no_sevens_and_per_work_size(self):
        grades = [5, 6, 4, 6, 6, 5]
        rows = [dict(id=str(i), work_id='A' if i < 4 else 'B', period_pair=1 if i < 4 else 2,
                     grade=g, close=i in (0, 1, 4), same_capacity=i in (1, 2, 5), numerical=False)
                for i, g in enumerate(grades)]
        result = model.summarize(rows)
        self.assertIsNone(result['seven_recall']['paired']['difference'])
        self.assertIsNone(result['seven_recall']['paired']['paired_95'])
        self.assertEqual(result['six_promotion']['reference_n'], 3)
        self.assertEqual(result['six_promotion']['work_equal'], {'close': .75, 'same_capacity': .25})
        self.assertEqual(result['methods']['close']['pooled_promotion_1_to_5'], 1/3)
        self.assertEqual(result['work_equal_mean_grade_difference'], .75)
        self.assertEqual(result['mean_grade_informative_works'], 2)
        with self.assertRaisesRegex(ValueError, 'Unequal list sizes'):
            model.summarize([dict(r, close=False) if i == 0 else r for i, r in enumerate(rows)])

    def test_snapshot_binding_join_and_immutable_output(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            archive, run = base / 'original', base / 'new'
            inputs, results = archive / 'inputs', archive / 'results'
            for p in (inputs, results, run / 'inputs', run / 'readers/gemini', run / 'readers/claude'):
                p.mkdir(parents=True)
            def save(path, data):
                path.write_text(json.dumps(data, ensure_ascii=False))

            works, corpus, calls, scores = [], [], [], []
            for w in range(1, 9):
                genre = 'fu' if w % 2 else 'prose'
                work_id = f'W{w:02d}'
                works.append(dict(work_id=work_id, period_pair=(w+1)//2, genre=genre))
                for i in range(1, 9):
                    ident = f'{work_id}-{i}'
                    item = dict(work_id=work_id, id=ident, genre=genre)
                    corpus.append(dict(item, text='文'+ident, target=True))
                    grade = 7 if (w % 2 and i == 8) or (w == 1 and i == 7) or (w == 2 and i == 1) else 6
                    value = 5 + (8-i)/10
                    calls.append(dict(item, close_selected=grade == 7, close_score=grade,
                                      numerical_selected=False, numerical_score=value))
                    scores.append(dict(item, predictions={'current': value}))

            key = {f'B{b:03d}': r['id'] for b, r in enumerate(reversed(corpus), 1)}
            packet = [dict(blind_id=b, text='文'+i, before=[], after=[]) for b, i in key.items()]
            for name, data in [('corpus', corpus), ('sources', {'works': works}), ('reading', packet),
                               ('reader-key', key)]:
                save(inputs / (name+'.json'), data)
            save(inputs/'source-seal.json', {p.name: model.study.digest(p) for p in inputs.iterdir()})
            save(results/'forecasts.json', {'predictions': scores,
                                            'hashes': {'corpus': model.study.digest(inputs/'corpus.json')}})
            hashes = {name: model.study.digest(inputs/file) for name, file in
                      [('reference_packet','reading.json'), ('reference_key','reader-key.json'), ('corpus','corpus.json')]}
            save(results/'shortlist.json', {'predictions': calls, 'hashes': hashes})
            save(results/'shortlist-evaluation.json', {'hashes': {k: model.study.digest(f) for k, f in [
                ('shortlist', results/'shortlist.json'), ('forecast', results/'forecasts.json'),
                ('source', inputs/'source-seal.json')]}})
            (run / 'inputs/reading.json').write_bytes((inputs / 'reading.json').read_bytes())
            (run/'results').mkdir()
            frozen = {}
            for work in works:
                wid = work['work_id']
                group = [r for r in calls if r['work_id'] == wid]
                close_n = sum(r['close_selected'] for r in group)
                for i, r in enumerate(group):
                    frozen[r['id']] = {'close': r['close_selected'], 'equal_size_numerical': i < close_n}
            save(run/'inputs/frozen-shortlists.json', frozen)
            nominated_ids = {r['id'] for r in calls if r['close_selected']}
            both_miss = 'W07-3'
            for family in model.FAMILIES:
                rows = []
                for b, i in key.items():
                    grade = 7 if i == both_miss or (family == 'gemini' and i in nominated_ids) else 6
                    rows.append(f'{b}\t{grade}\t文{i}\t節拍緊密。\n')
                for n in (1, 2):
                    (run/'readers'/family/f'provider-batch-{n:02d}.txt').write_text(''.join(rows[(n-1)*32:n*32]))
            submit.import_all(run)

            with patch.object(model, 'EVALUATION_SHA', model.study.digest(results/'shortlist-evaluation.json')):
                ref = model.evaluate(archive, run)
                g = ref['readers']['gemini']['fu']
                self.assertEqual(g['seven_recall']['reference_n'], 6)
                self.assertEqual(g['methods']['close']['hits_7'], 5)
                self.assertEqual(g['methods']['same_capacity']['hits_7'], 0)
                self.assertEqual(ref['agreement']['fu']['joint_7s_both_methods_missed'], [both_miss])
                out = run/'results/cross-family.json'
                submit.verify(archive, run)
                self.assertEqual(json.loads((run/'results/cross-family-verification.json').read_bytes())
                                 ['verified']['gemini']['fu']['close_hits'], 5)
                self.assertEqual(json.loads(out.read_bytes()), model.evaluate(archive, run))
                self.assertFalse((results/'cross-family.json').exists())
                with self.assertRaisesRegex(ValueError, 'separate output'):
                    model.evaluate(archive, archive)
                gem = run/'readers/gemini/ratings.tsv'
                gem.write_text(gem.read_text().replace('\t7\t','\t6\t'))
                with self.assertRaisesRegex(ValueError, 'differs from this run'):
                    model.evaluate(archive, run)
                save(run/'inputs/reading.json', list(reversed(packet)))
                with self.assertRaisesRegex(ValueError, 'New blinded packet'):
                    model.evaluate(archive, run)
                save(inputs/'reader-key.json', dict(reversed(list(key.items()))))
                with self.assertRaisesRegex(ValueError, 'Changed original reference_key'):
                    model.evaluate(archive, run)
