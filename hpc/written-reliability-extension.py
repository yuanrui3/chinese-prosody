"""Freeze complete, independently dated works from the second source frame."""
from collections import Counter
from hashlib import sha256
import json
from os.path import relpath
from pathlib import Path
import re
import sys


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, value):
    data=(json.dumps(value,ensure_ascii=False,indent=2)+'\n').encode()
    if path.exists():
        if path.read_bytes()!=data:
            raise ValueError(f'Frozen record differs: {path}')
        return
    with path.open('xb') as out:
        out.write(data)


def under_author(raw, author, title):
    headings=list(re.finditer(r'^([=]+)[ \t]*(.*?)[ \t]*\1[ \t]*$',raw,re.M))
    for i,h in enumerate(headings):
        name=re.sub(r'^\[\[Author:([^|\]]+)(?:\|[^\]]*)?\]\]$',r'\1',h[2].strip(),flags=re.I)
        if name!=author:
            continue
        end=next((later.start() for later in headings[i+1:] if len(later[1])<=len(h[1])),len(raw))
        if '{{:'+title+'}}' in raw[h.end():end]:
            return True
    return False


def assemble(root, base):
    previous=root/'results/shortlist-transfer-ESxNcIpj'
    sys.path.insert(0,str(previous/'code'))
    from src import masked_rhyme_sources as masked
    from src import shortlist_sources as previous_study
    from src import shortlist_supplement as supplement
    from src.semicolon_turn_sources import variant_families
    from src.yu_review_sources import norm, SENTENCES
    from data.phonology.modern import ARCHIVE
    variants=variant_families(root/'data/raw/phonology'/ARCHIVE)
    def key(s):
        return norm(s).translate(variants)
    ext=base/'extension'
    files=ext/'inputs'
    plan=read(files/'fixed-candidates.json')
    exposure=read(files/'exposure.json')
    frame=read(base/'inputs/frontier.json')
    first=read(base/'inputs/source-frame.json')
    first_corpus=read(base/'inputs/corpus.json')
    source_map=read(ext/'fetched-revisions.json')
    forbidden_authors=set(frame['protected_authors'])|{key(r['author']) for r in first_corpus}
    forbidden_titles=set(frame['protected_titles'])
    forbidden_revs=set(frame['revisions'])
    protected={s for s in first['protected'] if len(s)>=6}
    protected.update(key(r['text']) for r in first_corpus)
    previous_editions=set()
    for src in supplement.source_folders(root, base):
        if base in src.parents:
            continue
        index=src/'fetched-revisions.json'
        if not index.exists():
            continue
        for revision in read(index).values():
            if revision in previous_editions:
                continue
            path=src/'editions'/f'{revision}.wiki'
            if not path.exists():
                raise ValueError(f'Missing older fetched edition {path}')
            previous_editions.add(revision)
            for b in re.findall(r'<onlyinclude>(.*?)</onlyinclude>',path.read_text(),re.S):
                for unit in re.split('[。！？\n]',b):
                    t=key(unit)
                    if len(t)>=6:
                        protected.add(t)
    windows={t[i:i+12] for t in protected for i in range(len(t)-11)}
    cards,corpus,log=[],[],[]
    accepted_authors=set()
    for proposed_pair in sorted({c['period_pair'] for c in plan}):
        group=[c for c in plan if c['period_pair']==proposed_pair]
        assert len(group)==2 and group[0]['era']==group[1]['era'] and [c['genre'] for c in group]==['fu','prose']
        pending_cards,pending_rows=[],[]
        reasons=[]
        for q in group:
            label,author,page,era,cat=q['genre'],q['author'],q['page'],q['era'],q['catalog']
            row_exp=next(x for x in exposure['works'] if x['author']==author and x['page']==page)
            for heading, observations in exposure['prior_core_hits'].items():
                for value,location in observations:
                    if key(value.removeprefix('Author:'))==key(author) or key(masked.base_title(value))==key(masked.base_title(page)):
                        reasons.append(f'previous archive occurrence: {heading}, {value}, {location}')
            if key(author) in forbidden_authors or key(author) in accepted_authors or key(masked.base_title(page)) in forbidden_titles:
                reasons.append(f'reserved author or title: {author} {page}')
            rid=source_map[page]
            if rid in forbidden_revs or rid in previous_editions:
                reasons.append(f'reserved revision: {rid}')
            raw_path=ext/'editions'/f'{rid}.wiki'
            raw=raw_path.read_text()
            field=lambda s:re.search(masked.FIELD % s,raw,re.I)[1].strip()
            title=field('title')
            vol,cat_r=map(int,cat[:-5].split('-'))
            body_author=field('author')
            permitted_alias=(author,body_author)==('韓思復','韓思複') and rid==1976744
            if body_author!=author and not permitted_alias:
                reasons.append(f'Witness credits {body_author}, candidate catalogue biographical match was {author}.')
            if key(body_author) in forbidden_authors:
                reasons.append(f'Reserved body credit: {body_author}')
            assert field('times')=='唐' and field('from')==f'全唐文/卷{vol:04}'
            assert masked.base_title(title)==masked.base_title(page)
            section_field=re.search(masked.FIELD % 'section',raw,re.I)
            rubric_title=title+(section_field[1].strip() if section_field else '')
            assert (bool(masked.RUBRIC.search(rubric_title)) or '以題為韻' in rubric_title) == (label=='fu')
            assert label=='fu' or previous_study.matched.title_genre(title) in {'奏','疏'}
            local_cat=previous/'screen/inputs/catalog'/cat
            if not local_cat.exists():
                local_cat=base/'inputs/additional-catalogs'/cat
            assert '{{:'+page+'}}' in local_cat.read_text()
            if not under_author(local_cat.read_text(),author,page):
                reasons.append(f'Author is outside the actual catalogue heading for {page}.')
            assert any(n==cat and q['note'] in note for _,n,note in frame['allbios'][author])
            b=re.findall(r'<onlyinclude>(.*?)</onlyinclude>', raw,re.S)
            assert len(b)==1
            text=b[0]
            editing=None
            if rid==8733697:
                other=ext/'editions/kanripo-0615.txt'
                join=re.sub(r'\s|¶','',other.read_text())
                assert '裁眾管而聲隨。始飂飂兮清越。終杳杳以逶迤。' in join
                assert text.count('[QM50]]')==1
                text=text.replace('[QM50]]','飂飂')
                editing=dict(original='[QM50]]',display='飂飂',source=read(files/'kanripo.json'))
            if rid==8731104:
                token='{{參|玄冥|「玄」字原書避清康熙帝名諱刻作「元」，今回改。}}'
                assert text.count(token)==1
                text=text.replace(token,'玄冥')
                editing=dict(display='玄冥',note='Rendered edition annotation restores 玄冥 from the Qing taboo substitution 元冥.')
            if re.search(r'[{}\[\]<>□�]',text) or previous_study.matched.LACUNA.search(text):
                reasons.append(f'Unresolved body markup or missing text {page}')
            wid=f'E{2*proposed_pair-5+(label=="prose"):03}'
            n=0
            for pn,line in enumerate((s for s in text.splitlines() if s.strip()),1):
                line=''.join(line.split())
                units=SENTENCES.findall(line)
                if ''.join(units)!=line or not all(key(t) for t in units):
                    reasons.append(f'Incomplete segmentation at {page}')
                for i,unit in enumerate(units):
                    n+=1
                    normtext=key(unit)
                    if len(normtext)>=6 and normtext in protected:
                        reasons.append(f'Complete older text shared: {unit}')
                    matches=[normtext[j:j+12] for j in range(len(normtext)-11) if normtext[j:j+12] in windows]
                    if matches:
                        reasons.append(f'Older text overlap {wid}: {matches}')
                    pending_rows.append(dict(id=f'{wid}-S{n:03}',work_id=wid,author=author,genre=label,
                                             period_pair=proposed_pair,section=f'P{pn:02}',order=n,text=unit,
                                             before=units[max(0,i-2):i],after=units[i+1:i+3],
                                             has_alternate_glyph=bool(editing and editing['display'] in unit)))
            pending_cards.append(dict(work_id=wid,period_pair=proposed_pair,wave=1+(proposed_pair-1)//2,genre=label,
                                 author=author,edition_author=body_author,page=page,title=rubric_title,era=era,period_evidence=q['note'],catalog_revision=cat_r,
                                 catalog_sha256=digest(local_cat),revision=rid,url=f'https://zh.wikisource.org/w/index.php?oldid={rid}',
                                 wiki_sha256=digest(raw_path),edition=field('from'),sentences=n,editing=editing,
                                 source_replacement=q.get('source_replacement'),
                                 prior_title_catalogue_screen=row_exp['prior_titleonly_this_text'],
                                 prior_credited_author_and_fetched_work=False,
                                 rights='Ancient works public domain; Chinese Wikisource contributors CC BY-SA 4.0.'))
        log.append(dict(period_pair=proposed_pair,reasons=reasons))
        if not reasons:
            cards.extend(pending_cards)
            corpus.extend(pending_rows)
            for w in pending_cards:
                accepted_authors.add(key(w['author']))
            for row in pending_rows:
                txt=key(row['text'])
                protected.add(txt)
                windows.update(txt[i:i+12] for i in range(len(txt)-11))
    if not cards:
        raise ValueError(f'No qualified matched pairs: {log}')
    save(files/'sources.json',dict(works=cards,source_screen=log,preexisting_fetched_editions=len(previous_editions),
                                   prior_frame_size=len(frame['eligible']),prospective_pairs=len(plan)//2,
                                   screened_criteria='Same-era named career evidence, attributed prescribed-rhyme rhapsody, a different-author contemporary memorial, and no earlier fetched or graded author or text; a catalogue title alone is permitted.'))
    save(files/'corpus.json',corpus)
    paths=[files/n for n in ('sources.json','corpus.json','fixed-candidates.json','exposure.json','kanripo.json')]
    paths.extend([Path(__file__),ext/'code/audit.py',base/'code/secondary-frame.py',base/'inputs/frontier.json',
                  base/'inputs/source-seal.json',ext/'editions/kanripo-0615.txt'])
    paths.extend(ext/'editions'/f"{w['revision']}.wiki" for w in cards)
    save(files/'source-seal.json',{relpath(p,ext):digest(p) for p in paths})
    print('Pairs',len(cards)//2,'sentences',len(corpus),dict(Counter(r['genre'] for r in corpus)))
    print('Source decisions',json.dumps(log,ensure_ascii=False))


if __name__=='__main__':
    assemble(*map(lambda s:Path(s).resolve(),sys.argv[1:]))
