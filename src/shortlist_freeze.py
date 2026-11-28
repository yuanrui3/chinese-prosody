"""Freeze a blind close-reading shortlist and the released numerical scorer before references."""

import argparse
from collections import Counter, defaultdict
from itertools import groupby
from math import isfinite
from pathlib import Path
from random import Random

from . import length_challenge as length
from . import rank_miss_transfer as transfer
from . import within_work_replication as replay
from . import within_work_rank as rank
from .written_rhyme_readers import read_judgments, verify_inputs
from .written_rhyme_sources import blind_packet


LAST_LENGTH = 'length-challenge-20261128b'
LENGTH_POOL_SHA = '4f60e12bc54ac345250a7a09f6e7ebc1cac47f49d9bc088371311dabfa8992c1'
LENGTH_SOURCE_SHA = '182aec44c1c2ddc94475bf468afbca4dcc53d1f223028edb8cad0745bb982a37'
RUBRIC_COMMIT = '3cca4e4b393d1fb5ba10701f5a65d39c5c13253a'
RUBRIC_SHA = 'f6424a4b36082db7ba801152f1aeb122502024acdd9b7c320496d0ad8f3c6997'
RUBRIC_SEED = 'shortlist-written-editorial-v1'
CUTOFF = 6.5
read, digest, save = replay.read, replay.digest, rank.save_sealed


def score_pool(root, run, gpu):
    source, results = run / 'screen/inputs', run / 'results'
    verify_inputs(source)
    corpus = read(source / 'corpus.json')
    works = read(source / 'sources.json')['works']
    original, reference, lexicons, checks = transfer.verify_archives(root, corpus, works, gpu)
    models = original['models']
    for study, previous_source, previous_fit, source_sha, fit_sha, size in (
            (length.LAST, 'inputs', 'results/forecasts.json', length.LAST_SOURCE, length.LAST_FORECAST, 256),
            (LAST_LENGTH, 'screen/inputs', 'results/length-screen-forecasts.json', LENGTH_SOURCE_SHA, LENGTH_POOL_SHA, 552)):
        prior = root / 'results' / study
        inp = prior / previous_source
        old = replay.checked_json(prior / previous_fit, fit_sha, 'archived forecasts')
        replay.checked_json(inp / 'source-seal.json', source_sha, 'archived sources')
        verify_inputs(inp)
        if old['models']['current'] != models['current'] or old['hashes']['lexicons'] != original['hashes']['lexicons']:
            raise ValueError('The released model or historical dictionaries changed in the archive')
        previous = replay.checked_json(inp / 'corpus.json', old['hashes']['corpus'], 'archived corpus')
        replay.check_fresh(corpus, works, previous, read(inp / 'sources.json')['works'], reference)
        forecasts, device = replay.score(previous, rank.earlier.features(previous, lexicons), models, gpu)
        if len(forecasts) != size:
            raise ValueError('Unexpected number of archived forecasts')
        checks[study] = {'targets': size, 'forecast_sha256': fit_sha, 'source_seal_sha256': source_sha,
                         'maximum_absolute_errors': replay.check_replay(old['predictions'], forecasts),
                         'cuda': device}
    scored, device = replay.score(corpus, rank.earlier.features(corpus, lexicons), models, gpu)
    preds = []
    for row in scored:
        value = row['predictions']['current']
        preds.append({**row, 'predictions': {'current': value}, 'numerical_selected': value >= CUTOFF})
    pool = {'model': models['current'], 'predictions': preds, 'threshold': CUTOFF, 'replay': checks, 'cuda': device,
            'hashes': {**original['hashes'], 'corpus': digest(source / 'corpus.json'),
                       'source_seal': digest(source / 'source-seal.json'), 'scorer': digest(Path(__file__))}}
    results.mkdir(parents=True, exist_ok=True)
    save(results / 'numerical-screen.json', pool)
    return pool


