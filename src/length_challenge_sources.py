"""Select whole Tang works for the half-length-weight challenge before viewing forecasts."""

import argparse
from pathlib import Path
import re

from . import rank_miss_sources as earlier
from . import work_weighted_sources as matched


LAST = 'rank-miss-transfer-KhVMoUam'
LAST_SOURCE_SHA256 = '35b52d5af2596971f00ec4fd699aae3acf5acf2a03544a39c7a4916b5ead1819'
LAST_QUALIFICATIONS_SHA256 = '653cceb3050193da23b7152283b5a2fd4af32caa3a97833814c862e389870dc2'
PAIR_COUNT = 16
MINIMUM_TARGETS = 8
VOLUME_OFFSET = 502
VOLUME_STEP = 211
ALTERNATIVE_CREDITS = ('元澹', '元淡', '陸質', '苗芳', '李華')
EMBEDDED_VERSE = re.compile(r'(?:謠|謡|谣|詩|歌|頌|銘|偈|贊|讚)(?:詞|辭)?(?:曰|云)[：:「『]|乃[為作](?:謠|謡|谣|詩|歌|頌|銘|偈)')
UNCERTAIN_TITLE = re.compile(r'一作|或作|或云|疑為|疑是|作者未詳|撰人未詳')
YEAR = re.compile('(' + '|'.join(matched.EARLY + matched.MIDDLE + matched.LATE) +
                  r')(?:元|[一二三四五六七八九十廿卅]{1,3})年')


def previous(root, screen):
    archive = root / 'results' / LAST
    inputs = archive / 'inputs'
    source = inputs / 'source-seal.json'
    note = archive / 'audit/rank-miss-source-qualifications.json'
    if matched.digest(source.read_bytes()) != LAST_SOURCE_SHA256 or matched.digest(note.read_bytes()) != LAST_QUALIFICATIONS_SHA256:
        raise ValueError('Unexpected previous phrasing cohort or source qualifications')
    # Exclude this entire study on replays after its selected grading packet exists.
    folder = (root / 'results' / screen.relative_to(root / 'results').parts[0])
    reserved = earlier.previous(root, folder)
    matched.reserve_archive(root, LAST, reserved, include_original_screen=False, expected_works=32)
    authors, titles, _, files, key, _, _ = reserved
    earlier.replication.reserve_credits(inputs, authors, titles, key)
    authors.update(map(key, ALTERNATIVE_CREDITS))
    files[str(note.relative_to(root))] = LAST_QUALIFICATIONS_SHA256
    return reserved


def screen_work(raw, page, title, genre, groups, period):
    if UNCERTAIN_TITLE.search(page + title):
        raise ValueError('explicitly uncertain source title or attribution')
    if not re.search(r'\|\s*times\s*=\s*唐\s*[|}]', raw, re.I):
        raise ValueError('witness lacks a Tang dynasty header')
    text = ''.join(t for group in groups for t in group)
    if genre == 'prose' and EMBEDDED_VERSE.search(text):
        raise ValueError('a separately signalled verse performance in the prose witness')
    # A calendrical colophon in a different broad stratum warrants exclusion.
    # Earlier dates narrated within the body are retained for source review.
    last = groups[-1][-1].lstrip('「『（(')
    date = YEAR.match(last)
    if date and matched.stratum(date[1]) != period['stratum']:
        raise ValueError('final dated sentence conflicts with anthology author-period stratum')


def acquire(root, screen):
    matched.acquire(root, screen, count=MINIMUM_TARGETS, reserve=previous, volume_offset=VOLUME_OFFSET,
                    volume_step=VOLUME_STEP, check_exact=True, check_windows=True, pair_count=PAIR_COUNT,
                    screen_work=screen_work, all_eligible=True, allow_exhaustion=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('screen', type=Path, help='Private source-only directory under the study')
    args = parser.parse_args()
    acquire(args.root, args.screen)
