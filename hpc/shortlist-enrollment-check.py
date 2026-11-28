"""Independently compare the supplementary source roster with earlier source archives."""

import argparse
import ast
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata


HEADER = re.compile(r'^([=]+)\s*(.+?)\s*\1\s*$', re.M)
AUTHOR = re.compile(r'\|\s*author\s*=\s*([^|\n}]+)', re.I)
POSITIVE = re.compile(r'^(eligible|accepted|selected|fallback|retained|qualified|admit|reserve$)', re.I)
ALIASES = ('元行沖 元澹 元淡', '馬總 馬摠 馬揔', '宋言 宋岳 宋嶽', '盧宏正 盧弘正 盧弘止',
           '白行簡 白知退', '李益 李君虞', '陸淳 陸質', '苗秀 苗芳', '徐寅 徐夤',
           '房元齡 房玄齡 房喬', '劉知幾 劉子玄 劉子元', '孫邰 孫郃 孫郁 孫合 孫希韓',
           '王泠然 王冷然 王仲清', '吳融 吳子華', '杜頠 杜顏 杜顔', '沈顏 沈顔 沈可鑄',
           '危全諷 危上諫', '鄭瀆 鄭渎')


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def strict_folder(run):
    archived = run/'strict-archive/screen/inputs'
    return archived if archived.is_dir() else run/'screen/inputs'


def candidates(root, run):
    names = ('sources.json', '*-sources.json', '*witness.json', 'works.json', 'units.json', 'rows.json',
             'corpus.json', 'train-?.json', 'holdout.json', 'candidate-index.json')
    found = set()
    for archive in (root/'results').iterdir():
        if archive == run or not archive.is_dir():
            continue
        places = [archive, archive/'inputs', archive/'source-provenance', archive/'provenance']
        places.extend(archive.glob('*/inputs'))
        for folder in places:
            for name in names:
                found.update(folder.glob(name))
        enriched = archive/'results/enriched-reference.json'
        if enriched.is_file():
            found.add(enriched)
    strict = strict_folder(run)
    found.update((strict/'sources.json', strict/'corpus.json'))
    return sorted(found)


def nodes(value):
    if isinstance(value, list):
        for item in value:
            yield from nodes(item)
    elif isinstance(value, dict):
        yield value
        for field, child in value.items():
            if field not in {'screened','earlier_files','reserved','frame','exclusions','catalogs','prior'} and isinstance(child, (list, dict)):
                yield from nodes(child)


def catalogue(raw):
    headings = list(HEADER.finditer(raw))
    for i, item in enumerate(headings):
        credit = re.sub(r'^\[\[Author:([^|\]]+)(?:\|[^\]]*)?\]\]$', r'\1', item[2].strip(), flags=re.I)
        if not re.fullmatch(r'[\u3400-\u9fff]{2,5}', credit):
            continue
        end = next((h.start() for h in headings[i+1:] if len(h[1]) <= len(item[1])), len(raw))
        section = raw[item.end():end]
        for page in re.findall(r'^[ \t]*\{\{:([^{}\n]+)\}\}[ \t]*$', section, re.M):
            yield page, credit, section.split('{{:')[0].strip()


