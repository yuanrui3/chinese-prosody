"""Recount the shortlist source draw and record primary dating evidence before blind grading."""

from collections import Counter
import json
from pathlib import Path
from shutil import copyfile, copytree
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def audit(root, run):
    sys.path.insert(0, str(run/'code'))
    from src import shortlist_sources as source
    from src import semantic_turn_sources as online
    from src.written_rhyme_readers import verify_inputs
    screen, out = run/'screen', run/'audit'
    inputs = screen/'inputs'
    verify_inputs(inputs)
    read = lambda filename: json.loads((inputs/filename).read_bytes())
    meta, rows = read('sources.json'), read('corpus.json')
    authors, titles, protected, _, key, prior_revs, missing = source.previous(root, screen)
    if missing:
        raise ValueError('Earlier source exposure is incomplete')
    old_windows = {s[i:i+12] for s in protected for i in range(len(s)-11)}
    works, stopping = meta['works'], meta['stopping']
    if (not works or len(works)!=2*stopping['retained_period_pairs'] or len(works)>2*source.PAIRS
            or len({key(w['author']) for w in works})!=len(works)):
        raise ValueError('Source author/paired-work cardinality mismatch')
    if stopping['exhausted'] and len(meta['catalogs']) != stopping['eligible_volumes']:
        raise ValueError('Unavailable volume catalogues prevent a claim of full exhaustion')
    for name,digest in meta['catalogs'].items():
        if source.matched.digest((inputs/'catalog'/name).read_bytes()) != digest:
            raise ValueError(f'Changed source catalogue {name}')
    notes = []
    for w in works:
        pid, author, title, rev = w['work_id'], w['author'], w['title'], w['revision']
        raw = (inputs/'editions'/f'{rev}.wiki').read_bytes()
        if source.matched.digest(raw)!=w['wiki_sha256'] or key(author) in authors or rev in prior_revs or key(source.matched.base_title(title)) in titles:
            raise ValueError(f'Changed or reused source {pid}')
        a,t,edition,groups = source.matched.read_work(raw.decode(), w['page'], w['genre'])
        if (a,t,edition)!=(author,title,w['edition']):
            raise ValueError(f'Author or source witness mismatch at {pid}')
        period = w['period_evidence']
        vol = int(edition.split('卷')[-1])
        catalog = inputs/'catalog'/f'{vol}-{period["catalog_revision"]}.wiki'
        marker = source.date_work(catalog.read_text(), a, w['page'], t, vol)
        if any(period[k]!=marker[k] for k in marker) or source.date_stratum(marker['marker'])!=period['stratum']:
            raise ValueError(f'Could not reproduce source date {pid}')
        source.screen_work(raw.decode(),w['page'],t,w['genre'],groups,period)
        units = source.matched.build_rows(pid, a, w['genre'], groups, key, source.TARGETS)
        if units != [r for r in rows if r['work_id']==pid] or sum(r['target'] for r in units)!=source.TARGETS:
            raise ValueError(f'Original witness or spaced sampling mismatch at {pid}')
        for s in (key(r['text']) for r in units):
            if len(s)>=6 and s in protected or any(s[i:i+12] in old_windows for i in range(len(s)-11)):
                raise ValueError(f'Reused string at {pid}')
        dates = [(r['id'],m[0],r['text'][max(0,m.start()-10):m.end()+20]) for r in units for m in source.YEAR.finditer(r['text'])]
        notes.append(dict(work=pid,title=title,author=a,pair=w['period_pair'],genre=w['genre'],revision=rev,
                          catalog_revision=period['catalog_revision'],period=period,body_dates=dates))
    for a,b in zip(works[::2],works[1::2]):
        if (a['genre'],b['genre'])!=('fu','prose') or a['period_pair']!=b['period_pair'] or a['period_evidence']['stratum']!=b['period_evidence']['stratum']:
            raise ValueError('Genre or period mismatch')
    out.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=out) as t:
        replay = Path(t)
        target = replay/'inputs'
        target.mkdir()
        for name in ('catalog','editions'):
            copytree(inputs/name,target/name)
        copyfile(inputs/'fetched-revisions.json', target/'fetched-revisions.json')
        reserve = source.previous(root,screen)
        with patch.object(source,'previous',return_value=reserve), patch.object(online,'editions_query',return_value=[]):
            source.acquire(root,replay)
        for name in list(read('source-seal.json'))+['source-seal.json']:
            if (target/name).read_bytes() != (inputs/name).read_bytes():
                raise ValueError(f'Source replay changed {name}')
    output = dict(source_sha256=source.matched.digest((inputs/'source-seal.json').read_bytes()),
                  authors=len(works), periods=dict(Counter(w['period_evidence']['stratum'] for w in works[::2])),
                  sources=notes, reserved=meta['reserved'], screening_records=len(meta['screened']),
                  catalogues=len(meta['catalogs']), rows=len(rows), targets=sum(r['target'] for r in rows),
                  stopping=stopping, independent_source_replay=True)
    source.matched.save(out/'shortlist-source-review.json',output)


if __name__ == '__main__':
    audit(*map(Path,sys.argv[1:]))
