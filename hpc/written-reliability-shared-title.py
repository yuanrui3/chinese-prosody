"""Seal new authors' full compositions on previously encountered assigned Tang examination topics."""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import runpy
import sys


# Exactly the author roster identified by the independent title-collision census.
AUTHORS = '石鎮 蔣至 孫翊仁 房寬 韓液 婁元穎 竇從直 叔孫元觀 陸復禮 陳左流 夏方慶 柳道倫 趙殷輅 郭炯 杜周士 鄭式方 李彥芳'.split()
ERAS = ('天寶', '元和', '貞元', '穆宗', '太和')
# Small, finite independent memorial frame, set from bios and source titles before fetching any bodies.
# Two Tianbao leads from Qi Huan were written in Kaiyuan. Li Linfu's Tianbao birthday memorial
# is jointly submitted in Cefu Yuangui. Neither enters this sole-author era-matched set.
PROSE = {
    '天寶': [('源涓','上雲氣圖奏'),('皇甫惟明','上龍馬奏'),('孔璋','理李邕疏'),('章仇兼瓊','請令吐蕃入奏奏')],
    '貞元': [('關播','請刪去武成王廟十哲奏'),('裴堪','請祀嶽瀆親申拜禮奏')],
    '元和': [('程異','請勒停置茶鹽店奏'),('李元素','請禁以降誕日為節假奏')],
    '穆宗': [('崔杞','奏罷參酌院疏')],
    '太和': [('李從易','請修備從祀功臣幕席奏'),('孫革','請諸局郎勿用流外人疏')]
}


def load(path):
    return json.loads(path.read_bytes())


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def require(value, reason):
    if not value:
        raise ValueError(reason)


