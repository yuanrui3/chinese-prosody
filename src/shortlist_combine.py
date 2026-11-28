"""Append a sealed supplementary work draw to the strict shortlist screen on Gilbreth."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .masked_rhyme_sources import base_title
from .written_rhyme_readers import verify_inputs
from .written_rhyme_sources import blind_packet
from .yu_review_baseline import save_sealed
from .yu_review_sources import norm


FRAMES = ('strict', 'supplement')


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return sha256(path.read_bytes()).hexdigest()


def combine_dict(merged, other):
    for key, value in other.items():
        if key in merged and merged[key] != value:
            raise ValueError(f'Source frames disagree on {key}')
        merged[key] = value


def extend(works, rows, source, corpus, tier, identities, old_texts, old_windows):
    ids, pairs = {}, {}
    offset = len(works) // 2
    if not source or len(source) % 2:
        raise ValueError(f'Incomplete pair in {tier}')
    for i, work in enumerate(source):
        old = work['work_id']
        expected_genre = ('fu','prose')[i % 2]
        pair = work['period_pair']
        if (old != f'W{i+1:02}' or type(pair) is not int or pair != 1+i//2 or work['genre'] != expected_genre
                or source[i-i%2]['period_evidence']['stratum'] != work['period_evidence']['stratum']):
            raise ValueError(f'Unmatched or disordered raw source pair in {tier}')
        for kind, item in (('author',norm(work['author'])), ('title',norm(base_title(work['title']))),
                           ('revision',work['revision'])):
            if (kind,item) in identities:
                raise ValueError(f'Repeated {kind} in source draw: {item}')
            identities.add((kind,item))
        ids[old] = f'W{len(works)+1:02}'
        pairs[pair] = offset+pair
        works.append(dict(work, work_id=ids[old], period_pair=pairs[pair]))
    order = list(dict.fromkeys(row['work_id'] for row in corpus))
    if order != list(ids):
        raise ValueError(f'Raw sentence order or source roster mismatch in {tier}')
    eligible = Counter()
    # Check whole sentences and windows against earlier works, preserving recurrent
    # phrases within a single work exactly as the source edition printed them.
    i = 0
    for work in source:
        old = work['work_id']
        new_texts, new_windows = set(), set()
        for ordinal in range(1, work['sentences']+1):
            row = corpus[i]
            i += 1
            if (row['id'] != f'{old}-S{ordinal:03}' or row['work_id'] != old or row['order'] != ordinal
                    or row['genre'] != work['genre'] or row['author'] != work['author']):
                raise ValueError(f'Raw sentence identity changed in {tier}/{old}')
            sentence = norm(row['text'])
            if len(sentence) >= 6:
                new_texts.add(sentence)
            new_windows.update(sentence[j:j+12] for j in range(len(sentence)-11))
            eligible[old] += int(row['target'])
            rows.append(dict(row, id=f'{ids[old]}-S{ordinal:03}', work_id=ids[old]))
        if eligible[old] != work['targets']:
            raise ValueError(f'Changed sentence eligibility in {tier}/{old}')
        if new_texts & old_texts or new_windows & old_windows:
            raise ValueError(f'Repeated sentence or twelve-character passage in {tier}/{old}')
        old_texts.update(new_texts)
        old_windows.update(new_windows)
    if i != len(corpus):
        raise ValueError(f'Unmapped source sentences in {tier}')
    return ids, pairs


def merge(run):
    archived = run/'strict-archive/screen/inputs'
    strict = archived if archived.is_dir() else run/'screen/inputs'
    if (strict/'source-seal.json').read_bytes() != (run/'strict-archive/seals/raw-source.json').read_bytes():
        raise ValueError('Strict source differs from the pre-amendment archive')
    out = run/'combined'
    out.mkdir(exist_ok=True)
    final = out/'inputs'
    frames, works, rows, screened = {}, [], [], []
    catalogs, prior, fetched, earlier_editions = {}, {}, {}, set()
    identities, texts, windows = set(), set(), set()
    with TemporaryDirectory(dir=out) as temp:
        stage = Path(temp)/'inputs'
        stage.mkdir()
        for folder in ('catalog','editions'):
            (stage/folder).mkdir()
        for tier, src in zip(FRAMES,(strict,run/'supplement/inputs')):
            verify_inputs(src)
            meta = read(src/'sources.json')
            work_map, pair_map = extend(works, rows, meta['works'], read(src/'corpus.json'), tier, identities, texts, windows)
            seal = read(src/'source-seal.json')
            if tier == 'supplement':
                if 'author-fence.json' not in seal:
                    raise ValueError('Missing sealed supplement author history')
                fence = read(src/'author-fence.json')
                if [(w['work_id'],w['revision']) for w in fence['works']] != [(w['work_id'],w['revision']) for w in meta['works']]:
                    raise ValueError('Author-exposure record differs from supplemental roster')
                save_sealed(stage/'supplement-author-fence.json', fence)
            frames[tier] = dict(archive=('strict-archive/screen/inputs' if tier=='strict' else 'supplement/inputs'),
                                source_seal_sha256=sha(src/'source-seal.json'), files=seal, work_map=work_map,
                                pair_map=pair_map, reserved=meta['reserved'], stopping=meta['stopping'],
                                screening_records=len(meta['screened']))
            screened.extend(meta['screened'])
            combine_dict(catalogs, meta['catalogs'])
            for name, checksum in meta['catalogs'].items():
                if sha(src/'catalog'/name) != checksum:
                    raise ValueError(f'Changed catalogue {name}')
            for work in meta['works']:
                if sha(src/'editions'/f'{work["revision"]}.wiki') != work['wiki_sha256']:
                    raise ValueError(f'Changed source witness for {tier}/{work["work_id"]}')
            earlier_editions.update(meta['unavailable_previous_editions'])
            pinned = read(src/'fetched-revisions.json')
            combine_dict(fetched, pinned)
            for name, checksum in meta['earlier_files'].items():
                # Supplement used the strict raw screen before its directory moved.
                old = f'results/{run.name}/screen/'
                path = name.replace(old,f'results/{run.name}/strict-archive/screen/',1) if name.startswith(old) else name
                combine_dict(prior,{path:checksum})
            for folder in ('catalog','editions'):
                for path in sorted((src/folder).glob('*.wiki')):
                    dest = stage/folder/path.name
                    if not dest.exists():
                        os.link(path,dest)
                    elif sha(path) != sha(dest):
                        raise ValueError(f'Conflicting pinned {folder} file {path.name}')
        if any(not (stage/'editions'/f'{revision}.wiki').is_file() for revision in fetched.values()):
            raise ValueError('The combined archive is missing a previously acquired edition')
        reading, keys = blind_packet(rows)
        data = {'corpus.json':rows, 'reading.json':reading, 'reader-key.json':keys,
                'sources.json':dict(works=works,screened=screened,catalogs=catalogs,earlier_files=prior,
                                    unavailable_previous_editions=sorted(earlier_editions), source_frames=frames),
                'fetched-revisions.json':fetched}
        for name, value in data.items():
            save_sealed(stage/name,value)
        save_sealed(stage/'source-seal.json', {n:sha(stage/n) for n in [*data, 'supplement-author-fence.json']})
        verify_inputs(stage)
        if final.exists():
            verify_inputs(final)
            if sha(final/'source-seal.json') != sha(stage/'source-seal.json'):
                raise ValueError('Existing combined draw differs on replay')
        else:
            stage.rename(final)
    return final


def exclusions(run):
    inputs = run/'combined/inputs'
    verify_inputs(inputs)
    meta = read(inputs/'sources.json')
    omitted, audits = [], {}
    for tier in FRAMES:
        path = run/'audit'/f'{tier}-source-exclusions.json'
        decision = read(path)
        mapping = meta['source_frames'][tier]['pair_map']
        pairs = decision['exclude_period_pairs']
        if (not isinstance(pairs,list) or any(type(i) is not int or str(i) not in mapping for i in pairs)
                or len(pairs) != len(set(pairs))):
            raise ValueError(f'Invalid source qualifications in {tier}')
        omitted.extend(mapping[str(i)] for i in pairs)
        audits[tier] = {'path':str(path.relative_to(run)), 'sha256':sha(path), 'excluded_source_pairs':pairs}
    save_sealed(run/'audit/combined-source-exclusions.json',dict(exclude_period_pairs=sorted(omitted), audits=audits,
                combined_source_seal=sha(inputs/'source-seal.json')))


def activate(run):
    """Called only after both source reviewers release the canonical path."""
    combined = run/'combined'
    verify_inputs(combined/'inputs')
    exclusions(run)
    audit = run/'audit'
    released = audit/'combined-source-exclusions.json'
    canonical_audit = audit/'source-exclusions.json'
    if canonical_audit.exists() and canonical_audit.read_bytes() != released.read_bytes():
        raise ValueError('A different source qualification is already published')
    archive = run/'strict-archive'
    source = run/'screen'
    old = archive/'screen'
    strict = old if old.exists() else source
    verify_inputs(strict/'inputs')
    if (strict/'inputs/source-seal.json').read_bytes() != (archive/'seals/raw-source.json').read_bytes():
        raise ValueError('Incorrect raw source at the strict archive boundary')
    if source.is_symlink() and source.resolve() != combined.resolve():
        raise ValueError('Canonical screen points at a different study')
    if not source.is_symlink():
        if source.exists() and old.exists():
            raise ValueError('Both source and archive are populated; inspect before activating')
        with TemporaryDirectory(dir=run) as temp:
            link = Path(temp)/'screen'
            # Relative link text is resolved from the final path after its atomic rename.
            link.symlink_to('combined',target_is_directory=True)
            if source.exists():
                source.rename(old)
            try:
                link.rename(source)
            except OSError:
                if not source.exists():
                    old.rename(source)
                raise
    if source.resolve() != combined.resolve() or not old.is_dir():
        raise ValueError('Canonical and archived raw source locations do not match')
    if not canonical_audit.exists():
        os.link(released,canonical_audit)
    for tier in FRAMES:
        if sha(audit/f'{tier}-source-exclusions.json') != read(canonical_audit)['audits'][tier]['sha256']:
            raise ValueError(f'Changed original qualification for {tier}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    actions = {'merge':merge, 'exclusions':exclusions, 'activate':activate}
    parser.add_argument('action', choices=actions)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    actions[args.action](args.run)
