from importlib.util import find_spec
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if find_spec('numpy'):
    from src import shortlist_evaluate as model


@unittest.skipUnless(find_spec('numpy'), 'The evaluation environment uses NumPy')
class ShortlistTest(unittest.TestCase):
    def rows(self):
        # Within work A, catch one of two 7s. Within B, catch the only 7.
        data = [('A','fu',1,[(7,7,5.1),(7,6,5.9),(6,7,6.1),(5,7,6.1)]),
                ('B','fu',2,[(7,7,6.5),(6,5,6.2)]),
                ('C','prose',1,[(4,5,5.5),(6,6,6.)]),
                ('D','prose',2,[(3,6,6.),(2,6,6.)])]
        return [dict(id=w+str(i),work_id=w,genre=g,period_pair=b,grade=grade,close_score=c,
                     close=c==7,numerical_score=s,numerical=s>=6.5)
                for w,g,b,items in data for i,(grade,c,s) in enumerate(items,1)]

    def test_equal_work_promotion_denominator_and_capacity(self):
        rows=self.rows()
        picked=model.capacity(rows)
        self.assertEqual(picked,{'A2','A3','A4','B1'})
        result=model.analyze([dict(r,same_capacity=r['id'] in picked) for r in rows if r['genre']=='fu'],1024)
        self.assertEqual(result['seven_recall']['work_equal']['close'],.75)
        self.assertEqual(result['methods']['close']['pooled_recall_7'],2/3)
        self.assertEqual(result['methods']['close']['precision'],.5)
        self.assertEqual(result['methods']['close']['promoted_1_to_5'],1)
        self.assertEqual(result['six_promotion']['work_equal']['close'],.5)
        self.assertFalse(model.criterion(result)['passes'])
        self.assertEqual(result['seven_recall']['paired']['numerical']['paired_95'],[0.,.5])
        # Resolve an unrounded-score tie at the highest place by stable sentence ID.
        smaller_quota=[dict(r,close=r['id']=='A1') for r in rows]
        self.assertEqual(model.capacity(list(reversed(smaller_quota))),{'A3'})
        self.assertEqual(model.mcnemar(3,0),.25)

    def test_zero_reference_and_positive_joint_gate(self):
        rows=[dict(r,same_capacity=False) for r in self.rows() if r['genre']=='prose']
        t=model.analyze(rows,100)
        self.assertIsNone(t['seven_recall']['work_equal']['numerical'])
        self.assertIsNone(t['six_promotion']['paired']['numerical']['paired_95'])
        self.assertIsNone(t['methods']['close']['precision'])
        self.assertFalse(model.criterion(t)['passes'])
        rows=[dict(r,close=r['grade']==7,numerical=False,same_capacity=False) for r in self.rows()
              if r['genre']=='fu']
        self.assertTrue(model.criterion(model.analyze(rows,100))['passes'])

    def test_three_independent_readings_and_recount(self):
        rows=self.rows()
        def save(path,data):
            path.write_text(json.dumps(data,ensure_ascii=False))
        with TemporaryDirectory() as tmp:
            run=Path(tmp)
            inp,close,out=run/'inputs',run/'close',run/'results'
            for d in (inp,close,out,run/'readers'):
                d.mkdir()
            works={r['work_id']:{k:r[k] for k in ('work_id','genre','period_pair')} for r in rows}
            corpus=[{**{k:r[k] for k in ('id','work_id','genre')},'text':'文'+r['id'],'target':True} for r in rows]
            save(inp/'corpus.json',corpus)
            save(inp/'sources.json',{'works':list(works.values())})
            paths={}
            for role in ('close','primary','second'):
                area=close if role=='close' else inp
                key={f'B{i:03}':r['id'] for i,r in enumerate(reversed(rows) if role=='close' else rows,1)}
                pkt=[dict(blind_id=b,text='文'+v) for b,v in key.items()]
                save(area/'reading.json',pkt)
                save(area/'reader-key.json',key)
                path=run/'readers'/role
                path.mkdir()
                (run/'readers'/f'{role}.path').write_text(str(path))
                paths[role]=path/'ratings.tsv'
                lookup={r['id']:r['close_score' if role=='close' else 'grade'] for r in rows}
                paths[role].write_text(''.join(f'{b}\t{lookup[i]}\t文\t文勢。\n' for b,i in key.items()))
            save(inp/'source-seal.json',{p.name:model.digest(p) for p in inp.iterdir()})
            save(out/'forecasts.json',{'hashes':{'corpus':model.digest(inp/'corpus.json')},'predictions':[
                {**{k:r[k] for k in ('id','genre','work_id')},'predictions':{'current':r['numerical_score']}}
                for r in rows]})
            hashes={k:model.digest(p) for k,p in {'forecasts':out/'forecasts.json','corpus':inp/'corpus.json',
                    'source_seal':inp/'source-seal.json','reference_packet':inp/'reading.json','reference_key':inp/'reader-key.json',
                    'close_packet':close/'reading.json','close_key':close/'reader-key.json','close_tsv':paths['close']}.items()}
            save(out/'shortlist.json',{'predictions':[dict(r,close_selected=r['close'],numerical_selected=r['numerical'])
                                                        for r in rows], 'hashes':hashes})
            result=model.evaluate(run)
            self.assertFalse(result['meets_primary_criteria'])
            report=model.verify(run)
            self.assertEqual(report['verified']['primary']['fu'],{'n':6,'sevens':3,'sixes':2})
            path=out/'shortlist-evaluation.json'
            result['readers']['primary']['groups']['fu']['methods']['close']['promoted_6']=0
            save(path,result)
            with self.assertRaisesRegex(ValueError,'case counts'):
                model.verify(run)