def run(base):
    root = base.parents[1]
    old = root/'results/shortlist-transfer-ESxNcIpj'
    sys.path.insert(0,str(old/'code'))
    from data.phonology.modern import ARCHIVE
    from src import masked_rhyme_sources as masked
    from src import semantic_turn_sources as source
    from src import shortlist_supplement as supplement
    from src.work_weighted_sources import LACUNA
    from src.semicolon_turn_sources import variant_families
    from src.yu_review_sources import norm, SENTENCES
    ext = base/'extension'
    helper = ext/'code/written-reliability-extension.py'
    util = runpy.run_path(str(helper))
    save, under_author = util['save'], util['under_author']
    shared = base/'shared-title'
    inputs = shared/'inputs'
    editions = shared/'editions'
    inputs.mkdir(parents=True,exist_ok=True)
    editions.mkdir(exist_ok=True)
    variants = variant_families(root/'data/raw/phonology'/ARCHIVE)
    def key(s):
        return norm(s).translate(variants)
    firstfile, frontierfile = base/'inputs/source-frame.json',base/'inputs/frontier.json'
    first,frontier = load(firstfile),load(frontierfile)
    logtitles, reserve = set(first['logtitles']),set(frontier['protected_authors'])
    require(len(set(AUTHORS)) == 17, 'Candidate roster changed')
    extra_files = [base/'inputs/corpus.json', ext/'inputs/corpus.json',ext/'inputs/fixed-candidates.json',
                   ext/'history/source-screen-1/inputs/fixed-candidates.json', helper,firstfile,frontierfile]
    prior_works = load(base/'inputs/sources.json')['works'] + load(ext/'inputs/sources.json')['works']
    other_rosters = [r for f in extra_files[2:4] for r in load(f)]
    reserve.update(key(r['author']) for r in prior_works+other_rosters)
    prior_pages = {r['page'] for r in prior_works+other_rosters}
    prior_revs = set(frontier['revisions']) | {r['revision'] for r in prior_works}
    opened_topics=defaultdict(list)
    protected=set(first['protected'])
    edition_evidence={}
    for source_dir in supplement.source_folders(root,base):
        index=source_dir/'fetched-revisions.json'
        if base in source_dir.parents or not index.exists():
            continue
        for title,revision in load(index).items():
            if revision in edition_evidence:
                continue
            f=source_dir/'editions'/f'{revision}.wiki'
            require(f.is_file(),f'Missing old source {f}')
            raw=f.read_text()
            edition_evidence[revision]=str(f.relative_to(root))
            am=re.search(masked.FIELD%'author',raw,re.I)
            tm=re.search(masked.FIELD%'title',raw,re.I)
            if am and tm:
                oldauthor=am[1].strip()
                reserve.add(key(oldauthor))
                opened_topics[key(masked.base_title(title))].append(dict(
                    author=oldauthor,page=title,revision=revision,origin='previously opened witness'))
            for whole in re.findall(r'<onlyinclude>(.*?)</onlyinclude>',raw,re.S):
                protected.update(key(s) for s in re.split('[。！？\n]',whole) if len(key(s))>=6)
    # Check previously credited authors in all earlier source registries (including alternates).
    audit=runpy.run_path(str(old/'audit/shortlist-enrollment-check.py'))
    oldrecords=set(audit['candidates'](root,old))
    for sd in supplement.source_folders(root,base):
        if (sd/'sources.json').is_file():oldrecords.add(sd/'sources.json')
    core_hits=defaultdict(set)
    all_authors=set(AUTHORS)|{a for candidates in PROSE.values() for a,t in candidates}
    author_lookup={key(a):a for a in all_authors}
    for f in sorted(oldrecords):
        if base in f.parents:continue
        for node in audit['nodes'](load(f)):
            names=[node.get('author','')]+[k[7:] for k in node if k.startswith('Author:')]
            for a in names:
                if isinstance(a,str) and key(a) in author_lookup:
                    reserve.add(key(a));core_hits[author_lookup[key(a)]].add(str(f.relative_to(root)))
    for a,t,c in first['works']:
        if t in logtitles:
            opened_topics[key(masked.base_title(t))].append(dict(author=a,page=t,catalog=c,origin='previously screened title'))
    for f in extra_files[:2]:
        protected.update(key(r['text']) for r in load(f))
    windows={s[i:i+12] for s in protected for i in range(len(s)-11)}
    old_titles=set(first['titles'])
    candidates=[]
    def row(a,t,c,g,era=None):
        b=next((b for _,cat,b in frontier['allbios'].get(a,[]) if cat==c),'')
        if era is None:
            era=next((e for e in ERAS if e in b),None)
        note=next((x for x in re.split(r'[，。；]',b) if era and era in x),None)
        return dict(author=a,page=t,catalog=c,genre=g,era=era,note=note)
    for a,t,c in first['works']:
        if (a in AUTHORS and '為韻' in t and '賦' in t and key(a) in key(t) and t not in logtitles
                and key(masked.base_title(t)) in old_titles):
            candidates.append(row(a,t,c,'fu'))
    require(len(candidates)==20 and {r['author'] for r in candidates}==set(AUTHORS),'Frozen 20-heading / 17-author frame changed')
    controls=[]
    for era, fixed in PROSE.items():
        for a,t in fixed:
            hits=[c for aa,tt,c in frontier['allworks'] if a==aa and t==tt]
            require(len(hits)==1,f'Source ambiguity for {a} {t}')
            controls.append(row(a,t,hits[0],'prose',era))
    def order(r):
        return int(r['catalog'].split('-')[0]),r['author'],r['page']
    candidates.sort(key=order);controls.sort(key=order)
    plan=dict(candidates=candidates,memorial_candidates=controls,limit=4,ordered_by='ascending volume, author, full title',
              sampling='first eligible independent-author and unique-topic rhapsody with unused matching-era memorial; one work per author',
              prior_credited_authors={a:sorted(files) for a,files in core_hits.items()},
              scope='Secondary transfer to shared examination topics, previously unexamined author and body; complete historical works.')
    save(inputs/'plan.json',plan)
    allrows=candidates+controls
    manifest=load(shared/'fetched-revisions.json') if (shared/'fetched-revisions.json').exists() else {}
    # Fetch only from the sealed candidate frame. Retain original page revisions and every exclusion.
    fetch=[r['page'] for r in allrows if key(r['author']) not in reserve and r['era'] and r['note'] and r['page'] not in prior_pages]
    for i in range(0,len(fetch),15):
        source.fetch_works(editions,fetch[i:i+15],manifest)
    prior_revs.update(edition_evidence)
    log=[]; qualified=[]; files_checked=set()
    for q in allrows:
        a,t,g=q['author'],q['page'],q['genre']; reasons=[]
        if key(a) in reserve or t in prior_pages:reasons.append('Author or work used or examined in another frame')
        if not q['era'] or not q['note']:reasons.append('No named, matched active era in anthology biography')
        if g=='prose' and key(masked.base_title(t)) in frontier['protected_titles']:reasons.append('Memorial has a previously reserved title')
        topic=key(masked.base_title(t))
        controls_for_topic=[r for r in opened_topics[topic] if key(r['author'])!=key(a)]
        if g=='fu' and not controls_for_topic:reasons.append('No separately credited earlier record under this title')
        e=dict(**q,reasons=reasons,earlier_topic_witnesses=controls_for_topic if g=='fu' else [])
        log.append(e)
        if reasons:continue
        rid=manifest.get(t)
        if not rid:reasons.append('No pinned source returned');continue
        ed=editions/f'{rid}.wiki';files_checked.add(ed); raw=ed.read_text()
        def field(k):
            m=re.search(masked.FIELD%k,raw,re.I)
            return m[1].strip() if m else ''
        cat=old/'screen/inputs/catalog'/q['catalog']
        if not cat.exists():cat=base/'inputs/additional-catalogs'/q['catalog']
        files_checked.add(cat)
        title=field('title');vol,catrev=map(int,q['catalog'][:-5].split('-'))
        if not under_author(cat.read_text(),a,t) or field('author')!=a:reasons.append('Pinned catalogue or witness attribution mismatch')
        if q['note'] not in cat.read_text():reasons.append('Career note absent from the pinned catalogue')
        if rid in prior_revs:reasons.append('Body fetched in earlier work')
        if field('times')!='唐' or field('from')!=f'全唐文/卷{vol:04}':reasons.append('Epoch or edition mismatch')
        if key(masked.base_title(title))!=topic:reasons.append('Source title changed')
        ht=title+field('section')
        if g=='fu' and ('為韻' not in ht or not masked.RUBRIC.search(ht) and '以題為韻' not in ht):
            # A number of genuine Tang headings give the assigned words without modern quote marks.
            if not re.search(r'以[\u3400-\u9fff]{3,16}為韻',ht):reasons.append('Source does not document assigned rhymes')
        if g=='prose' and source.title_genre(title) not in {'奏','疏'}:reasons.append('Not a standalone memorial')
        bodies=re.findall(r'<onlyinclude>(.*?)</onlyinclude>',raw,re.S)
        if len(bodies)!=1:reasons.append('No single complete body');continue
        body=bodies[0]
        if re.search(r'[{}\[\]<>□�]',body) or LACUNA.search(body):
            reasons.append('Unresolved markup or lacuna in witness');continue
        parsed=[]
        for line in body.splitlines():
            clean=''.join(line.split())
            if not clean:continue
            parts=SENTENCES.findall(clean)
            if ''.join(parts)!=clean or not all(key(s) for s in parts):reasons.append('Incomplete sentence segmentation');continue
            for unit in parts:
                k=key(unit)
                if len(k)>=6 and k in protected or any(k[i:i+12] in windows for i in range(len(k)-11)):
                    reasons.append('Known sentence or contiguous twelve-character overlap with opened earlier bodies')
            parsed.append(parts)
        if not parsed:reasons.append('Empty body')
        e['revision']=rid;e['sentences']=sum(map(len,parsed));e['reasons']=list(dict.fromkeys(reasons))
        if not reasons:
            card=dict(author=a,genre=g,page=t,title=ht,era=q['era'],period_evidence=q['note'],edition=field('from'),
                      catalog_revision=catrev,catalog_sha256=hash_file(cat),revision=rid,wiki_sha256=hash_file(ed),
                      url=f'https://zh.wikisource.org/w/index.php?oldid={rid}',sentences=e['sentences'],
                      prior_topic=controls_for_topic if g=='fu' else [],prior_body_or_author_ratings=False,
                      rights='Underlying Tang original public domain; Chinese Wikisource contributions CC BY-SA 4.0.')
            qualified.append((e,card,parsed))
    selected=[];rows=[];taken=set();topics=set();new_windows=set();new_text=set()
    def textkeys(entry):
        cleaned={key(s) for grp in entry[2] for s in grp}
        return {s for s in cleaned if len(s)>=6}, {s[i:i+12] for s in cleaned for i in range(len(s)-11)}
    n=0
    for far in [item for item in qualified if item[1]['genre']=='fu']:
        e,w,_=far;topic=key(masked.base_title(w['title']));twin,fwin=textkeys(far)
        if n>=4:e['selection']='Capacity reached';continue
        if w['author'] in taken or topic in topics:e['selection']='Author or assigned title already selected';continue
        if twin&new_text or fwin&new_windows:e['selection']='Overlap with earlier selected pair';continue
        control=None
        for c in qualified:
            m=c[1]
            if m['genre']!='prose' or m['era']!=w['era'] or m['author'] in taken:continue
            tx,wx=textkeys(c)
            if not tx&(new_text|twin) and not wx&(new_windows|fwin):control=c;break
        if not control:e['selection']='No remaining qualified same-era memorial';continue
        pair=20+n;n+=1;topics.add(topic)
        for entry in [far,control]:
            decision,card,grps=entry;decision['selection']=f'Enrolled in pair {pair}'
            wid=f'H{len(selected)+1:03}';taken.add(card['author'])
            selected.append(dict(card,work_id=wid,period_pair=pair,wave=(n+1)//2))
            seq=0
            for j,grp in enumerate(grps,1):
                for k,s in enumerate(grp):
                    seq+=1
                    rows.append(dict(id=f'{wid}-S{seq:03}',work_id=wid,period_pair=pair,author=card['author'],
                                     genre=card['genre'],order=seq,section=f'P{j:02}',text=s,
                                     before=grp[max(0,k-2):k],after=grp[k+1:k+3]))
            ts,ws=textkeys(entry); new_text.update(ts);new_windows.update(ws)
    for entry in log:
        entry.setdefault('selection','Excluded during source screen' if entry['reasons'] else 'Qualified memorial not selected')
    save(inputs/'screen.json',log)
    save(inputs/'sources.json',dict(works=selected,source_frame='Previously encountered examination title; fresh credited body and author',
        eligible_author_count=len(AUTHORS),heading_count=len(candidates),source_screen='inputs/screen.json',
        source_qualifications='Career-era matches, generally without individual composition dates. Includes every complete sentence.'))
    save(inputs/'corpus.json',rows)
    local=[inputs/p for p in ('corpus.json','sources.json','screen.json','plan.json')]
    pointers=extra_files+[shared/'fetched-revisions.json',Path(__file__)]
    # Copies of catalogue hash values already appear in the individual cards. Bind the external references in the private history.
    save(inputs/'supporting-hashes.json',{str(p.relative_to(root)):hash_file(p) for p in sorted(files_checked|set(pointers))})
    save(inputs/'source-seal.json',{str(p.relative_to(shared)):hash_file(p) for p in local+[inputs/'supporting-hashes.json',Path(__file__),shared/'fetched-revisions.json']+sorted(p for p in files_checked if shared in p.parents)})
    print(json.dumps(dict(pairs=n,totals=dict(Counter(r['genre'] for r in rows)),
                          works=[[s['work_id'],s['author'],s['page'],s['sentences']] for s in selected],
                          excluded=[[e['author'],e['page'],e['reasons']] for e in log if e['reasons']]),ensure_ascii=False))

if __name__=='__main__':
    run(Path(sys.argv[1]).resolve())
