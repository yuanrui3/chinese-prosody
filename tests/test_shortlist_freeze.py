from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src import shortlist_freeze as f


def source_fixture(run):
    inp, results = run/'screen/inputs', run/'results'
    inp.mkdir(parents=True)
    results.mkdir()
    (run/'readers').mkdir()
    rows, works, predictions = [], [], []
    for j, (group, genre) in enumerate([(1,'fu'), (1,'prose'), (2,'fu'), (2,'prose')], 1):
        wid, author = f'W{j}', f'作者{j}'
        works.append({'work_id':wid, 'genre':genre, 'author':author, 'period_pair':group,
                      'period_evidence':{'stratum':'Tang'}, 'targets':2})
        for i, text in enumerate(['長夜漫漫。','江流不息，山色正青。','天風有信，晚照無聲。']):
            ident = f'{wid}-S{i}'
            rows.append({'id':ident, 'section':'P1', 'genre':genre, 'work_id':wid,
                         'author':author, 'text':text, 'target':i != 0})
            if i:
                value = 6.49999 if i == 1 else 6.5
                predictions.append({'id':ident,'genre':genre,'work_id':wid,'author':author,
                                    'predictions':{'current':value},'numerical_selected':i == 2})
    f.save(inp/'corpus.json',rows)
    f.save(inp/'sources.json',{'works':works})
    f.save(inp/'source-seal.json',{k:f.digest(inp/k) for k in ['corpus.json','sources.json']})
    pool = {'model':{'test':True},'predictions':predictions,'replay':{},'cuda':None,'hashes':{
        'corpus':f.digest(inp/'corpus.json'), 'source_seal':f.digest(inp/'source-seal.json'),
        'scorer':f.digest(Path(f.__file__))}}
    f.save(results/'numerical-screen.json',pool)
    return pool, rows


class FreezeTests(TestCase):
    def test_complete_ordered_work_and_scrambled_crosswalk(self):
        with TemporaryDirectory() as tmp:
            run = Path(tmp)
            _, rows = source_fixture(run)
            ref, key, close, ck, works = f.masked_views(rows)
            self.assertNotEqual(key,ck)
            self.assertEqual(set(key.values()),set(ck.values()))
            by_id = {r['id']:r for r in rows}
            for packet, mapper in [(ref,key),(close,ck)]:
                for r in packet:
                    self.assertEqual(r['text'],by_id[mapper[r['blind_id']]]['text'])
                    self.assertEqual(set(r),{'text','blind_id','before','after'})
            for work in works:
                units = work['paragraphs'][0]
                self.assertTrue(units[0]['id'].startswith('X'))
                self.assertEqual([u['text'] for u in units],
                                 [r['text'] for r in rows[:3]])
                self.assertTrue(ck[units[1]['id']].endswith('S1'))
                self.assertTrue(ck[units[2]['id']].endswith('S2'))
            self.assertEqual((ref,key,close,ck,works), f.masked_views(rows))

    def test_sealed_thresholds_and_tamper_check(self):
        with TemporaryDirectory() as tmp:
            run = Path(tmp)
            pool, _ = source_fixture(run)
            review = run/'exclusions.json'
            f.save(review,{'exclude_period_pairs':[2]})
            previous = f.freeze(run,pool,review)
            self.assertEqual(previous,f.freeze(run,pool,review))
            self.assertEqual(previous['targets'],4)
            close = run/'private-reader'
            close.mkdir()
            (run/'readers/close.path').write_text(str(close))
            packet = f.read(run/'close/reading.json')
            (close/'ratings.tsv').write_text(''.join(f'{r["blind_id"]}\t{7 if j == 2 else 6}\t{r["text"][:2]}\t句尾收束\n'
                                                    for j,r in enumerate(packet)))
            self.assertFalse((run/'inputs/ratings.json').exists())
            result = f.nominate(run)
            self.assertEqual(result, f.nominate(run))
            calls = result['predictions']
            self.assertEqual(sum(c['close_selected'] for c in calls),1)
            self.assertEqual(sum(c['numerical_selected'] for c in calls),2)
            self.assertTrue(all(c['close_selected'] == (c['close_score'] == 7) and
                                c['numerical_selected'] == (c['numerical_score'] >= 6.5) for c in calls))
            (run/'close/works.json').write_text('[]')
            with self.assertRaisesRegex(ValueError,'packet checks'):
                f.nominate(run)
