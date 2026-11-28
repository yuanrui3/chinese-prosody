"""Rebuild a sealed supplemental draw offline and verify the author history and all targets."""

import copy
import json
from pathlib import Path
from shutil import copyfile, copytree
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


def audit(root, study):
    sys.path.insert(0,str(study/'code'))
    from src import shortlist_supplement as s
    from src import semantic_turn_sources as net
    from src.written_rhyme_readers import verify_inputs

    layer = study/'supplement'
    inputs = layer/'inputs'
    verify_inputs(inputs)
    roster = s.load(inputs/'sources.json')
    fence = s.load(inputs/'author-fence.json')
    frozen, history, summary = s.reserve(root,layer)
    authors,titles,spans,_,key,revisions,missing = frozen
    if missing:
        raise ValueError('Unresolved earlier witnesses')
    windows = {x[i:i+12] for x in spans for i in range(len(x)-11)}
    output=[]
    corpus = s.load(inputs/'corpus.json')
    for card,reference in zip(roster['works'],fence['works'],strict=True):
        a,t,rev = card['author'],card['title'],card['revision']
        if key(a) in authors or key(s.matched.base_title(t)) in titles or rev in revisions:
            raise ValueError(f'An admitted work has prior exposure: {card}')
        if reference['prior_records'] != history.get(key(a),[]):
            raise ValueError('Changed individual author history')
        raw = (inputs/'editions'/f'{rev}.wiki').read_bytes()
        if s.matched.digest(raw)!=card['wiki_sha256']:
            raise ValueError('Changed anthology witness')
        author,title,edition,groups = s.matched.read_work(raw.decode(),card['page'],card['genre'])
        p = card['period_evidence']
        vol = int(edition.split('卷')[-1])
        cat = inputs/'catalog'/f"{vol}-{p['catalog_revision']}.wiki"
        pm = s.strict.date_work(cat.read_text(),author,card['page'],title,vol)
        if any(p[k]!=pm[k] for k in pm) or p['stratum']!=s.strict.date_stratum(pm['marker']):
            raise ValueError('Catalogue date not reproducible')
        s.strict.screen_work(raw.decode(),card['page'],title,card['genre'],groups,p)
        rows = s.matched.build_rows(card['work_id'],a,card['genre'],groups,key,s.TARGETS)
        if rows!=[r for r in corpus if r['work_id']==card['work_id']]:
            raise ValueError('Complete editorial sentences or spaced positions changed')
        for row in rows:
            line=key(row['text'])
            if len(line)>=6 and line in spans or any(line[i:i+12] in windows for i in range(len(line)-11)):
                raise ValueError('An earlier screened work shares the text')
        dates=[(r['id'],m[0]) for r in rows for m in s.strict.YEAR.finditer(r['text'])]
        output.append(dict(work_id=card['work_id'],author=a,title=t,period_pair=card['period_pair'],
                           catalogue=p,witness_revision=rev,dates=dates,documented_prior_records=len(reference['prior_records'])))
    with TemporaryDirectory(dir=study/'audit') as temp:
        tmp=Path(temp)
        (tmp/'screen').symlink_to(study/'screen',target_is_directory=True)
        replay=tmp/'supplement'
        out=replay/'inputs'
        out.mkdir(parents=True)
        for name in ('catalog','editions'):
            copytree(inputs/name,out/name)
        copyfile(inputs/'fetched-revisions.json',out/'fetched-revisions.json')
        with patch.object(s,'reserve',return_value=(copy.deepcopy(frozen),history,summary)),patch.object(net,'editions_query',return_value=[]):
            s.acquire(root,replay)
        for name in list(s.load(inputs/'source-seal.json'))+['source-seal.json']:
            if (inputs/name).read_bytes()!=(out/name).read_bytes():
                raise ValueError(f'Offline source replay changed {name}')
    s.matched.save(study/'audit/supplement-source-review.json',dict(works=output,
             sealed_source=s.matched.digest((inputs/'source-seal.json').read_bytes()),offline_replay=True,
             protected_authors=len(authors),prior_text_units=len(spans),unique_prior_12_character_windows=len(windows)))


if __name__=='__main__':
    audit(*map(Path,sys.argv[1:]))
