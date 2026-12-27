from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest

from test_seven_reliability_import import setup_run
from src import seven_reliability_sessions as sessions
from src import seven_reliability_import as imp


class PermanentIDTest(unittest.TestCase):
    def test_temporary_receipt_must_map_to_distinct_known_chat(self):
        with TemporaryDirectory() as tmp:
            r=Path(tmp)
            setup_run(r)
            p=r/'readers/gemini/w01-p2-b01.metadata.json'
            raw=json.loads(p.read_bytes())
            url=raw['source'].split()[0]
            raw['source']='fresh-chat 2026-12-03T11:22:33Z Gemini High fresh session'
            p.write_bytes(imp.json_bytes(raw));imp.import_run(r,1)
            with self.assertRaisesRegex(ValueError,'Missing or conflicting'):
                sessions.permanent_ids([(r,1)])
            (r/'logs').mkdir()
            logfile=r/'logs/w01-gemini-confirmed-sessions.json'
            block={'model':'gemini-4-neon','thinking_level':'High','grade_count':2,
                   'original_reply_sha256':raw['reply_sha256'],'saved_conversation':url}
            def save():logfile.write_bytes(imp.json_bytes({'packets':{'w01-p2-b01':block}}))
            save()
            result=sessions.permanent_ids([(r,1)])
            self.assertEqual(result['chats'],6)
            self.assertEqual(result['temporary_ids_resolved'],1)
            block['saved_conversation']=url.replace('ID12002','ID11002');save()
            with self.assertRaisesRegex(ValueError,'Reused permanent'):
                sessions.permanent_ids([(r,1)])
