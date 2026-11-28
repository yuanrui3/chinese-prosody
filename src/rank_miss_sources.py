"""Draw period-matched fresh Tang works before reading their scores or editorial grades."""

import argparse
from pathlib import Path

from . import within_work_replication_sources as replication
from . import work_weighted_sources as matched


LAST = 'rank-replication-u1tb9xkg'
LAST_SOURCE_SHA256 = 'ba985357e30a43ce4803e651aa0336d7f2cd8c26f6124a0ebebb1951422b3dee'
PAIR_COUNT = 16
TARGETS = 8
VOLUME_OFFSET = 257
VOLUME_STEP = 179


def previous(root, run):
    inputs = root / 'results' / LAST / 'inputs'
    if matched.digest((inputs / 'source-seal.json').read_bytes()) != LAST_SOURCE_SHA256:
        raise ValueError('Expected the sealed 32-work frozen ranking replication')
    reserved = replication.previous(root, run)
    matched.reserve_archive(root, LAST, reserved, include_original_screen=False,
                            expected_works=2 * replication.PAIR_COUNT)
    authors, titles, _, _, key, _, _ = reserved
    replication.reserve_credits(inputs, authors, titles, key)
    return reserved


def acquire(root, run):
    matched.acquire(root, run, count=TARGETS, reserve=previous, volume_offset=VOLUME_OFFSET,
                    volume_step=VOLUME_STEP, check_exact=True, check_windows=True, pair_count=PAIR_COUNT)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    args = parser.parse_args()
    acquire(args.root, args.run)