def masked_views(rows):
    reference, ref_key = blind_packet(rows)
    # Independently permute targets and the work blocks. Within each work the nominator
    # must still be able to read the entire text in the edition's original order.
    ref_order = [item['blind_id'] for item in reference]
    lookup = {item['blind_id']: item for item in reference}
    rng = Random(RUBRIC_SEED)
    close_order = list(ref_order)
    rng.shuffle(close_order)
    if len(close_order) > 1 and close_order == ref_order:
        close_order = close_order[1:] + close_order[:1]
    close, close_key = [], {}
    for new, old in zip(ref_order, close_order, strict=True):
        close.append({**lookup[old], 'blind_id': new})
        close_key[new] = ref_key[old]
    inverse = {ident: blind for blind, ident in close_key.items()}
    blocks = [list(group) for _, group in groupby(rows, lambda r: r['work_id'])]
    rng.shuffle(blocks)
    works, context_id = [], 0
    for n, block in enumerate(blocks, 1):
        paragraphs = []
        for _, paragraph in groupby(block, lambda r: r['section']):
            units = []
            for row in paragraph:
                ident = inverse.get(row['id'])
                if not ident:
                    context_id += 1
                    ident = f'X{context_id:04}'
                units.append({'id': ident, 'text': row['text']})
            paragraphs.append(units)
        works.append({'id': f'A{n:03}', 'paragraphs': paragraphs})
    return reference, ref_key, close, close_key, works


def immutable_copy(source, target):
    data = source.read_bytes()
    try:
        with target.open('xb') as out:
            out.write(data)
    except FileExistsError:
        if target.read_bytes() != data:
            raise ValueError(f'The frozen {target.name} differs on replay')


def freeze(run, pool, exclusion_file):
    source, inp, close, results = (run / x for x in ('screen/inputs', 'inputs', 'close', 'results'))
    verify_inputs(source)
    if pool['hashes']['source_seal'] != digest(source / 'source-seal.json') or pool['hashes']['scorer'] != digest(Path(__file__)):
        raise ValueError('Changed source screen or scoring procedure')
    for folder in (inp, close, results):
        folder.mkdir(parents=True, exist_ok=True)
    manifest = read(source / 'sources.json')
    omitted = read(exclusion_file)['exclude_period_pairs']
    if not isinstance(omitted, list) or any(type(i) is not int for i in omitted) or len(set(omitted)) != len(omitted):
        raise ValueError('Expected unique integer source-period exclusions')
    groups = defaultdict(list)
    for w in manifest['works']:
        groups[w['period_pair']].append(w)
    if set(omitted) - set(groups) or any(len(w) != 2 or {i['genre'] for i in w} != {'fu','prose'}
                                        or len({i['period_evidence']['stratum'] for i in w}) != 1 for w in groups.values()):
        raise ValueError('Invalid source exclusions or unmatched period groups')
    works = [w for w in manifest['works'] if w['period_pair'] not in omitted]
    kept = {w['work_id'] for w in works}
    if not kept:
        raise ValueError('No complete source matches survived period review')
    rows = [r for r in read(source / 'corpus.json') if r['work_id'] in kept]
    preds = [r for r in pool['predictions'] if r['work_id'] in kept]
    targets = [r for r in rows if r['target']]
    if len({r['id'] for r in preds}) != len(preds) or {r['id'] for r in preds} != {r['id'] for r in targets}:
        raise ValueError('Incomplete numerical target roster')
    by_work = Counter(r['work_id'] for r in targets)
    if any(by_work[w['work_id']] != w['targets'] for w in works):
        raise ValueError('Source manifest and reading counts differ')
    ref, ref_key, order, close_key, context = masked_views(rows)
    for file, data in (('corpus.json', rows), ('sources.json', {**manifest, 'works': works}),
                       ('reading.json', ref), ('reader-key.json', ref_key)):
        save(inp / file, data)
    save(inp / 'source-seal.json', {p:digest(inp / p) for p in ('corpus.json','sources.json','reading.json','reader-key.json')})
    for file, data in (('reading.json',order),('reader-key.json',close_key),('works.json',context)):
        save(close / file, data)
    research = Path(__file__).resolve().parent.parent / 'research'
    immutable_copy(research / 'shortlist-close-rubric.md', close / 'rubric.md')
    immutable_copy(research / 'shortlist-close-instructions.txt', close / 'instructions.txt')
    if digest(close / 'rubric.md') != RUBRIC_SHA:
        raise ValueError('Close-reading rubric differs from the published original')
    bound = packet_hashes(run)
    forecasts = {'predictions': preds, 'targets': len(preds), 'model': pool['model'], 'threshold': CUTOFF,
                 'replay': pool['replay'], 'cuda': pool['cuda'], 'rubric_commit': RUBRIC_COMMIT,
                 'source_exclusions': omitted, 'hashes': {**pool['hashes'], **bound,
                     'screen_source_seal': digest(source/'source-seal.json'), 'screen_forecasts': digest(results/'numerical-screen.json'),
                     'source_review': digest(exclusion_file)}}
    save(results / 'forecasts.json', forecasts)
    return forecasts


