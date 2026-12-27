"""Freeze the previously published shortlist and render two identical judge packets on Gilbreth."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys


ARCHIVE = 'shortlist-transfer-ESxNcIpj'
PINNED = {
    'inputs/reading.json': '496fa8aaaf6514466e1f38c4197d2f667293a1bf943f89b5af641c3e7278bc40',
    'inputs/reader-key.json': 'ae2b2d026ba5a17050e32f72da08b6e834a6219d1a5f0867955370d00ec3a07a',
    'results/shortlist.json': 'e3a82366928172d66e1a18cd057d6595b1231a53c406cf3190af848331401cb3',
    'results/forecasts.json': 'a5b56a45fcb19f825a0527757c5f8037bb02008e690d861665e4d97ded8d418d',
}


def check(condition, problem):
    if not condition:
        raise ValueError(problem)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def save_new(path, contents):
    if path.exists():
        check(path.read_bytes() == contents, f'Existing frozen file differs: {path.name}')
    else:
        with path.open('xb') as stream:
            stream.write(contents)


def prepare(run):
    archive = run.parent / ARCHIVE
    for relative, known in PINNED.items():
        check(digest(archive/relative) == known, f'Original archive changed: {relative}')
    check(digest(run/'inputs/reading.json') == PINNED['inputs/reading.json'], 'Changed reference packet copy')
    packet = read(run/'inputs/reading.json')
    key = read(archive/'inputs/reader-key.json')
    corpus = {r['id']:r for r in read(archive/'inputs/corpus.json') if r['target']}
    calls = read(archive/'results/shortlist.json')['predictions']
    forecast = {r['id']:r['predictions']['current'] for r in read(archive/'results/forecasts.json')['predictions']}
    ids = [r['blind_id'] for r in packet]
    check(ids == [f'B{i:03}' for i in range(1,65)], 'Packet order or IDs changed')
    check(set(ids) == set(key) and set(key.values()) == set(corpus) == set(forecast) == {r['id'] for r in calls},
          'Original forecasts, reading key and targets differ')
    check(len(corpus) == len(calls) == 64 and Counter(r['genre'] for r in corpus.values()) == {'fu':32,'prose':32},
          'Incorrect genre cohort')
    for row in packet:
        check(set(row) == {'blind_id','text','before','after'} and row['text'] == corpus[key[row['blind_id']]]['text'],
              'Unexpected entry in anonymous packet')
        check(len(row['before']) <= 2 and len(row['after']) <= 2, 'Unexpected number of context sentences')
    groups = defaultdict(list)
    for r in calls:
        check(r['numerical_score'] == forecast[r['id']] and r['close_selected'] == (r['close_score'] == 7),
              'Frozen predictions and nominations disagree')
        groups[r['work_id']].append(r)
    check(len(groups) == 8 and all(len(group)==8 for group in groups.values()), 'Unequal target roster')
    nominations = {}
    for group in groups.values():
        close = {r['id'] for r in group if r['close_selected']}
        ordered = sorted(group,key=lambda r:(-r['numerical_score'],r['id']))
        numerical = {r['id'] for r in ordered[:len(close)]}
        for r in group:
            nominations[r['id']] = dict(work_id=r['work_id'],genre=r['genre'],close=r['id'] in close,
                                        equal_size_numerical=r['id'] in numerical)
    for method in ('close','equal_size_numerical'):
        observed = Counter(r['genre'] for r in nominations.values() if r[method])
        check(observed == {'fu':5,'prose':1}, 'Nomination counts differ from published results')
    new_files = ['inputs/reading.json','inputs/frozen-shortlists.json','code/shortlist-cross-family-prepare.py',
                 'code/shortlist-cross-family-instructions.txt','code/shortlist-cross-family.md']
    save_new(run/new_files[1], (json.dumps(nominations,indent=2,sort_keys=True)+'\n').encode())
    template = (run/'code/shortlist-cross-family-instructions.txt').read_text()
    for batch in (1,2):
        records = []
        for r in packet[(batch-1)*32:batch*32]:
            records.append('\n'.join((r['blind_id'], 'Before: '+''.join(r['before']),
                                      'Target: '+r['text'], 'After: '+''.join(r['after']))))
        name = f'prompts/batch-{batch:02}.txt'
        save_new(run/name, (template.format(batch=batch).rstrip()+'\n\n'+'\n\n'.join(records)+'\n').encode())
        new_files.append(name)
    paths = [f'../{ARCHIVE}/{f}' for f in PINNED] + new_files
    seal = ''.join(f'{digest(run/p)}  {p}\n' for p in paths)
    save_new(run/'seals/pre-grading.sha256', seal.encode())
    print('Both frozen lists cover 5 rhapsody and 1 prose nomination; 64 targets verified.')


if __name__ == '__main__':
    prepare(Path(sys.argv[1]).resolve())
