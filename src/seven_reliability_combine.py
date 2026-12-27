"""Join independently sealed reliability waves, verify their evidence and run the frozen analysis."""

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys

from . import seven_reliability as stats
from . import seven_reliability_import as importer


def read(path):
    return json.loads(path.read_bytes())


def project_root(runs):
    """Resolve sibling and nested source frames under one Gilbreth results tree."""
    runs = [run.resolve() for run, _ in runs]
    for parent in runs[0].parents:
        results = parent / 'results'
        if (results/'shortlist-transfer-ESxNcIpj/code').is_dir() and (parent/'data/raw/phonology').is_dir():
            importer.require(all(results in run.parents for run in runs),
                             'Source frames must share the Gilbreth results tree')
            return parent
    raise ValueError('Could not locate the Gilbreth project containing the frozen frames')


def project_key(root):
    """Use the same pinned historical-character normalization as the Gilbreth source screen."""
    import src
    archive = root / 'results/shortlist-transfer-ESxNcIpj/code'
    if archive.is_dir():
        src.__path__.append(str(archive / 'src'))
        sys.path.append(str(archive))
    from data.phonology.modern import ARCHIVE
    from .semicolon_turn_sources import variant_families
    from .yu_review_sources import norm
    variants = variant_families(root / 'data/raw/phonology' / ARCHIVE)
    return lambda text: norm(text).translate(variants)


def compare_frames(runs, key):
    """Check all nominated works in the included waves, regardless of whether a judge gave 7."""
    result = {'frames': [], 'waves_in_order': []}
    seen_authors, seen_works, seen_items, seen_editions, seen_sources = set(), set(), set(), set(), set()
    earlier_sentences, earlier_windows, all_rows = set(), set(), []
    all_titles = defaultdict(list)
    n_sevens, n_pairs = 0, 0
    current_stats_sha = importer.sha(Path(stats.__file__).read_bytes())
    check = importer.require
    for run, through in runs:
        frame_name = str(run.relative_to(runs[0][0].parent))
        receipt = importer.import_run(run, through, verify_only=True)
        directory = run / 'results' / f'w{through:02d}'
        seal = read(run / 'inputs/packet-seal.json')
        corpus = {r['id']: r for r in read(run / 'inputs/corpus.json')}
        works = {r['work_id']: r for r in read(run / 'inputs/sources.json')['works']}
        source_seal = read(run / 'inputs/source-seal.json')
        for rel, h in source_seal.items():
            source = (run / rel).resolve()
            check(any(r.resolve() in source.parents for r, _ in runs) and importer.sha(source.read_bytes()) == h,
                  f'Source seal mismatch at {rel}')
        hashes = seal['input_sha256']
        check(hashes['code/src/seven_reliability.py'] == current_stats_sha,
              'Analysis differs from the version sealed before grading')
        spec = {k: hashes[k] for k in ('code/src/seven_reliability.py', 'code/seven-reliability.md',
                                       'code/seven-reliability-prepare.py')}
        if 'method_sha256' in result:
            check(result['method_sha256'] == spec, 'Frames used different analysis, protocol, or packet preparation')
        result['method_sha256'] = spec
        for packet, info in receipt['receipts'].items():
            src = packet.split('/')[0], info['source_identity']
            check(src not in seen_sources, f'Reused provider chat across frames: {packet}')
            seen_sources.add(src)
        with (directory / 'ratings.tsv').open(encoding='utf-8', newline='') as stream:
            rows = list(csv.DictReader(stream, delimiter='\t'))
        ids = {r['item_id'] for r in rows}
        check(not ids.intersection(seen_items), 'Item ID reused across frames')
        seen_items.update(ids)
        work_ids = {corpus[i]['work_id'] for i in ids}
        check(not work_ids.intersection(seen_works), 'Work ID reused across frames')
        seen_works.update(work_ids)
        current_sentences, current_windows = set(), set()
        for wid in sorted(work_ids):
            w = works[wid]
            author = key(w['author'])
            check(author and author not in seen_authors, f'Repeated author across independent works: {wid}')
            seen_authors.add(author)
            edition = str(w['revision'])
            check(edition not in seen_editions, f'Repeated work revision: {edition}')
            seen_editions.add(edition)
            all_titles[key(w['title'].split('（')[0])].append(wid)
            texts = [(i, corpus[i]) for i in ids if corpus[i]['work_id'] == wid]
            check(len(texts) == w['sentences'], f'Incomplete whole work: {wid}')
            for i, r in texts:
                check(r['author'] == w['author'] and r['genre'] == w['genre'], f'Inconsistent source metadata for {i}')
                s = key(r['text'])
                check(s, f'Empty normalized sentence: {i}')
                windows = {s[n:n+12] for n in range(len(s)-11)}
                check(not (len(s) >= 6 and s in earlier_sentences) and not windows.intersection(earlier_windows),
                      f'Repeated source passage across sealed frames: {i}')
                current_sentences.add(s)
                current_windows.update(windows)
        earlier_sentences.update(current_sentences)
        earlier_windows.update(current_windows)
        result['frames'].append(dict(run=frame_name, through_wave=through,
                                     packet_seal_sha256=receipt['frozen_inputs_sha256']['packet-seal.json'],
                                     source_seal_sha256=importer.sha((run/'inputs/source-seal.json').read_bytes()),
                                     receipt_sha256=importer.sha((directory/'rating-receipts.json').read_bytes()),
                                     canonical_sha256=receipt['canonical_ratings_sha256']))
        for number in range(1, through+1):
            check(n_sevens < 20 and n_pairs < 32, 'Included a wave after the prespecified stopping point')
            decl = seal['waves'][str(number)]
            pairs = set(decl['period_pairs'])
            wave_items = {i for i in ids if corpus[i]['period_pair'] in pairs}
            check(len(wave_items) == decl['n'], 'Mismatch in cumulative wave membership')
            for pair in pairs:
                members = {corpus[i]['work_id'] for i in wave_items if corpus[i]['period_pair'] == pair}
                check(len(members) == 2 and {works[k]['genre'] for k in members} == {'fu','prose'},
                      'Each pair must have one rhapsody and one prose work')
                check(len({works[k]['era'] for k in members}) == 1, 'Pair has different historical eras')
            added = sum(r['item_id'] in wave_items and r['genre'] == 'fu' and r['judge'] == 'claude'
                        and r['pass'] == '1' and r['grade'] == '7' for r in rows)
            n_pairs += len(pairs)
            n_sevens += added
            check(n_pairs <= 32, 'Wave exceeds the prospective work ceiling')
            result['waves_in_order'].append(dict(run=frame_name, wave=number, pairs=len(pairs),
                                            sentences=len(wave_items), new_claude_pass1_rhapsody_sevens=added,
                                            cumulative_claude_pass1_rhapsody_sevens=n_sevens, cumulative_pairs=n_pairs))
        all_rows.extend(rows)
    result['shared_base_titles'] = {k:v for k,v in all_titles.items() if len(v) > 1}
    result['count_target_reached'] = n_sevens >= 20
    result['study_work_ceiling_reached'] = n_pairs >= 32
    result['source_chat_count'] = len(seen_sources)
    result['items'], result['ratings'] = len(seen_items), len(all_rows)
    return all_rows, result


