"""Draw source-only Tang rhapsodies and prose for a comparison of written shortlists."""

import argparse
from pathlib import Path
import re

from . import length_challenge_sources as length
from . import work_weighted_sources as matched
from . import written_rhyme_sources as rhyme

LAST = 'length-challenge-20261128b'
SOURCE_SHA = '182aec44c1c2ddc94475bf468afbca4dcc53d1f223028edb8cad0745bb982a37'
QUALIFICATION_SHA = '8945ddaa7e365fdbec36a5ae4287c7ef56b1aea4dd1ea5181fc4fc4b1adda621'
PAIRS = 12
TARGETS = 8
ALIASES = ('宋嶽', '宋岳', '馬摠', '馬揔', '盧弘正', '盧弘止', '白知退', '李君虞')
LAST_ERAS = ('咸通','乾符','廣明','中和','光啟','光啓','文德','龍紀','大順','景福','乾寧','光化','天復','天祐','天佑')
LAST_RULERS = ('懿宗','僖宗','昭宗','哀帝')
MARKERS = re.compile(rhyme.TANG_MARK.pattern + '|(?:' + '|'.join(LAST_ERAS) +
                     ')(?:元年|[一二三四五六七八九十]+年|中|初|末|間|進士)|(?:' +
                     '|'.join(LAST_RULERS) + ')(?:朝|時|初|末|即位)')
LATER_COURT = re.compile(rhyme.LATER_COURT.pattern + '|後梁|後周|後漢|後蜀|閩王|周顯德|梁貞明|梁龍德|吳天祚')
YEAR = re.compile('(' + '|'.join(matched.EARLY+matched.MIDDLE+matched.LATE+LAST_ERAS) +
                  ')(?:元|[一二三四五六七八九十廿卅]+)年')


def date_stratum(marker):
    if marker.startswith(LAST_ERAS + LAST_RULERS):
        return 'Yizong-through-Aidi'
    return matched.stratum(marker)


def date_work(raw, author, page, title, volume):
    return rhyme.period_evidence(raw, author, page, title, volume, bounds=(1,1000), markers=MARKERS,
                                 later_court=LATER_COURT)


def screen_work(raw, page, title, genre, groups, period):
    length.screen_work(raw, page, title, genre, groups, period)
    final_date = YEAR.match(groups[-1][-1].lstrip('「『（('))
    if final_date and date_stratum(final_date[1]) != period['stratum']:
        raise ValueError('dated colophon outside the career stratum')


def previous(root, screen):
    archive = root/'results'/LAST
    inputs = archive/'screen/inputs'
    qualifications = archive/'audit/source-exclusions.json'
    if (matched.digest((inputs/'source-seal.json').read_bytes()) != SOURCE_SHA or
            matched.digest(qualifications.read_bytes()) != QUALIFICATION_SHA):
        raise ValueError('Prior length study sources changed')
    reserved = length.previous(root, screen)
    matched.reserve_archive(root, LAST+'/screen', reserved, include_original_screen=False, expected_works=24)
    authors, titles, _, files, key, _, _ = reserved
    length.earlier.replication.reserve_credits(inputs, authors, titles, key)
    authors.update(key(v) for v in ALIASES)
    files[str(qualifications.relative_to(root))] = QUALIFICATION_SHA
    return reserved


def acquire(root, screen):
    # Visit the 201 late volumes first, then the previously unscreened early volumes.
    # Give each volume only one position. The older studies' design volumes stay reserved.
    order = [800 + (13 + 53*i) % 201 for i in range(201)]
    order += [1 + (17 + 47*i) % 119 for i in range(119)]
    order += [120 + (347 + 179*i) % 680 for i in range(680)]
    matched.acquire(root, screen, count=TARGETS, reserve=previous, pair_count=PAIRS,
                    check_exact=True, check_windows=True, screen_work=screen_work, allow_exhaustion=True,
                    volume_order=order, date_work=date_work, date_stratum=date_stratum,
                    catalogue_cache=root/'results'/LAST/'screen/inputs/catalog')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('screen', type=Path)
    args = parser.parse_args()
    acquire(args.root, args.screen)
