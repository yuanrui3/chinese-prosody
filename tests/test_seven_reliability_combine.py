import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src import seven_reliability as stats
from src import seven_reliability_combine as comb
from src import seven_reliability_import as imp


def make_frame(run, prefix, authors, texts, chatprefix=None):
    def put(name, value):
        path = run/name
        path.parent.mkdir(exist_ok=True, parents=True)
        data = value if isinstance(value,bytes) else imp.json_bytes(value)
        path.write_bytes(data)
        return imp.sha(data)
    work_ids = [prefix+'1',prefix+'2']
    keys, shas, inputs = {}, {}, {}
    corpus = [dict(id=wid+'S1', work_id=wid, author=a, genre=g, period_pair=1, text=t, before=[],after=[])
              for wid,a,g,t in zip(work_ids,authors,stats.GENRES,texts)]
    works = [dict(work_id=r['work_id'], genre=r['genre'], author=r['author'], era='貞元',
                  title='一賦' if r['genre']=='fu' else '奏疏', revision=prefix+str(i),
                  sentences=1) for i,r in enumerate(corpus)]
    for path,data in (('inputs/corpus.json',corpus),('inputs/sources.json',{'works':works})):
        inputs[path] = put(path,data)
    inputs['inputs/source-seal.json'] = put('inputs/source-seal.json',inputs.copy())
    for code in ('code/seven-reliability.md','code/seven-reliability-prepare.py','code/src/seven_reliability.py'):
        payload = Path(stats.__file__).read_bytes() if code.endswith('seven_reliability.py') else b'fixture'
        inputs[code] = put(code,payload)
    # Scheduler wrappers may locate the same project from different nesting levels.
    inputs['code/seven-reliability.sbatch'] = put('code/seven-reliability.sbatch',prefix.encode())
    for j in stats.JUDGES:
        for p in (1,2,3):
            tag = f'{j}/w01-p{p}-b01'
            rr = [dict(blind_id=f'X{p}00{i}',item_id=r['id']) for i,r in enumerate(corpus)]
            blocks = [f"{b['blind_id']}\nBefore: \nTarget: {r['text']}\nAfter: " for b,r in zip(rr,corpus)]
            prompt = ('Heading\n\n'+'\n\n'.join(blocks)+'\n').encode()
            reply = '\n'.join(b['blind_id']+' 7' for b in rr).encode()
            keys[tag] = rr
            shas[tag] = put('prompts/'+tag+'.txt',prompt)
            reply_hash = put('readers/'+tag+'.txt',reply)
            put('readers/'+tag+'.metadata.json',dict(packet_sha256=shas[tag], reply_sha256=reply_hash,
                source=f'{chatprefix or prefix}{j}session{p}'))
    inputs['inputs/packet-key.json'] = put('inputs/packet-key.json',keys)
    put('inputs/packet-seal.json',dict(input_sha256=inputs,packet_sha256=shas,waves={'1':{'period_pairs':[1],'n':2}}))
    imp.import_run(run,1)


class CombiningTest(unittest.TestCase):
    def test_pool_replay_and_overlaps(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            a,b,c=base/'first',base/'second',base/'third'
            make_frame(a,'W',('甲','乙'),('春夜出門天欲雨','東流千里至於海'))
            make_frame(b,'E',('丙','丁'),('田家日暮狗吠聲','秋色過江入遠山'))
            manifest=comb.combine(base/'pooled',[(a,1),(b,1)],str)
            self.assertEqual(manifest['ratings'],24)
            self.assertEqual(manifest['source_chat_count'],12)
            self.assertEqual(manifest['waves_in_order'][-1]['cumulative_claude_pass1_rhapsody_sevens'],2)
            self.assertEqual(manifest['shared_base_titles']['一賦'],['W1','E1'])
            self.assertEqual(comb.combine(base/'pooled',[(a,1),(b,1)],str,True), manifest)
            make_frame(c,'Q',('戊','己'),('秋色過江入遠山','星辰在天近月明'))
            with self.assertRaisesRegex(ValueError,'Repeated source passage'):
                comb.compare_frames([(b,1),(c,1)],str)
            with self.assertRaisesRegex(ValueError,'Repeated author'):
                comb.compare_frames([(a,1),(b,1)],lambda s: '甲' if s == '丙' else s)

    def test_repeated_chats(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp);a,b=base/'first',base/'second'
            make_frame(a,'W',('甲','乙'),('山長水遠','一一相應'))
            make_frame(b,'E',('丙','丁'),('天清氣朗','元兮勝哉'),chatprefix='W')
            with self.assertRaisesRegex(ValueError,'Reused provider chat across frames'):
                comb.combine(base/'pooled',[(a,1),(b,1)],str)

    def test_nested_extension_and_sibling_output(self):
        with TemporaryDirectory() as tmp:
            project = Path(tmp).resolve()
            results = project/'results'
            (results/'shortlist-transfer-ESxNcIpj/code').mkdir(parents=True)
            (project/'data/raw/phonology').mkdir(parents=True)
            initial = results/'initial'
            ext = initial/'extension'
            make_frame(initial,'W',('甲','乙'),('星漢澄澈','離離原草'))
            make_frame(ext,'E',('丙','丁'),('杏花春雨','青嶂孤雲'))
            # A separately sealed extension can bind a frozen input of its parent archive.
            # This small fixture uses an unused auxiliary input so the canonical import is fixed.
            support = initial/'inputs/frontier.json'
            support.write_bytes(b'fixture\n')
            es = ext/'inputs/source-seal.json'
            payload = json.loads(es.read_bytes())
            payload['../inputs/frontier.json'] = imp.sha(support.read_bytes())
            es.write_bytes(imp.json_bytes(payload))
            ps = ext/'inputs/packet-seal.json'
            packet = json.loads(ps.read_bytes())
            packet['input_sha256']['inputs/source-seal.json'] = imp.sha(es.read_bytes())
            ps.write_bytes(imp.json_bytes(packet))
            receipt = ext/'results/w01/rating-receipts.json'
            receipt.unlink()
            imp.import_run(ext,1)
            inputs = [(initial,1),(ext,1)]
            self.assertEqual(comb.project_root(inputs),project)
            merged = comb.combine(results/'combined',inputs,str)
            self.assertEqual([s['run'] for s in merged['frames']],['initial','initial/extension'])
            self.assertEqual(comb.combine(results/'combined', inputs, str, True), merged)
            with self.assertRaisesRegex(ValueError,'sibling output'):
                comb.combine(ext/'out',inputs,str)