def combine(out, runs, key, verify_only=False):
    runs = [(r.resolve(), n) for r, n in runs]
    importer.require(runs and len({r for r, _ in runs}) == len(runs), 'List each source frame once')
    out = out.resolve()
    importer.require(out.parent == runs[0][0].parent and all(r != out and r not in out.parents for r, _ in runs),
                     'Choose a separate sibling output directory outside every original frame')
    rows, manifest = compare_frames(runs, key)
    rows.sort(key=lambda r: (r['item_id'],r['judge'],r['pass']))
    lines = ['\t'.join(stats.FIELDS)] + ['\t'.join(row[k] for k in stats.FIELDS) for row in rows]
    table = ('\n'.join(lines)+'\n').encode()
    files = {'ratings.tsv': table}
    manifest['combined_ratings_sha256'] = importer.sha(table)
    if verify_only:
        importer.require((out/'ratings.tsv').read_bytes() == table, 'Changed combined ratings')
    else:
        out.mkdir(exist_ok=True, parents=True)
        importer.install(out/'ratings.tsv',table)
    results = stats.analyze(stats.read_items(out/'ratings.tsv'))
    results['ratings_sha256'] = manifest['combined_ratings_sha256']
    files['reliability.json'] = importer.json_bytes(results)
    manifest['combined_analysis_sha256'] = importer.sha(files['reliability.json'])
    files['combined-receipt.json'] = importer.json_bytes(manifest)
    for name, data in files.items():
        path = out / name
        if verify_only:
            importer.require(path.read_bytes() == data, f'Changed combined output: {name}')
        else:
            importer.install(path, data)
    return manifest


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--include', nargs=2, metavar=('RUN','THROUGH_WAVE'), action='append', required=True)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    runs = [(Path(run).resolve(),int(wave)) for run, wave in args.include]
    manifest = combine(args.out, runs, project_key(project_root(runs)), args.verify_only)
    print(f"Verified {manifest['items']} sentences and {manifest['ratings']} judgments across {len(runs)} frames.")
