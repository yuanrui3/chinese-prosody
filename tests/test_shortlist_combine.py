import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src import shortlist_combine as study
from src.work_weighted_sources import build_rows
from src.yu_review_baseline import save_sealed
from src.written_rhyme_sources import blind_packet


class CombineTests(unittest.TestCase):
    def raw(self, folder, offset, supplement=False):
        folder.mkdir(parents=True)
        (folder/'catalog').mkdir()
        (folder/'catalog/1-100.wiki').write_text('目錄')
        (folder/'editions').mkdir()
        chars = '甲乙丙丁戊己庚辛'
        works, rows, fetched = [], [], {}
        for i,genre in enumerate(('fu','prose')):
            wid, c = f'W{i+1:02}', chars[offset+i]
            title, author = c+'文',c+'生'
            units = build_rows(wid,author,genre,[[c*8+'上。',c*8+'中。',c*8+'下。']],study.norm,2)
            rev = offset+i+1
            file = folder/'editions'/f'{rev}.wiki'
            file.write_text(c)
            works.append(dict(work_id=wid, genre=genre, author=author, title=title, period_pair=1,
                              period_evidence={'stratum':'early'}, revision=rev, wiki_sha256=study.sha(file),
                              targets=2,sentences=len(units)))
            fetched[title] = rev
            rows.extend(units)
        ref, key = blind_packet(rows)
        objects = {'sources.json':dict(works=works,screened=[],catalogs={'1-100.wiki':study.sha(folder/'catalog/1-100.wiki')},
                                       earlier_files={},unavailable_previous_editions=[],reserved={},stopping={}),
                   'corpus.json':rows,'reader-key.json':key,'reading.json':ref,'fetched-revisions.json':fetched}
        if supplement:
            objects['author-fence.json'] = {'works':works}
        for name, data in objects.items():
            save_sealed(folder/name,data)
        save_sealed(folder/'source-seal.json',{name:study.sha(folder/name) for name in objects})

    def test_merge_replay_and_qualification(self):
        with TemporaryDirectory() as tmp:
            run = Path(tmp)
            strict = run/'screen/inputs'
            self.raw(strict,0)
            self.raw(run/'supplement/inputs',2,True)
            archive = run/'strict-archive/seals'
            archive.mkdir(parents=True)
            (archive/'raw-source.json').write_bytes((strict/'source-seal.json').read_bytes())
            merged = study.merge(run)
            meta, rows = study.read(merged/'sources.json'),study.read(merged/'corpus.json')
            self.assertEqual(study.read(strict/'corpus.json'),rows[:6])
            self.assertEqual([work['period_pair'] for work in meta['works']],[1,1,2,2])
            self.assertEqual(rows[6]['id'],'W03-S001')
            self.assertEqual({r['id'] for r in rows if r['target']},set(study.read(merged/'reader-key.json').values()))
            (run/'audit').mkdir()
            for name,pairs in [('strict',[]),('supplement',[1])]:
                save_sealed(run/'audit'/f'{name}-source-exclusions.json',{'exclude_period_pairs':pairs})
            study.exclusions(run)
            self.assertEqual(study.read(run/'audit/combined-source-exclusions.json')['exclude_period_pairs'],[2])
            study.activate(run)
            study.activate(run)
            self.assertEqual((run/'screen/inputs').resolve(),merged.resolve())
            self.assertEqual((run/'strict-archive/screen/inputs/source-seal.json').read_bytes(),
                             (archive/'raw-source.json').read_bytes())
            self.assertEqual((run/'audit/combined-source-exclusions.json').read_bytes(),
                             (run/'audit/source-exclusions.json').read_bytes())
            self.assertEqual(study.merge(run),merged)
            (run/'audit/supplement-source-exclusions.json').write_text(json.dumps({'exclude_period_pairs':[2]}))
            with self.assertRaisesRegex(ValueError,'Invalid source qualifications'):
                study.exclusions(run)

    def test_repeated_source_refused(self):
        with TemporaryDirectory() as tmp:
            run = Path(tmp)
            self.raw(run/'screen/inputs',0)
            self.raw(run/'supplement/inputs',0,True)
            (run/'strict-archive/seals').mkdir(parents=True)
            (run/'strict-archive/seals/raw-source.json').write_bytes((run/'screen/inputs/source-seal.json').read_bytes())
            with self.assertRaisesRegex(ValueError,'Repeated author'):
                study.merge(run)
            self.assertFalse((run/'combined/inputs/source-seal.json').exists())
