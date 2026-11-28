"""Verify that the source amendment preserved strict-cohort predictions and both blind text views."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def prediction_map(source, forecast):
    works = {w['work_id']: w['revision'] for w in read(source/'sources.json')['works']}
    texts = {r['id']: (works[r['work_id']], r['text']) for r in read(source/'corpus.json') if r['target']}
    values = {texts[r['id']]:r['predictions']['current'] for r in read(forecast)['predictions']}
    require(len(values) == len(texts), 'Incomplete forecasts or duplicate target text within a work')
    return values


def main(run):
    strict = run/'strict-archive'
    old_source = strict/'screen/inputs'
    if not old_source.is_dir():
        old_source = run/'strict/inputs'
    if not old_source.is_dir():
        old_source = run/'screen/inputs'
    old = prediction_map(old_source, strict/'results/numerical-screen.json')
    source, results = run/'inputs', run/'results'
    new = prediction_map(source, results/'forecasts.json')
    strict_revisions = {v for v,_ in old}
    present = {v for v,_ in new}
    expected = {k for k in old if k[0] in present}
    require(expected == {k for k in new if k[0] in strict_revisions}, 'Strict target membership changed')
    error = max((abs(old[k]-new[k]) for k in expected), default=None)
    require(error is None or error < 1e-10, 'Strict released scores changed on replay')
    rows = read(source/'corpus.json')
    source_works = []
    for _, w in groupby(rows, lambda r:r['work_id']):
        source_works.append(tuple(tuple(r['text'] for r in p) for _,p in groupby(w,lambda r:r['section'])))
    neutral = read(run/'close/works.json')
    close_works = [tuple(tuple(r['text'] for r in p) for p in w['paragraphs']) for w in neutral]
    require(Counter(source_works) == Counter(close_works), 'Full-work text, order or paragraph breaks changed')
    texts = {r['id']:r['text'] for r in rows if r['target']}
    for folder in [source, run/'close']:
        packet = read(folder/'reading.json')
        key = read(folder/'reader-key.json')
        require(set(key.values()) == texts.keys() and len(key) == len(texts) == len(packet),
                'Blind target coverage differs')
        for item in packet:
            require(set(item) == {'blind_id','text','before','after'} and texts[key[item['blind_id']]] == item['text'],
                    'Unexpected metadata or changed blind target')
    output = {'strict_targets_retained':len(expected), 'strict_targets_sampled':len(old),
              'max_abs_score_change':error, 'works':len(neutral), 'target_sentences':len(texts),
              'forecast_sha256':sha256((results/'forecasts.json').read_bytes()).hexdigest()}
    serialized = json.dumps(output,indent=2)+'\n'
    out = results/'shortlist-packet-check.json'
    if out.exists():
        require(out.read_text() == serialized, 'Changed packet verification')
    else:
        with out.open('x') as stream:
            stream.write(serialized)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('run',type=Path)
    main(parser.parse_args().run)
