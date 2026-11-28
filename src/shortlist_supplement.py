"""Extend an exhausted draw using unexamined works by provably screen-only authors."""

from argparse import ArgumentParser
from collections import defaultdict
import json
from pathlib import Path
import re

from . import masked_rhyme_sources as masked
from . import shortlist_sources as strict

matched = strict.matched
AUTH = re.compile(matched.FIELD % 'author', re.I)
BODY = re.compile(r'<onlyinclude>(.*?)</onlyinclude>', re.S)
PUNCT = re.compile('[。！？\n]')
PRIOR_ALIASES = ('房玄齡','房喬','房元齡','劉知幾','劉子元','劉子玄','徐寅','徐夤')
POSITIVE = re.compile(r'^(?:eligible|accepted|selected|fallback|retained|qualified|admit)', re.I)
REJECTION = re.compile(r'reserved|previous|prior|earlier|unresolved|uncertain|outside|fewer|insufficient|missing|incomplete|rhymed title|no explicit|no author|does not|mixed|lacuna|unsupported|disagree|conflict|same |shared|overlap|not |duplicate|marked.up|quoted|absent|attribution|mismatch|excluded|different|verse|identity|dynasty|preface', re.I)
TARGETS = strict.TARGETS


def load(p):
    return json.loads(p.read_bytes())


def source_folders(root, study):
    dirs = set()
    for pattern in ('*/inputs', '*/*/inputs'):
        for d in (root/'results').glob(pattern):
            if study in d.parents and d != study/'screen/inputs':
                continue
            if (d/'fetched-revisions.json').is_file() or (d/'sources.json').is_file():
                dirs.add(d)
    return sorted(dirs)


def source_authors(value):
    if isinstance(value, dict):
        if isinstance(value.get('author'), str):
            yield value['author']
        for item in value.values():
            yield from source_authors(item)
    if isinstance(value, list):
        for item in value:
            yield from source_authors(item)


def status(reason):
    if POSITIVE.search(reason):
        return 'qualified or retained'
    if REJECTION.search(reason):
        return 'rejected'
    return 'unresolved'


def reserve(root, layer):
    study = root/'results'/layer.relative_to(root/'results').parts[0]
    strict_inputs = study/'screen/inputs'
    orig = strict.previous(root, study/'screen')
    authors, titles, spans, files, key, revisions, missing = orig
    n = len(load(strict_inputs/'sources.json')['works'])
    matched.reserve_archive(root, study.name+'/screen', orig, include_original_screen=False, expected_works=n)
    strict.length.earlier.replication.reserve_credits(strict_inputs, authors, titles, key)
    if missing:
        raise ValueError('Incomplete strict archive exposure')
    protected = masked.reserve(root, study)[0]
    protected.update(key(x) for x in PRIOR_ALIASES+strict.ALIASES+strict.length.ALTERNATIVE_CREDITS)
    critic = load(masked.PROJECT/'research/critic-variants.json')
    for family in critic['families'].values():
        protected.update(key(x) for x in family['authors'])
    catalog = defaultdict(set)
    for f in sorted((strict_inputs/'catalog').glob('*.wiki')):
        for title, author in matched.catalogue_credits(f):
            catalog[title].add(key(author))
    evidence = defaultdict(list)
    raw_credits, body_cache = {}, set()
    count_archives = 0
    for d in source_folders(root,study):
        sp, fp = d/'sources.json', d/'fetched-revisions.json'
        records = load(sp) if sp.is_file() else {}
        if isinstance(records,dict):
            protected.update(key(x) for x in source_authors(records.get('works',[])))
        relation = str(d.relative_to(root))
        log = records.get('screened',[]) if isinstance(records,dict) else []
        observations = defaultdict(list)
        for row in log:
            if isinstance(row,list) and len(row) in (2,3) and all(isinstance(x,str) for x in row):
                observations[row[-2]].append(row[-1])
            else:
                raise ValueError(f'Unknown screening record {sp}: {row}')
        fetched = load(fp) if fp.is_file() else {}
        count_archives += 1
        for p in (sp,fp):
            if p.is_file():
                files[str(p.relative_to(root))] = matched.digest(p.read_bytes())
        for title in sorted(set(fetched)|set(observations)):
            titles.add(key(matched.base_title(title)))
            revision = fetched.get(title)
            credits = set(catalog.get(title, []))
            if revision is not None:
                revisions.add(revision)
                if revision not in raw_credits:
                    wp = d/'editions'/f'{revision}.wiki'
                    if not wp.is_file():
                        raise ValueError(f'Prior source not retrievable {wp}')
                    raw = wp.read_text()
                    am = AUTH.search(raw)
                    raw_credits[revision] = key(am[1].strip()) if am else ''
                    for block in BODY.findall(raw):
                        for unit in PUNCT.split(block):
                            if len(unit)>=6:
                                text = key(unit)
                                if len(text)>=6:
                                    body_cache.add(text)
                if raw_credits[revision]:
                    credits.add(raw_credits[revision])
            reasons = observations.get(title,[])
            if not reasons:
                disposition = 'unexamined batch prefetch' if log and isinstance(records.get('works'),list) else 'unresolved'
                reasons = [disposition]
            else:
                kinds = {status(r) for r in reasons}
                disposition = 'rejected' if kinds=={'rejected'} else 'qualified or unresolved'
            if not credits and disposition not in ('rejected','unexamined batch prefetch'):
                # No credit to exempt from the strict fence. Any ambiguous matching catalogue
                # form is still disqualified by title and witness revision.
                continue
            for author in credits:
                evidence[author].append([relation,title,revision,disposition,reasons])
                if disposition not in ('rejected','unexamined batch prefetch') or len(credits)!=1:
                    protected.add(author)
    removable = {a for a in (authors & evidence.keys())-protected if
                 any(x[3]=='rejected' for x in evidence[a])}
    authors.difference_update(removable)
    # Previously qualified authors are disallowed even when their heading was not fetched.
    authors.update(protected)
    spans.update(body_cache)
    counts = dict(archives=count_archives, permitted_screen_only_authors=len(removable),
                  protected_authors=len(authors), prior_text_units=len(spans), prior_titles=len(titles),
                  prior_revisions=len(revisions))
    return orig, {a:evidence[a] for a in sorted(removable)}, counts