def packet_hashes(run):
    files = {'corpus':'inputs/corpus.json', 'source_seal':'inputs/source-seal.json',
             'reference_key':'inputs/reader-key.json', 'reference_packet':'inputs/reading.json',
             'close_packet':'close/reading.json', 'close_key':'close/reader-key.json', 'close_works':'close/works.json',
             'rubric':'close/rubric.md', 'close_prompt':'close/instructions.txt'}
    return {k:digest(run / p) for k,p in files.items()}


def nominate(run):
    close, results = run / 'close', run / 'results'
    verify_inputs(run / 'inputs')
    file = results / 'forecasts.json'
    forecasts = read(file)
    hashes = packet_hashes(run)
    if any(forecasts['hashes'][k] != sha for k,sha in hashes.items()) or hashes['rubric'] != RUBRIC_SHA:
        raise ValueError('Pre-nomination prediction or packet checks failed')
    packet = {r['blind_id']:r for r in read(close / 'reading.json')}
    key = read(close / 'reader-key.json')
    location = Path((run / 'readers/close.path').read_text().strip()) / 'ratings.tsv'
    if any(location.resolve() == (Path(p.read_text().strip())/'ratings.tsv').resolve()
           for p in (run/'readers/primary.path', run/'readers/second.path') if p.is_file()):
        raise ValueError('The nominator and reference reader must use separate submissions')
    responses = read_judgments(location, packet, key)
    rated = {r['id']:r for r in responses.values()}
    preds = forecasts['predictions']
    if len(rated) != len(preds) or rated.keys() != {r['id'] for r in preds}:
        raise ValueError('The complete nominator and numerical rosters must coincide')
    calls = []
    for row in preds:
        value = row['predictions']['current']
        nomination = rated[row['id']]['score']
        if not isfinite(value) or not 1 <= value <= 7 or row['numerical_selected'] != (value >= CUTOFF):
            raise ValueError('Invalid frozen numerical score or threshold')
        calls.append({k:row[k] for k in ('id','work_id','genre')} | {
            'numerical_score':value, 'numerical_selected':value >= CUTOFF,
            'close_score':nomination, 'close_selected':nomination == 7})
    sealed = {'predictions':calls, 'threshold':CUTOFF, 'close_threshold':7,
              'hashes': {**hashes, 'forecasts':digest(file), 'close_tsv':digest(location)}}
    save(results / 'shortlist.json', sealed)
    return sealed


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('score','predict','nominate'))
    parser.add_argument('root', type=Path)
    parser.add_argument('run', type=Path)
    parser.add_argument('--gpu', action='store_true')
    parser.add_argument('--exclude-pairs', type=Path)
    a = parser.parse_args()
    if not a.run.resolve().is_relative_to(a.root.resolve()):
        parser.error('Use a dedicated run under the Gilbreth project directory')
    if a.phase == 'nominate':
        print('Sealed close and numerical predictions:', len(nominate(a.run)['predictions']))
    else:
        cache = a.run / 'results/numerical-screen.json'
        pool = read(cache) if cache.exists() else score_pool(a.root, a.run, a.gpu)
        if a.gpu and not pool['cuda']:
            raise ValueError('The cached predictions do not carry the requested GPU check')
        if a.phase == 'predict':
            if not a.exclude_pairs:
                parser.error('Supply the sealed whole-pair source review')
            print('Sealed masked targets:', freeze(a.run, pool, a.exclude_pairs)['targets'])
        else:
            print('Scored screening targets:', len(pool['predictions']))
