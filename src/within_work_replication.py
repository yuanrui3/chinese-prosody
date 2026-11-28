"""Replay the two archived written prosody models, then freeze their rankings on new works."""

import argparse
from pathlib import Path

import numpy as np

from . import within_work_rank as original
from .masked_rhyme_sources import base_title
from .yu_review_sources import norm

read = original.frozen.read
digest = original.frozen.digest
PRIOR = 'within-work-rank-hifqn0Ob'
FORECAST_SHA = '8db4478395fea5bda172c9db54d3dc2dfa3b2d6b2f389f9b05e64055db2be3c7'
SOURCE_SEAL = 'c8b4641aefc32fa853029ac746824f5f14565ecad00905e94303207c698df425'
TOLERANCE = 1e-10


def checked_json(path, expected, label):
    if digest(path) != expected:
        raise ValueError(f'Changed {label}: {path.name}')
    return read(path)


def score(rows, features, models, gpu=False):
    # The pairwise utility is unbounded. The released model has always clipped to [1, 7].
    values = original.standardized(models['pairwise'], features) @ models['pairwise']['weights']
    current = np.clip(original.context.predict(models['current'], features), 1., 7.)
    if not np.isfinite(values).all() or not np.isfinite(current).all() or len(values) != len(rows):
        raise ValueError('Invalid frozen forecasts')
    gpu_check = None
    if gpu:
        import torch
        raw = torch.as_tensor(original.context.feature_matrix(features, models['current']['names']),
                              dtype=torch.float64, device='cuda')
        maximum = {}
        for method, cpu in (('pairwise', values), ('current', current)):
            model = models[method]
            def tensor(x):
                return torch.as_tensor(x, dtype=torch.float64, device=raw.device)
            x = torch.where(torch.isfinite(raw), raw - tensor(model['means']), 0.) / tensor(model['scales'])
            forecast = model['intercept'] + x @ tensor(model['weights'])
            if method == 'current':
                forecast = forecast.clamp(1., 7.)
            maximum[method] = float(np.max(np.abs(forecast.cpu().numpy() - cpu)))
            if not np.isfinite(maximum[method]) or maximum[method] > TOLERANCE:
                raise ValueError(f'{method} GPU forecast mismatch')
        gpu_check = {'device':torch.cuda.get_device_name(), 'max_prediction_errors':maximum}
    return [{**{k:r[k] for k in ('id','work_id','genre','author')},
             'predictions':{'pairwise':float(values[i]),'current':float(current[i]),'always_6':6.}}
            for i,r in enumerate(rows) if r['target']], gpu_check


def check_replay(expected, actual):
    roster = {r['id']:r for r in expected}
    if (len(roster) != len(expected) or len(actual) != len(expected)
            or roster.keys() != {r['id'] for r in actual}):
        raise ValueError('Replay target IDs differ')
    differences = {m:[] for m in original.METHODS}
    for row in actual:
        old = roster[row['id']]
        if any(row[k] != old[k] for k in ('work_id','author','genre')):
            raise ValueError('Replay source metadata differs')
        for m in differences:
            differences[m].append(abs(row['predictions'][m] - old['predictions'][m]))
    if any(not np.isfinite(d).all() or max(d) > TOLERANCE for d in differences.values()):
        raise ValueError('Original target forecasts differ on replay')
    return {m:max(d) for m,d in differences.items()}


def check_fresh(rows, works, old_rows, old_works, reference):
    original.baseline.validate_corpus(rows, reference)
    # Packet-local IDs can repeat across studies. Match the actual sources instead.
    for field, normalize in [('author',norm),('title',lambda t:norm(base_title(t))),('revision',str)]:
        new = {normalize(w[field]) for w in works}
        if len(new) != len(works) or new & {normalize(w[field]) for w in old_works}:
            raise ValueError(f'Repeated held-out {field}')
    old_text = {original.baseline.normalized_text(r) for r in old_rows + reference}
    if any(original.baseline.normalized_text(r) in old_text for r in rows if r['target']):
        raise ValueError('Repeated held-out target text')
    authors = {w['work_id']:w['author'] for w in works}
    if {r['work_id'] for r in rows} != authors.keys() or any(authors[r['work_id']] != r['author'] for r in rows):
        raise ValueError('Fresh corpus and source author roster differ')


def forecast(root, run, gpu=False):
    prior_dir = root/'results'/PRIOR
    inputs = run/'inputs'
    if prior_dir.resolve() == run.resolve():
        raise ValueError('Use a fresh replication directory')
    prior = checked_json(prior_dir/'results/forecasts.json', FORECAST_SHA, 'original forecast')
    checked_json(prior_dir/'inputs/source-seal.json', SOURCE_SEAL, 'original source seal')
    original.verify_inputs(prior_dir/'inputs')
    original.verify_inputs(inputs)
    archive = root/'results/grammatical-training-expansion-20261122/results'
    reference = checked_json(archive/'enriched-reference.json',prior['hashes']['training'],'training reference')
    release = checked_json(archive/'fresh-expanded-results.json',prior['hashes']['fit'],'released model')
    models = prior['models']
    if (models['current'] != release['models']['context_grammar']
            or models['pairwise']['names'] != list(original.baseline.FULL)
            or models['pairwise']['intercept'] != 0
            or any(models['pairwise'][k] != models['current'][k] for k in ('names','means','scales'))):
        raise ValueError('Archived models disagree with the release or the pinned feature scheme')
    lexicons, lex_hash = original.context.base.lexicon_data(root)
    if lex_hash != prior['hashes']['lexicons']:
        raise ValueError('Changed historical dictionaries')
    old_inputs = prior_dir/'inputs'
    old_rows = checked_json(old_inputs/'corpus.json',prior['hashes']['corpus'],'original corpus')
    old_preds, old_gpu = score(old_rows, original.earlier.features(old_rows,lexicons), models,gpu)
    if len(old_preds) != 128:
        raise ValueError('Expected all 128 original targets')
    errors = check_replay(prior['predictions'], old_preds)
    rows = read(inputs/'corpus.json')
    works = read(inputs/'sources.json')['works']
    check_fresh(rows, works, old_rows, read(old_inputs/'sources.json')['works'], reference)
    new_preds, new_gpu = score(rows, original.earlier.features(rows,lexicons), models,gpu)
    result = {'targets':len(new_preds), 'predictions':new_preds, 'models':models, 'training':prior['training'],
              'hashes':{'corpus':digest(inputs/'corpus.json'), 'training':prior['hashes']['training'],
                        'fit':prior['hashes']['fit'],'lexicons':lex_hash,'scoring_code':digest(Path(__file__)),
                        'original_forecasts':FORECAST_SHA,'original_source_seal':SOURCE_SEAL},
              'replay':{'original_targets':len(old_preds),'maximum_absolute_errors':errors,
                        'tolerance':TOLERANCE,'identical_coefficients':True,'refitted':False}}
    if gpu:
        result['cuda'] = {'original':old_gpu,'fresh':new_gpu}
    results = run/'results'
    results.mkdir(parents=True,exist_ok=True)
    original.save_sealed(results/'forecasts.json',result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('run',type=Path)
    parser.add_argument('--gpu',action='store_true')
    args = parser.parse_args()
    if not args.run.resolve().is_relative_to(args.root.resolve()):
        parser.error('Use a study directory on the Gilbreth project volume')
    data = forecast(args.root,args.run,args.gpu)
    print('Replayed',data['replay']['original_targets'],'original targets. Frozen fresh targets:',data['targets'])