def audit(root, run):
    sys.path.insert(0, str(run/'code'))
    from data.phonology.modern import ARCHIVE
    from src.semicolon_turn_sources import variant_families
    variants = variant_families(root/'data/raw/phonology'/ARCHIVE)

    def characters(v):
        return re.sub(r'[^\u3400-\u9fff\U00020000-\U0003134f]', '', unicodedata.normalize('NFKC',v)).translate(variants)

    def title_key(v):
        return characters(re.split('[（(]', v, maxsplit=1)[0])

    groups = {characters(name): characters(family.split()[0]) for family in ALIASES for name in family.split()}
    def person(v):
        key = characters(v)
        return groups.get(key, key)

    src = run/'supplement/inputs'
    sibling = strict_folder(run)
    for folder in (src,sibling):
        for name, checksum in read(folder/'source-seal.json').items():
            if sha(folder/name)!=checksum:
                raise ValueError(f'Changed sealed source artifact {folder/name}')
    supplemental = read(src/'sources.json')['works']
    strict = read(sibling/'sources.json')['works']
    authors = {person(w['author']):w for w in supplemental}
    older_strict_authors = {person(w['author']):w for w in strict}
    titles = {title_key(w['title']):w for w in supplemental}
    revisions = {w['revision']:w for w in supplemental}
    counts = {'sources':0, 'historical_fetched_titles':0, 'historical_screening_decisions':0}
    problems, new_spans, raw_credits = [], {}, {}
    reserve_hits = defaultdict(set)
    if any(len(ids) != len(supplemental) for ids in (authors, titles, revisions)):
        problems.append('duplicate author, title or revision within the supplementary roster')
    for r in read(src/'corpus.json'):
        text = characters(r['text'])
        if len(text)>=6:
            new_spans.setdefault(text,r['work_id'])
    own_windows = {s[i:i+12]:wid for s,wid in new_spans.items() for i in range(len(s)-11)}

    def compare_text(v,rel):
        s = characters(v)
        if s in new_spans:
            reserve_hits['exact sentence '+new_spans[s]].add(rel)
        for i in range(len(s)-11):
            h = s[i:i+12]
            if h in own_windows:
                reserve_hits['shared twelve characters '+own_windows[h]].add(rel)

    def compare_credit(name,rel):
        who = person(name)
        cohort = authors if rel.startswith(str(sibling.relative_to(root))) else {**authors,**older_strict_authors}
        if who in cohort:
            reserve_hits['credited author '+cohort[who]['author']].add(rel)

    def compare_title(title,rel):
        key = title_key(title)
        if key in titles:
            reserve_hits['previous title '+titles[key]['title']].add(rel)

    locations = candidates(root,run)
    for p in locations:
        rel = str(p.relative_to(root))
        data = read(p)
        counts['sources'] += 1
        for n in nodes(data):
            if isinstance(n.get('author'),str):
                compare_credit(n['author'],rel)
            for field in ('title','wiki_title'):
                if isinstance(n.get(field),str):
                    compare_title(n[field],rel)
            if isinstance(n.get('text'),str):
                compare_text(n['text'],rel)
            for field in ('revision','revision_id'):
                if isinstance(n.get(field), (str,int)) and n[field] in revisions:
                    reserve_hits['previous revision '+str(n[field])].add(rel)
            for k in n:
                if k.startswith('Author:'):
                    compare_credit(k[7:],rel)
                    for v in n[k]:
                        compare_title(v,rel)
    # Historical discovery plans occasionally named authors even when a title was never fetched.
    for module, symbol in (('src/yu_review_sources.py','CANDIDATES'),
                            ('src/cadence_completion.py','SOURCES')):
        path = run/'code'/module
        raw = ast.parse(path.read_text())
        node = next(n for n in raw.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id==symbol)
        plan = ast.literal_eval(node.value)
        if symbol=='CANDIDATES':
            for group in plan.values():
                for name, entries in group:
                    compare_credit(name,module)
                    for title, _ in entries:
                        compare_title(title,module)
        else:
            for name, entries in plan.items():
                compare_credit(name,module)
                for title in entries:
                    compare_title(title,module)
    from src.masked_rhyme_sources import DESIGN_AUTHORS, DESIGN_TITLES
    for a in DESIGN_AUTHORS:
        compare_credit(a,'historical design exclusions')
    for title in DESIGN_TITLES:
        compare_title(title,'historical design exclusions')
    for p in (run/'code/theory/foundations.md',):
        for a,t in re.findall(r'^- [A-F]\. (\S+?), 《([^》]+)》', p.read_text(), re.M):
            compare_credit(a,p.name)
            compare_title(t,p.name)
    for name in ('critic-reading-cases.json','critic-reading-addendum.json','critic-variants.json'):
        for n in nodes(read(run/'code/research'/name)):
            for a in n.get('authors',[]):
                compare_credit(a, name)
            if 'author' in n:
                compare_credit(n['author'],name)
            for k in ('work','title'):
                if isinstance(n.get(k),str):
                    compare_title(n[k],name)
    for p in (root/'data/pilot/passages.jsonl',root/'data/collections/anthology-seed.jsonl'):
        if p.exists():
            for line in p.read_text().splitlines():
                for n in nodes(json.loads(line)):
                    if isinstance(n.get('author'),str):
                        compare_credit(n['author'],str(p.relative_to(root)))
                    if isinstance(n.get('title'),str):
                        compare_title(n['title'],str(p.relative_to(root)))
                    for t in n.get('lines',[]):
                        if isinstance(t,str):
                            compare_text(t,str(p.relative_to(root)))
    catalogs = defaultdict(set)
    for p in (sibling/'catalog').glob('*.wiki'):
        for title, author, _ in catalogue(p.read_text()):
            catalogs[title].add(author)
    observations = defaultdict(list)
    encountered = set()
    previous_dirs = {p.parent for p in locations if p.name=='sources.json'}
    for archive in (root/'results').iterdir():
        if archive!=run and archive.is_dir():
            previous_dirs.update(p.parent for mask in ('inputs/fetched-revisions.json','*/inputs/fetched-revisions.json') for p in archive.glob(mask))
    for d in sorted(previous_dirs):
        rel = str(d.relative_to(root))
        works = read(d/'sources.json') if (d/'sources.json').exists() else {}
        log = works.get('screened',[]) if isinstance(works,dict) else []
        statuses = defaultdict(list)
        for event in log:
            if not isinstance(event,list) or len(event)<2 or not all(isinstance(v,str) for v in event):
                raise ValueError(f'Unexpected screening event schema in {rel}')
            statuses[event[-2]].append(event[-1])
        fetched = read(d/'fetched-revisions.json') if (d/'fetched-revisions.json').exists() else {}
        for name in sorted(set(fetched)|set(statuses)):
            ref = f'{rel} {name}'
            compare_title(name,ref)
            revision = fetched.get(name)
            if revision in revisions:
                reserve_hits['previous fetched revision '+str(revision)].add(ref)
            if revision is not None and revision not in raw_credits:
                old = d/'editions'/f'{revision}.wiki'
                if not old.exists():
                    raise ValueError(f'Missing prior fetched witness {old}')
                raw = old.read_text()
                credit = AUTHOR.search(raw)
                raw_credits[revision] = credit[1].strip() if credit else None
                for unit in re.findall(r'<onlyinclude>(.*?)</onlyinclude>',raw,re.S):
                    for sent in re.split('[。！？\n]',unit):
                        compare_text(sent,ref)
            credits = {person(c) for c in catalogs.get(name,set())}
            if raw_credits.get(revision):
                credits.add(person(raw_credits[revision]))
            cohort = authors if d == sibling else {**authors,**older_strict_authors}
            for a in (credits & cohort.keys()):
                reasons = statuses.get(name,[])
                observations[a].append({'archive':rel,'page':name,'revision':revision,'reasons':reasons})
                if (len(credits)>1 or any(POSITIVE.search(x) for x in reasons) or
                    (not reasons and not (isinstance(works,dict) and log and works.get('works')))):
                    reserve_hits['positive, ambiguous, or unaccounted earlier source '+cohort[a]['author']].add(ref)
            if statuses.get(name) and not credits and any(POSITIVE.search(x) for x in statuses[name]):
                encountered.add(name)
        counts['historical_fetched_titles']+=len(fetched)
        counts['historical_screening_decisions']+=len(log)
    cards = []
    for w in supplemental:
        rev = w['revision']
        source = src/'editions'/f'{rev}.wiki'
        catalog = src/'catalog'/f"{int(w['edition'].split('卷')[-1])}-{w['period_evidence']['catalog_revision']}.wiki"
        body = source.read_text()
        fields = {k:v.strip() for k,v in re.findall(r'\|\s*(title|author|times|from)\s*=\s*([^\n|}]+)',body,re.I)}
        author = w['author']
        own_heading = [(a,bio) for page,a,bio in catalogue(catalog.read_text()) if page==w['page']]
        if (sha(source)!=w['wiki_sha256'] or fields.get('author')!=author or fields.get('times')!='唐' or
            fields.get('from')!=w['edition'] or title_key(fields.get('title',''))!=title_key(w['title']) or
            own_heading==[] or not all(a==author for a,_ in own_heading) or
            not any(w['period_evidence']['marker'] in bio for _,bio in own_heading) or
            w['source_url']!=f'https://zh.wikisource.org/w/index.php?oldid={rev}'):
            problems.append('edition or period evidence failed '+w['work_id'])
        cards.append(dict(work_id=w['work_id'],author=author,page=w['page'],revision=rev,
                          catalog=catalog.name,author_notes=[bio[:380] for a,bio in own_heading],
                          earlier_observations=observations.get(person(author),[])))
    issues = {k:sorted(v) for k,v in sorted(reserve_hits.items())}
    data = dict(supplement_sha256=sha(src/'source-seal.json'),strict_work_count=len(strict),
                supplemented_works=len(supplemental), historical_archives=counts,
                source_roster_paths=[str(p.relative_to(root)) for p in locations],
                supplementary_work_checks=cards,strict_authors_checked=[w['author'] for w in strict],
                explicit_alias_checks=ALIASES,unassigned_positive_historical_titles=sorted(encountered),
                problems=problems,possible_overlap=issues)
    out=run/'audit/supplement-alias-enrollment-independent.json'
    result=json.dumps(data,ensure_ascii=False,indent=2)+'\n'
    if out.exists() and out.read_text()!=result:
        raise ValueError(f'Previous check differs: {out}')
    if not out.exists():
        out.write_text(result)
    print('extra works', len(supplemental),'historical rosters',len(locations),'unassigned earlier positive credits',len(encountered))
    print('problems',problems,'overlap',issues)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('run',type=Path)
    args=parser.parse_args()
    audit(args.root,args.run)