def acquire(root, layer):
    study = layer.parent
    strict_in = study/'screen/inputs'
    strict_work = load(strict_in/'sources.json')['works']
    pairs = strict.PAIRS-len(strict_work)//2
    if pairs<=0:
        raise ValueError('Strict source draw filled the original budget')
    reserved, evidence, counts = reserve(root,layer)
    eligible = defaultdict(set)
    for f in sorted((strict_in/'catalog').glob('*.wiki')):
        vol = int(f.stem.split('-')[0])
        raw = f.read_text()
        for title,author,_,genre in matched.indexed_titles(f,vol):
            if reserved[4](author) in reserved[0] or reserved[4](matched.base_title(title)) in reserved[1]:
                continue
            try:
                period = strict.date_work(raw,author,title,title,vol)
            except ValueError:
                continue
            eligible[(strict.date_stratum(period['marker']),genre)].add(author)
    counts['catalogue_candidates_before_full_text_checks'] = {p+':'+g:len(a) for (p,g),a in sorted(eligible.items())}
    counts['source_only_statuses'] = 'previously catalogued or rejected other titles only; qualified, sampled, retained, unresolved, or graded authors remain reserved'
    (layer/'inputs').mkdir(parents=True,exist_ok=True)
    matched.save(layer/'eligibility-summary.json',counts)
    print('Author source fence:', counts, flush=True)
    order = [1+(417+211*i)%1000 for i in range(1000)]
    matched.acquire(root,layer,count=TARGETS,reserve=lambda *args:reserved, pair_count=pairs,
                    check_exact=True,check_windows=True,screen_work=strict.screen_work,allow_exhaustion=True,
                    volume_order=order,date_work=strict.date_work,date_stratum=strict.date_stratum,catalogue_cache=strict_in/'catalog')
    inputs = layer/'inputs'
    output = []
    for work in load(inputs/'sources.json')['works']:
        hist = evidence.get(reserved[4](work['author']),[])
        if any(reserved[4](matched.base_title(x[1]))==reserved[4](matched.base_title(work['title'])) for x in hist):
            raise ValueError('An old title escaped the archive check')
        output.append(dict(work_id=work['work_id'],author=work['author'],title=work['title'],revision=work['revision'],
                           prior_status='documented screening-only exposure' if hist else 'no protected author exposure',
                           prior_records=hist))
    matched.save(inputs/'author-fence.json',dict(summary=counts,works=output))
    seal = load(inputs/'source-seal.json')
    seal['author-fence.json'] = matched.digest((inputs/'author-fence.json').read_bytes())
    matched.save(inputs/'source-seal.json',seal)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path)
    p.add_argument('layer',type=Path)
    args=p.parse_args()
    acquire(args.root,args.layer)
