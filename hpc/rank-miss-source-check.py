"""Verify the sealed draw, credited period pairs and excluded candidates without using model output."""

from argparse import ArgumentParser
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
    from src import rank_miss_sources as study
    from src import semantic_turn_sources, work_weighted_sources as matched
    from src.written_rhyme_readers import verify_inputs

    inputs = run / 'inputs'
    verify_inputs(inputs)
    read = lambda p: json.loads(p.read_bytes())
    manifest = read(inputs/'sources.json')
    for filename, checksum in manifest['catalogs'].items():
        if matched.digest((inputs/'catalog'/filename).read_bytes()) != checksum:
            raise ValueError(f'Changed source catalogue {filename}')
    reserved = study.previous(root, run)
    authors, titles, _, _, key, revisions, _ = reserved
    variant_credits = {'元行沖': ['元澹', '元淡'], '陸淳': ['陸質'], '苗秀': ['苗芳'], '李勉': ['李華']}
    checks, edition_notes = [], []
    corpus = read(inputs/'corpus.json')
    for work in manifest['works']:
        wid = work['work_id']
        revision = work['revision']
        current = key(work['author'])
        other_names = {n: key(n) in authors for n in variant_credits.get(work['author'], [])}
        if current in authors or key(matched.base_title(work['title'])) in titles or revision in revisions:
            raise ValueError(f'Selected a previously credited author, work or revision: {wid}')
        witness = inputs/'editions'/f'{revision}.wiki'
        if matched.digest(witness.read_bytes()) != work['wiki_sha256']:
            raise ValueError(f'Changed selected witness: {wid}')
        author, title, edition, groups = matched.read_work(witness.read_text(), work['page'], work['genre'])
        rebuilt = matched.build_rows(wid, author, work['genre'], groups, key, study.TARGETS)
        if rebuilt != [r for r in corpus if r['work_id'] == wid] or (author, title, edition) != (
                work['author'], work['title'], work['edition']):
            raise ValueError(f'Cannot reconstruct edition or target selection: {wid}')
        if work['genre'] == 'prose' and not re.search(r'\|\s*times\s*=\s*唐\s*[|}]', witness.read_text()):
            raise ValueError(f'Discursive witness lacks an explicit Tang header: {wid}')
        dates = []
        for row in rebuilt:
            for name in matched.EARLY + matched.MIDDLE + matched.LATE:
                anchor = re.search(re.escape(name)+r'(?:[一二三四五六七八九十廿卅]+年|元年|年間|中葉|之[初末])', row['text'])
                if anchor:
                    dates.append([row['id'], anchor[0], row['text'][max(0, anchor.start()-10):anchor.end()+20]])
        evidence = work['period_evidence']
        edition_notes.append(dict(work=wid, author=author, title=title, revision=revision,
                                  genre=work['genre'], stratum=evidence['stratum'], note=evidence['text'],
                                  catalog_revision=evidence['catalog_revision'], body_dates=dates,
                                  alternative_name_in_prior_exposure=other_names))
    with TemporaryDirectory(dir=run/'audit') as temp:
        enclosed = Path(temp)
        packet = enclosed/'inputs'
        packet.mkdir()
        for name in ('editions', 'catalog'):
            copytree(inputs/name, packet/name)
        copyfile(inputs/'fetched-revisions.json', packet/'fetched-revisions.json')
        def offline(**params):
            # The old archive includes every returned work/revision. Unresolved
            # names yielded no revisions. They yield no revisions on replay.
            return []
        with patch.object(semantic_turn_sources, 'editions_query', offline):
            matched.acquire(root, enclosed, count=study.TARGETS, reserve=lambda *_: reserved,
                            volume_offset=study.VOLUME_OFFSET, volume_step=study.VOLUME_STEP,
                            check_exact=True, check_windows=True, pair_count=study.PAIR_COUNT)
        for name in ('reading.json','reader-key.json','corpus.json','sources.json','fetched-revisions.json'):
            checks.append([name, read(packet/name) == read(inputs/name)])
    if not all(ok for _, ok in checks):
        raise ValueError(f'Offline selection/rejection replay changed: {checks}')
    report = dict(source_sha256=matched.digest((inputs/'source-seal.json').read_bytes()), checks=checks,
                  distinct_authors=len({w['author'] for w in manifest['works']}),
                  period_pairs=dict(Counter(w['period_evidence']['stratum'] for w in manifest['works'][::2])),
                  screened=dict(Counter(r[-1] for r in manifest['screened'])),
                  earlier_exposure=manifest['reserved'],
                  unavailable_earlier_headers=len(manifest['unavailable_previous_editions']), works=edition_notes)
    matched.save(run/'audit'/'fresh-source-review.json', report)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    audit(args.root, args.run)
