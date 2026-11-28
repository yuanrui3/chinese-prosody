from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src import within_work_replication as trial


class FrozenReplication(TestCase):
    def setUp(self):
        self.row = dict(id='W01-S01', work_id='W01', author='某甲', genre='fu', target=True,
                        text='月初出於東山。', section='P1')
        self.card = dict(work_id='W01', author='某甲', title='東山賦', revision=123)
        self.old_card = dict(work_id='W01', author='某乙', title='西風賦', revision=122)
        self.old_row = dict(self.row, author='某乙', text='西風滿故城。')

    def test_scores_apply_frozen_weights_without_refitting_or_clipping_rank(self):
        shared = dict(names=['test_feature'], means=[2.], scales=[4.])
        models = dict(current=dict(shared,weights=[2.],intercept=6.),
                      pairwise=dict(shared,weights=[3.],intercept=0.))
        rows = [self.row,dict(self.row,id='W01-S02'),dict(self.row,id='W01-S03',target=False)]
        x = [{'test_feature':18.}, {'test_feature':None}, {'test_feature':1.}]
        with patch.object(trial.original,'fit_ranker',side_effect=AssertionError), \
             patch.object(trial.original.context,'fit_model',side_effect=AssertionError):
            scored, gpu = trial.score(rows,x,models)
        self.assertIsNone(gpu)
        self.assertEqual([r['predictions'] for r in scored],[
            {'pairwise':12.,'current':7.,'always_6':6.},
            {'pairwise':0.,'current':6.,'always_6':6.}])
        self.assertEqual(trial.check_replay(scored, list(reversed(scored))),dict.fromkeys(trial.original.METHODS,0.))
        altered_value = deepcopy(scored)
        altered_value[0]['predictions']['pairwise'] += 1e-6
        other_author = [dict(scored[0],author='另一人'),scored[1]]
        duplicate_id = [scored[0],scored[0]]
        for changed in (altered_value, other_author, duplicate_id):
            with self.assertRaisesRegex(ValueError,'[Rr]eplay'):
                trial.check_replay(scored,changed)

    def test_rejects_changed_file_even_when_json_valid(self):
        with TemporaryDirectory() as folder:
            f = Path(folder)/'source.json'
            f.write_bytes(b'{"x":1}')
            good = sha256(f.read_bytes()).hexdigest()
            self.assertEqual(trial.checked_json(f,good,'fixture'),{'x':1})
            f.write_bytes(b'{"x":2}')
            with self.assertRaisesRegex(ValueError,'Changed fixture'):
                trial.checked_json(f,good,'fixture')

    def test_sample_local_ids_may_recur_but_sources_and_targets_must_be_fresh(self):
        def validate(rows, cards):
            return trial.check_fresh(rows,cards,[self.old_row],[self.old_card],[])
        validate([self.row],[self.card])
        for field in ('title','author','revision'):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError,'Repeated held-out'):
                validate([self.row],[dict(self.card, **{field:self.old_card[field]})])
        with self.assertRaisesRegex(ValueError,'Repeated held-out target'):
            validate([dict(self.row,text=self.old_row['text'])],[self.card])
        with self.assertRaisesRegex(ValueError,'label-free'):
            validate([dict(self.row,score=7)],[self.card])
