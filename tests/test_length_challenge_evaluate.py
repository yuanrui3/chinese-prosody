from hashlib import sha256
from importlib.util import find_spec
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

if find_spec('numpy'):
    from src import length_challenge_evaluate as model


@unittest.skipUnless(find_spec('numpy'), 'The release evaluation environment includes NumPy')
class SelectedPairsTest(unittest.TestCase):
    def cohort(self):
        works, pairs, preds, labels = [], [], [], {}
        # The 7 and the 6 in F2 are in *different* declared pairs.
        data = [('F1', 'fu', 1, [(7,6), (7,6), (6,7)]), ('P1','prose',1,[(6,6)]),
                ('F2','fu',2,[(7,5), (6,4)]), ('P2','prose',2,[(7,6)]),
                ('F3','fu',3,[(6,7)]), ('P3','prose',3,[(3,3)])]
        for w, genre, block, grades in data:
            works.append({'work_id':w, 'genre':genre, 'period_pair':block})
            for i, (a,b) in enumerate(grades):
                pair_id = w + str(i)
                left, right = [pair_id+s for s in ('a','b')]
                pairs.append(dict(pair_id=pair_id,work_id=w,genre=genre,period_pair=block,left_id=left,right_id=right))
                for name, grade, f, c in [(left,a,1.,4.),(right,b,0.,4.)]:
                    preds.append(dict(id=name, work_id=w, genre=genre, predictions=dict(
                        candidate=f,pairwise=1-f,current=c,always_6=6.)))
                    labels[name] = grade
        return {'predictions':preds,'pairs':pairs}, works, labels

    def test_disjoint_primary_conditional_estimator(self):
        forecast, works, labels = self.cohort()
        members, _ = model.validate(forecast, works)
        result = model.compare(members,labels,draws=128)
        primary = result['groups']['fu']['seven_vs_six']
        self.assertEqual(primary['pairs'],4)
        self.assertEqual(primary['eligible_works'],2)
        self.assertEqual(primary['selected_pairs'],6)
        self.assertEqual(primary['methods']['candidate']['pooled_concordance'],.5)
        self.assertAlmostEqual(primary['methods']['candidate']['work_equal_concordance'],1/3)
        self.assertAlmostEqual(primary['methods']['pairwise']['work_equal_concordance'],2/3)
        self.assertEqual(primary['methods']['current']['ties'],4)
        self.assertEqual(primary['methods']['always_6']['work_equal_concordance'],.5)
        self.assertFalse(result['meets_primary_criteria'])
        self.assertIsNone(result['groups']['prose']['seven_vs_six']['paired']['current']['paired_95'])
        self.assertIsNone(result['groups']['prose']['seven_vs_five']['methods']['current']['work_equal_concordance'])
        ways=list(product([-1,1],repeat=4))
        # Two wins, one loss in F1; one loss in F3. LCM(3,1)=3.
        p=sum(sum(a*b for a,b in zip(s,[1,1,-1,-3]))>=-2 for s in ways)/16
        self.assertEqual(primary['methods']['candidate']['conditional_swap_test']['one_sided_p'],p)
        self.assertEqual(primary['paired']['pairwise']['conditional_swap_test']['one_sided_p'],p)
        self.assertEqual(primary['methods']['current']['conditional_swap_test']['one_sided_p'],1.)

    def test_reject_overlapping_pair_or_nonflip(self):
        forecast, works, _ = self.cohort()
        forecast['pairs'][1]['right_id'] = forecast['pairs'][0]['right_id']
        with self.assertRaisesRegex(ValueError,'Reused sentence'):
            model.validate(forecast,works)
        forecast, works, _ = self.cohort()
        forecast['predictions'][0]['predictions']['pairwise'] = 5.
        with self.assertRaisesRegex(ValueError,'strict reversal'):
            model.validate(forecast,works)

    def test_full_blind_join_and_independent_verification(self):
        forecast, works, labels = self.cohort()
        def dump(p,v):
            p.write_text(json.dumps(v,ensure_ascii=False))
        with TemporaryDirectory() as tmp:
            run = Path(tmp)
            inputs, results = run/'inputs', run/'results'
            for d in (inputs,results,run/'readers'):
                d.mkdir()
            key, packet, corpus = {}, [], []
            for j,r in enumerate(forecast['predictions']):
                blind = f'B{j+1:03}'
                key[blind]=r['id']
                packet.append(dict(blind_id=blind,text='文氣。'))
                corpus.append(dict(id=r['id'],work_id=r['work_id'],genre=r['genre'],text='文氣。',target=True))
            for name, data in [('sources.json',{'works':works}),('corpus.json',corpus),('reading.json',packet),
                               ('reader-key.json',key)]:
                dump(inputs/name,data)
            hashes={p.name:sha256(p.read_bytes()).hexdigest() for p in inputs.iterdir()}
            dump(inputs/'source-seal.json',hashes)
            forecast['hashes']={'corpus':hashes['corpus.json']}
            dump(results/'forecasts.json',forecast)
            for role in ('primary','second'):
                folder=run/'readers'/role
                folder.mkdir()
                (run/'readers'/f'{role}.path').write_text(str(folder))
                (folder/'ratings.tsv').write_text(''.join(
                    f'{blind}\t{labels[i]}\t文\t測試理由。\n' for blind,i in key.items()))
            model.evaluate(run)
            verified = model.verify(run)
            self.assertEqual(verified['checks']['primary']['fu']['seven_vs_six'],[4,2])
            self.assertEqual(verified['checks']['second']['prose']['seven_vs_five'],[0,0])
            path = results/'length-evaluation.json'
            edited = json.loads(path.read_bytes())
            table = edited['readers']['primary']['groups']['fu']['seven_vs_six']
            table['methods']['candidate']['wins'] += 1
            dump(path,edited)
            with self.assertRaisesRegex(ValueError,'wins, ties or losses'):
                model.verify(run)
