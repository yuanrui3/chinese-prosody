"""Reproduce the full source screen and collect dating, attribution and genre evidence on Gilbreth."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
from shutil import copyfile, copytree
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def audit(root, run):
    sys.path.insert(0, str(run / 'code'))
    from src import length_challenge_sources as source
    from src import semantic_turn_sources, work_weighted_sources as matched
    from src.written_rhyme_readers import verify_inputs

    screen = run/'screen'
    inputs, out = screen/'inputs', run/'audit'
    out.mkdir(exist_ok=True)
    verify_inputs(inputs)
    read = lambda p: json.loads(p.read_bytes())
    corpus = read(inputs/'corpus.json')
    manifest = read(inputs/'sources.json')
    authors, titles, protected, _, key, old_revisions, missing = source.previous(root, screen)
    if missing:
        raise ValueError('Earlier screened editions unavailable for overlap review')
    prior_windows = {s[i:i+12] for s in protected for i in range(len(s)-11)}
    works = manifest['works']
    stop = manifest['stopping']
    if (not works or len(works) % 2 or len(works) > 32
            or len({key(w['author']) for w in works}) != len(works)
            or len(works) != 2 * stop['retained_period_pairs']
            or (len(works) < 32 and not (stop['exhausted'] and len(manifest['catalogs']) == stop['eligible_volumes']))):
        raise ValueError('Complete 16-pair draw or verified full catalogue exhaustion required')
    notes = []
    for w in works:
        wid, rev = w['work_id'], w['revision']
        if key(w['author']) in authors or key(matched.base_title(w['title'])) in titles or rev in old_revisions:
            raise ValueError(f'Repeated prior author, title or revision at {wid}')
        witness = inputs/'editions'/f'{rev}.wiki'
        if matched.digest(witness.read_bytes()) != w['wiki_sha256']:
            raise ValueError(f'Changed witness {wid}')
        a, t, edition, groups = matched.read_work(witness.read_text(), w['page'], w['genre'])
        source.screen_work(witness.read_text(), w['page'], t, w['genre'], groups, w['period_evidence'])
        rows = matched.build_rows(wid, a, w['genre'], groups, key, source.MINIMUM_TARGETS, True)
        if rows != [r for r in corpus if r['work_id'] == wid] or (a, t, edition) != (w['author'], w['title'], w['edition']):
            raise ValueError(f'Witness rows or source identification changed at {wid}')
        for row in rows:
            s = key(row['text'])
            if (len(s) >= 6 and s in protected) or any(s[i:i+12] in prior_windows for i in range(len(s)-11)):
                raise ValueError(f'Reused text in {row["id"]}')
        period = w['period_evidence']
        vol = int(edition.split('卷')[-1])
        catalog = inputs/'catalog'/f'{vol}-{period["catalog_revision"]}.wiki'
        if matched.digest(catalog.read_bytes()) != manifest['catalogs'][catalog.name]:
            raise ValueError(f'Changed source catalogue {vol}')
        observed = matched.period_evidence(catalog.read_text(), a, w['page'], t, vol)
        if any(period[k] != observed[k] for k in observed) or matched.stratum(observed['marker']) != period['stratum']:
            raise ValueError(f'Source period could not be reproduced at {wid}')
        fragments = []
        for row in rows:
            for m in source.YEAR.finditer(row['text']):
                fragments.append([row['id'], m[0], row['text'][max(0,m.start()-9):m.end()+22]])
        notes.append(dict(work=wid, pair=w['period_pair'], page=w['page'], author=a, genre=w['genre'],
                          revision=rev, catalog=period['catalog_revision'], note=observed['text'],
                          stratum=period['stratum'], eligible=sum(r['target'] for r in rows),
                          body_dates=fragments))
    for fu, prose in zip(works[::2], works[1::2]):
        if (fu['genre'], prose['genre']) != ('fu','prose') or fu['period_pair'] != prose['period_pair'] or (
            fu['period_evidence']['stratum'] != prose['period_evidence']['stratum']):
            raise ValueError('Incorrect genre or period match')
    for filename, checksum in manifest['catalogs'].items():
        if matched.digest((inputs/'catalog'/filename).read_bytes()) != checksum:
            raise ValueError(f'Changed source catalogue: {filename}')
    with TemporaryDirectory(dir=out) as tmp:
        replay = Path(tmp)
        dest = replay/'inputs'
        dest.mkdir()
        for part in ('catalog','editions'):
            copytree(inputs/part, dest/part)
        copyfile(inputs/'fetched-revisions.json', dest/'fetched-revisions.json')
        reserve = source.previous(root, screen)
        with patch.object(semantic_turn_sources, 'editions_query', return_value=[]), \
             patch.object(source, 'previous', return_value=reserve):
            source.acquire(root, replay)
        replayed = list(read(inputs/'source-seal.json')) + ['source-seal.json']
        for fname in replayed:
            if (dest/fname).read_bytes() != (inputs/fname).read_bytes():
                raise ValueError(f'Source-only replay changed {fname}')
    output = dict(source_sha256=matched.digest((inputs/'source-seal.json').read_bytes()),
                  context_rows=len(corpus), eligible=sum(r['target'] for r in corpus),
                  screen_records=len(manifest['screened']), reserved=manifest['reserved'],
                  source_replay=replayed, earlier_aliases=source.ALTERNATIVE_CREDITS, works=notes,
                  period_pairs=dict(Counter(w['period_evidence']['stratum'] for w in works[::2])))
    matched.save(out/'length-source-review.json', output)
    print('Verified sources', output['context_rows'], output['eligible'], output['source_sha256'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    audit(args.root, args.run)
