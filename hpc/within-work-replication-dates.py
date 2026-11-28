"""Recompute the replication's planned comparison after source-only dating exclusions."""
from argparse import ArgumentParser
import json
from pathlib import Path

from src.within_work_rank import compare
from src.written_rhyme_readers import verify_inputs
from src.yu_review_baseline import save_sealed


def audit(run):
    inputs, results = run / 'inputs', run / 'results'
    verify_inputs(inputs)
    works = json.loads((inputs / 'sources.json').read_bytes())['works']
    forecasts = json.loads((results / 'forecasts.json').read_bytes())['predictions']
    # Each omission removes an intact match with equal numbers of fu and prose.
    pair_by_revision = {w['revision']: w['period_pair'] for w in works}
    confirmed = {pair_by_revision[1978343], pair_by_revision[1973818]}
    event_dates = {pair_by_revision[1981343], pair_by_revision[1975950]}
    checks = {}
    for name, omitted in [('documented_composition', confirmed), ('including_event_dates', confirmed | event_dates)]:
        keep = {w['work_id'] for w in works if w['period_pair'] not in omitted}
        targets = [r for r in forecasts if r['work_id'] in keep]
        ids = {r['id'] for r in targets}
        check = {'omitted_period_pairs': sorted(omitted), 'remaining_works': len(keep)}
        for role, file in [('primary', 'ratings.json'), ('second', 'ratings-second.json')]:
            labels = [r for r in json.loads((inputs / file).read_bytes()) if r['id'] in ids]
            evaluation = compare(targets, labels, gpu=True)
            summary = evaluation['groups']['all']['seven_vs_five_six']
            check[role] = {k:summary[k] for k in ('eligible_works','pairs','methods','paired')}
        checks[name] = check
    save_sealed(results / 'dating-sensitivity.json', checks)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    audit(parser.parse_args().run)
