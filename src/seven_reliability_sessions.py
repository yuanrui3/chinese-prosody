"""Verify permanent provider chat IDs against sealed blind packets and original reply receipts."""

from argparse import ArgumentParser
from collections import Counter, defaultdict
import json
from pathlib import Path

from . import seven_reliability_import as imp


def permanent_ids(frames):
    identified, seen = [], {}
    sidecars = {}
    for frame, through in frames:
        frame = frame.resolve()
        receipt = imp.import_run(frame, through, verify_only=True)
        notes = defaultdict(list)
        for judge in imp.JUDGES:
            logfiles = sorted((frame/'logs').glob(f'*{judge}*confirmed*session*.json'))
            reader_log = frame/'readers'/judge/'confirmed-session-urls.json'
            if reader_log.exists():
                logfiles.append(reader_log)
            for log in logfiles:
                meta = json.loads(log.read_bytes())
                for tag, record in meta.get('packets', meta).items():
                    if not isinstance(record, (str, dict)):
                        continue
                    tag = tag.removeprefix(judge + '/')
                    name = judge + '/' + tag
                    if name in receipt['receipts']:
                        notes[name].append((log, record))
        for packet, rec in receipt['receipts'].items():
            judge = packet.split('/')[0]
            origin = rec['source_identity']
            candidates = {origin} if origin.startswith('provider-chat/') else set()
            evidence = []
            for log, value in notes[packet]:
                if isinstance(value, dict):
                    imp.require(value.get('original_reply_sha256') == rec['reply_sha256'],
                                f'Unbound permanent-ID evidence for {packet}')
                    if 'prompt_sha256' in value:
                        imp.require(value['prompt_sha256'] == rec['packet_sha256'], f'Sealed packet mismatch: {packet}')
                    if 'grade_count' in value:
                        imp.require(value['grade_count'] == rec['n'], f'Incorrect grade count: {packet}')
                    if judge == 'gemini':
                        imp.require(value.get('model') == 'gemini-4-neon' and value.get('thinking_level') == 'High',
                                    f'Gemini model or thinking setting differs for {packet}')
                    url = value['saved_conversation']
                else:
                    url = value
                label = imp.source_identity(url, judge)
                imp.require(label.startswith('provider-chat/'), f'Incomplete permanent link for {packet}')
                candidates.add(label)
                path = str(log.relative_to(frame))
                sidecars[str(frame)+'/'+path] = imp.sha(log.read_bytes())
                evidence.append(path)
            imp.require(len(candidates) == 1, f'Missing or conflicting permanent ID for {frame.name}/{packet}')
            identity = candidates.pop()
            imp.require((judge, identity) not in seen,
                        f'Reused permanent provider ID for {frame.name}/{packet}: {seen.get((judge, identity))}')
            seen[judge, identity] = [frame.name, packet]
            identified.append(dict(frame=frame.name,packet=packet,judge=judge,permanent_identity=identity,
                              receipt_kind=origin.split('/')[0],supplemental_evidence=evidence,
                              reply_sha256=rec['reply_sha256'],prompt_sha256=rec['packet_sha256']))
    return dict(chats=len(identified), per_provider=dict(Counter(row['judge'] for row in identified)),
                temporary_ids_resolved=sum(r['receipt_kind']=='observed-session' for r in identified),
                sidecar_sha256=sidecars, receipts=identified)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--include',nargs=2,metavar=('FRAME','THROUGH_WAVE'),action='append',required=True)
    args=parser.parse_args()
    result=permanent_ids([(Path(frame),int(w)) for frame,w in args.include])
    imp.install(args.out,imp.json_bytes(result))
    print('Unique, confirmed permanent IDs:',result['per_provider'],'including',result['temporary_ids_resolved'],
          'temporary receipts resolved against the saved conversations.')
