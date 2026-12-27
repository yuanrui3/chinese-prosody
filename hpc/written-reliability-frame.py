"""Rebuild the first wave's catalogue and previous-source index on Gilbreth."""
from collections import defaultdict
import json
from pathlib import Path
import re
import sys


HEADING = re.compile(r'^([=]+)[ \t]*(.*?)[ \t]*\1[ \t]*$', re.M)
AUTHOR_LINK = re.compile(r'^\[\[Author:([^|\]]+)(?:\|[^\]]+)?\]\]$', re.I)


def catalogue(path):
    """Yield credited works and author notes, including single-author continuation volumes."""
    raw = path.read_text()
    album = re.search(r'\|author=([^|}\n]+)', raw)
    author = album[1] if album and re.fullmatch(r'[\u3400-\u9fff]{2,5}', album[1]) else ''
    headings = list(HEADING.finditer(raw))
    for i, heading in enumerate(headings):
        end = headings[i+1].start() if i+1<len(headings) else len(raw)
        section = raw[heading.end():end]
        title = heading[2].strip()
        linked = AUTHOR_LINK.fullmatch(title)
        biography = section.partition('{{:')[0].strip()
        if linked or re.fullmatch(r'[\u3400-\u9fff]{2,5}',title) and '。' in biography:
            author = linked[1] if linked else title
            if '。' in biography:
                yield 'biography', author, biography
        if author:
            for work in re.findall(r'\{\{:([^{}\n]+)\}\}',section):
                yield 'work', author, work


def prepare(root, run):
    old = root/'results/shortlist-transfer-ESxNcIpj'
    sys.path.insert(0,str(old/'code'))
    from src import shortlist_sources as source
    from src import shortlist_supplement as supplement
    from src.masked_rhyme_sources import base_title
    prior_authors, titles, protected, archive_files, key, revisions, missing = source.previous(root,run)
    if missing:
        raise ValueError('Earlier source editions are unavailable')
    authors = set(prior_authors)
    screened = set()
    for folder in supplement.source_folders(root,run):
        if run in folder.parents:
            continue
        roster, index = folder/'sources.json', folder/'fetched-revisions.json'
        if roster.exists():
            data = supplement.load(roster)
            if isinstance(data,dict):
                authors.update(key(a) for a in supplement.source_authors(data.get('works',[])))
                screened.update(row[-2] for row in data.get('screened',[]) if isinstance(row,list) and len(row)>1)
        if index.exists():
            for title,revision in supplement.load(index).items():
                titles.add(key(base_title(title)))
                revisions.add(revision)
                witness=folder/'editions'/f'{revision}.wiki'
                match=supplement.AUTH.search(witness.read_text()) if witness.is_file() else None
                if match:
                    authors.add(key(match[1].strip()))
    authors.update(key(a) for a in ('王泠然','王冷然','鄭瀆','王仲清'))
    works, biographies = [], defaultdict(list)
    for catalog in sorted((old/'screen/inputs/catalog').glob('*.wiki')):
        volume = int(catalog.stem.split('-')[0])
        for kind, author, value in catalogue(catalog):
            if kind=='biography':
                biographies[author].append([volume,catalog.name,value])
            else:
                works.append([author,value,catalog.name])
    doc=dict(authors=sorted(authors),titles=sorted(titles),revisions=sorted(revisions),logtitles=sorted(screened),
             bio=biographies,works=works,protected=sorted(protected),prior_files=archive_files)
    path=run/'inputs/source-frame.json'
    serialized=json.dumps(doc,ensure_ascii=False).encode()
    if path.exists():
        if path.read_bytes()!=serialized:
            raise ValueError('Source inventory does not reproduce')
    else:
        with path.open('xb') as output:
            output.write(serialized)


if __name__=='__main__':
    prepare(*[Path(a).resolve() for a in sys.argv[1:]])
