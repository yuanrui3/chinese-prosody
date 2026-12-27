"""Seal whole Tang works for repeated blind grading using pinned Gilbreth editions."""
from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

# Each pair has a dated career in the same named era, supported by its anthology biography.
# The order and four witness revisions are independent of any reader outputs.
INITIAL = [
    (1, 'fu', '潘孟陽', '天道運行成歲賦（以題為韻） (潘孟陽)', 8735863, '527-8733718.wiki', '元和初為大理卿', '元和'),
    (1, 'prose', '王紹', '請禁私藏錢奏', 1976114, '446-8733621.wiki', '元和初檢校尚書右僕射', '元和'),
    (2, 'fu', '周繇', '夢舞鍾馗賦（以「德至前王，始觀神跡」為韻）', 2401962, '812-505597.wiki', '咸通十三年進士', '咸通'),
    (2, 'prose', '劉瞻', '請釋醫官韓福建省召康仲殷宗族疏', 1975963, '747-505530.wiki', '咸通中拜戶部侍郎', '咸通'),
]
ALT = 1933352
OLDER = 'shortlist-transfer-ESxNcIpj'


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, obj):
    contents = (json.dumps(obj, ensure_ascii=False, indent=2) + '\n').encode()
    if path.exists():
        if path.read_bytes() != contents:
            raise ValueError(f'Frozen file differs: {path}')
        return
    with path.open('xb') as stream:
        stream.write(contents)


def assemble(root, run):
    earlier = root/'results'/OLDER
    sys.path.insert(0, str(earlier/'code'))
    from data.phonology.modern import ARCHIVE
    from src import shortlist_sources as sources
    from src import masked_rhyme_sources as masked
    from src.semicolon_turn_sources import variant_families
    from src.yu_review_sources import norm, SENTENCES
    variants = variant_families(root/'data/raw/phonology'/ARCHIVE)
    def key(s):
        return norm(s).translate(variants)
    src = run/'inputs'
    frame = read(src/'source-frame.json')
    reserved_authors, reserved_titles = set(frame['authors']), set(frame['titles'])
    reserved_revs = set(frame['revisions'])
    reserved_texts = set(frame['protected'])
    old_windows = {t[n:n+12] for t in reserved_texts for n in range(len(t)-11)}
    log_titles = set(frame['logtitles'])
    catalog_pairs = {tuple(row) for row in frame['works']}
    author_catalogued = {key(a) for a,t,_ in catalog_pairs if t in log_titles}
    rows, works = [], []
    revision_map = read(run/'fetched-revisions.json')
    checked_editions = {}
    for pair,genre,author,page,revision,catalog,bio_note,era in INITIAL:
        if key(author) in reserved_authors or key(masked.base_title(page)) in reserved_titles or revision in reserved_revs:
            raise ValueError(f'Previous work or author exposure: {page}')
        if page in log_titles or (author,page,catalog) not in catalog_pairs:
            raise ValueError(f'Previously screened or missing source heading: {page}')
        if revision_map.get(page) != revision:
            raise ValueError(f'Unpinned revision: {page}')
        edition = run/'editions'/f'{revision}.wiki'
        raw = edition.read_text()
        checked_editions[str(edition.relative_to(run))] = digest(edition)
        def field(k):
            return re.search(masked.FIELD % k,raw,re.I)[1].strip()
        assert field('author')==author and field('times')=='唐'
        title = field('title')
        assert masked.base_title(title)==masked.base_title(page)
        volume,catrev = map(int,catalog[:-5].split('-'))
        assert field('from')==f'全唐文/卷{volume:04}'
        assert any(n==catalog and bio_note in b for _,n,b in frame['bio'][author])
        cf = earlier/'screen/inputs/catalog'/catalog
        assert '{{:'+page+'}}' in cf.read_text() and bio_note in cf.read_text()
        if genre=='fu':
            assert '為韻' in title
        else:
            assert '為韻' not in title and sources.matched.title_genre(title) in {'奏','疏'}
        blocks = re.findall(r'<onlyinclude>(.*?)</onlyinclude>',raw,re.S)
        assert len(blocks)==1
        body = blocks[0]
        intervention = None
        if revision==2401962:
            alt = run/'editions'/f'{ALT}.wiki'
            assert '祛沉痾而頓愈，痒御體以猶寒。' in ''.join(alt.read_text().split())
            assert body.count('<疒幸>')==1
            body=body.replace('<疒幸>','痒')
            checked_editions[str(alt.relative_to(run))]=digest(alt)
            intervention=dict(primary_spelling='<疒幸>',display='痒',alternative_revision=ALT,
                              source='《古今圖書集成》 transcription; wording of the other characters follows 《全唐文》.')
        assert not re.search(r'[{}\[\]<>□�]',body) and not sources.matched.LACUNA.search(body)
        groups=[]
        for line in body.splitlines():
            text=''.join(line.split())
            if text:
                sentences=SENTENCES.findall(text)
                assert ''.join(sentences)==text and all(key(t) for t in sentences)
                groups.append(sentences)
        wid=f'W{len(works)+1:03}'
        order=0
        for i,g in enumerate(groups,1):
            for n,t in enumerate(g):
                order+=1
                cleaned=key(t)
                if (len(cleaned)>=6 and cleaned in reserved_texts) or any(cleaned[k:k+12] in old_windows for k in range(len(cleaned)-11)):
                    raise ValueError(f'Content overlap in {wid}: {t}')
                rows.append(dict(id=f'{wid}-S{order:03}',work_id=wid,author=author,genre=genre,period_pair=pair,
                                 section=f'P{i:02}',order=order,text=t,before=g[max(0,n-2):n],after=g[n+1:n+3],
                                 has_alternate_glyph=bool(intervention and '痒禦體以猶寒' in t)))
        works.append(dict(work_id=wid,period_pair=pair,wave=1,genre=genre,author=author,page=page,title=title,
                          edition=field('from'),revision=revision,url=f'https://zh.wikisource.org/w/index.php?oldid={revision}',
                          wiki_sha256=digest(edition),era=era,period_evidence=bio_note,catalog_revision=catrev,
                          catalog_sha256=digest(cf),sentences=order,editing=intervention,
                          prior_indexed_other_title=key(author) in author_catalogued,
                          prior_body_or_author_ratings=False,
                          rights='Chinese Wikisource contributors CC BY-SA 4.0, underlying Tang works public domain.'))
    if len({w['author'] for w in works})!=len(works) or len({r['id'] for r in rows})!=len(rows):
        raise ValueError('Duplicate author or target identifier')
    save(src/'sources.json',dict(works=works,coverage='All complete editorial sentences in the four listed bodies',
                                  frame_sha256=digest(src/'source-frame.json'),reserved_counts=dict(
                                      authors=len(reserved_authors),titles=len(reserved_titles),
                                      revisions=len(reserved_revs),protected_texts=len(reserved_texts)),
                                  qualifications=['Era matched by author activity. Date of composition is generally unknown.',
                                      'First wave targeted explicitly prescribed rhyme, including title-word assignment.',
                                      'Prose controls are memorials, with different whole-work sentence counts.']))
    save(src/'corpus.json',rows)
    save(src/'source-seal.json',{**{'inputs/'+n:digest(src/n) for n in ('corpus.json','sources.json','source-frame.json')},
                                 **checked_editions,'code/written-reliability-sources.py':digest(Path(__file__))})
    print('Sealed',len(works),'works;',len(rows),'sentences.',dict(Counter(r['genre'] for r in rows)))


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('run',type=Path)
    args=parser.parse_args()
    assemble(args.root.resolve(),args.run.resolve())
