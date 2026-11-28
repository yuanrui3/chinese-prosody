"""Select new, period-matched Tang texts for the frozen within-work ranking replication."""

import argparse
import json
from pathlib import Path

from . import work_weighted_sources as matched
from . import within_work_sources as earlier
from .written_rhyme_sources import LAST_STUDY as MASKED_STUDY


ORIGINAL_RANK = 'within-work-rank-hifqn0Ob'
ORIGINAL_SOURCE_SHA256 = 'c8b4641aefc32fa853029ac746824f5f14565ecad00905e94303207c698df425'
PAIR_COUNT = 16
VOLUME_OFFSET = 416


def reserve_credits(inputs, authors, titles, key):
    """Reserve author credits for fetched and recorded candidates, even from a different genre."""
    source = json.loads((inputs / 'sources.json').read_bytes())
    names = set(json.loads((inputs / 'fetched-revisions.json').read_bytes()))
    names.update(row[-2] for row in source['screened'])
    titles.update(key(matched.base_title(page)) for page in names)
    hashes = source['catalogs'] if 'catalogs' in source else source['catalogue_revisions']
    for filename, checksum in hashes.items():
        catalog = inputs / 'catalog' / filename
        if matched.digest(catalog.read_bytes()) != checksum:
            raise ValueError(f'Changed previously screened catalogue: {catalog}')
        for page, author in matched.catalogue_credits(catalog):
            # Some transcluded works sit under unlinked short headings like
            # ==謝恩表==. That nested heading repeats the title, not a credit.
            if page in names and key(author) != key(matched.base_title(page)):
                authors.add(key(author))


def previous(root, run):
    first = root / 'results' / ORIGINAL_RANK / 'inputs'
    if matched.digest((first / 'source-seal.json').read_bytes()) != ORIGINAL_SOURCE_SHA256:
        raise ValueError('Expected the original frozen ranking study source packet')
    reserved = earlier.previous(root, run)
    matched.reserve_archive(root, ORIGINAL_RANK, reserved, include_original_screen=False)
    authors, titles, _, _, key, _, _ = reserved
    # The first ranking study had a single packet. Both older grading studies
    # retained an additional superseded screen. All three used batch prefetch.
    folders = [first, root / 'results' / MASKED_STUDY / 'inputs']
    for study in (matched.LAST, earlier.LAST):
        archive = root / 'results' / study
        folders.extend([archive / 'inputs', archive / 'screening-original' / 'inputs'])
    for folder in folders:
        reserve_credits(folder, authors, titles, key)
    return reserved


def acquire(root, run):
    matched.acquire(root, run, count=earlier.TARGETS, reserve=previous,
                    volume_offset=VOLUME_OFFSET, check_exact=True, pair_count=PAIR_COUNT)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    acquire(args.root, args.run)
