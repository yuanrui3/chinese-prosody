"""Measure the stability of written 7s across two blind judges and three passes."""

import argparse
import csv
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path


JUDGES = ('gemini', 'claude')
GENRES = ('fu', 'prose')
FIELDS = ['item_id', 'work_id', 'author', 'genre', 'judge', 'pass', 'grade']
DRAWS = 10_000
SEED = 20261203


@dataclass(frozen=True)
class Item:
    item_id: str
    work_id: str
    author: str
    genre: str
    # Ratings in judge order, then pass order.
    grades: tuple


def read_items(path):
    by_item, by_work, ratings = {}, {}, defaultdict(dict)
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, delimiter='\t')
        if reader.fieldnames != FIELDS:
            raise ValueError(f'Expected columns {FIELDS}')
        for number, row in enumerate(reader, 2):
            if None in row or any(not v or v != v.strip() for v in row.values()):
                raise ValueError(f'Missing or malformed data on line {number}')
            uid, work, author, genre, judge, run, grade = (row[k] for k in FIELDS)
            if (genre not in GENRES or judge not in JUDGES or run not in ('1', '2', '3')
                    or grade not in tuple('1234567')):
                raise ValueError(f'Invalid genre, judge, pass or grade on line {number}')
            if by_item.setdefault(uid, (work, author, genre)) != (work, author, genre):
                raise ValueError(f'Conflicting metadata for {uid}')
            if by_work.setdefault(work, (author, genre)) != (author, genre):
                raise ValueError(f'Conflicting metadata for {work}')
            cell = (judge, int(run))
            if cell in ratings[uid]:
                raise ValueError(f'Duplicate rating for {uid} {cell}')
            ratings[uid][cell] = int(grade)
    if not by_item:
        raise ValueError('Empty ratings file')
    items = []
    for uid in sorted(by_item):
        if len(ratings[uid]) != 6:
            raise ValueError(f'Incomplete six-pass panel for {uid}')
        grades = tuple(tuple(ratings[uid][judge, run] for run in (1, 2, 3)) for judge in JUDGES)
        items.append(Item(uid, *by_item[uid], grades))
    return items


def conditional(hits, opportunities):
    return dict(hits=hits, opportunities=opportunities,
                rate=hits / opportunities if opportunities else None)


def percentiles(values):
    """Central empirical range with endpoints at observed order statistics."""
    if not values:
        return None
    values = sorted(values)
    return [values[math.ceil(p * len(values)) - 1] for p in (0.025, 0.975)]


def seven_counts(items):
    flags = [[{r.item_id for r in items if r.grades[j][p] == 7}
              for p in range(3)] for j in range(2)]
    repeat, cross = {}, {}
    for j, judge in enumerate(JUDGES):
        first, second, third = flags[j]
        base = len(first)
        two, three = len(first & second), len(first & third)
        same_both = len(first & second & third)
        same_either = len(first & (second | third))
        repeat[judge] = dict(
            sevens_each_pass=[len(s) for s in flags[j]], distinct_ever_seven=len(set.union(*flags[j])),
            distinct_first_pass_sevens=base, neither_later=base - same_either,
            exactly_one_later=same_either - same_both, both_later=same_both,
            pass2_given_1=conditional(two, base), pass3_given_1=conditional(three, base),
            pooled_later_given_1=conditional(two + three, 2 * base))
    pair_hits = [[len(g & c) for c in flags[1]] for g in flags[0]]
    n_joint = sum(map(sum, pair_hits))
    for j, judge in enumerate(JUDGES):
        cross[judge + '_as_reference'] = dict(
            all_pass_pairs=conditional(n_joint, 3 * sum(len(s) for s in flags[j])),
            first_pass_only=conditional(pair_hits[0][0], len(flags[j][0])))
    cross['pair_counts'] = [dict(gemini_pass=g + 1, claude_pass=c + 1, joint=pair_hits[g][c],
                                 gemini_7s=len(flags[0][g]), claude_7s=len(flags[1][c]))
                            for g in range(3) for c in range(3)]
    cross['pooled_joint_assignments'] = n_joint
    cross['distinct_ever_seven_by_both'] = len(set.union(*flags[0]) & set.union(*flags[1]))
    return {'repeat': repeat, 'cross': cross}


def rates(summary):
    for judge in JUDGES:
        yield 'repeat_' + judge, summary['repeat'][judge]['pooled_later_given_1']
        yield 'cross_given_' + judge, summary['cross'][judge + '_as_reference']['all_pass_pairs']


def author_uncertainty(works, draws, rng):
    """Sample authors as intact clusters, preserving all their works and six passes."""
    authors = defaultdict(lambda: defaultdict(Counter))
    for work_id, (author, summary) in works.items():
        for key, metric in rates(summary):
            authors[author][key].update({k: metric[k] for k in ('hits', 'opportunities')})
    names = sorted(authors)
    # Retain the common resampling indices for all endpoints.
    weights = [Counter(rng.choices(names, k=len(names))) for _ in range(draws)] if len(names) > 1 else []
    output = {}
    for key in authors[names[0]]:
        cells = {a: authors[a][key] for a in names}
        hits, opps = sum(c['hits'] for c in cells.values()), sum(c['opportunities'] for c in cells.values())
        eligible = [a for a in names if cells[a]['opportunities']]
        loo = {a: conditional(hits - c['hits'], opps - c['opportunities'])['rate']
               for a, c in cells.items()}
        valid_loo = [x for x in loo.values() if x is not None]
        values = []
        if len(eligible) >= 2:
            for sample in weights:
                total = sum(sample[a] * cells[a]['opportunities'] for a in eligible)
                if total:
                    values.append(sum(sample[a] * cells[a]['hits'] for a in eligible) / total)
        output[key] = dict(informative_authors=len(eligible),
                           informative_works=sum(dict(rates(s))[key]['opportunities'] > 0
                                                 for _, s in works.values()),
                           author_cluster_95=percentiles(values), valid_bootstrap_draws=len(values),
                           leave_one_author_out=loo,
                           leave_one_author_out_range=[min(valid_loo), max(valid_loo)] if valid_loo else None)
    return output


def chance_comparison(by_work, observed, draws, rng):
    """Randomize all six passes together for each simulated nine-pair total."""
    strata = []
    expected = 0.0
    totals = [0, 0]
    for items in by_work.values():
        passes = []
        for j in range(2):
            for p in range(3):
                eligible = tuple(i for i, r in enumerate(items) if r.grades[j][p] >= 6)
                count = sum(r.grades[j][p] == 7 for r in items)
                totals[j] += count
                passes.append((eligible, count))
        for g, ng in passes[:3]:
            for c, nc in passes[3:]:
                if ng and nc:
                    expected += len(set(g) & set(c)) * ng * nc / (len(g) * len(c))
        if any(n for _, n in passes[:3]) and any(n for _, n in passes[3:]):
            strata.append(passes)
    out = dict(observed_joint_assignments=observed, expected_joint_assignments=expected,
               simulated_95=None, p_greater_equal=None, draws=0,
               works_with_both_judges_using_7=len(strata))
    if not all(totals):
        return out
    null = []
    for _ in range(draws):
        overlap = 0
        for passes in strata:
            # Each chosen sentence contributes once for every pair of passes that selected it.
            gs = Counter(i for eligible, n in passes[:3] for i in rng.sample(eligible, n))
            overlap += sum(gs[i] for eligible, n in passes[3:] for i in rng.sample(eligible, n))
        null.append(overlap)
    exceed = sum(n >= observed for n in null)
    out.update(simulated_95=percentiles(null), draws=draws, simulations_at_least_observed=exceed,
               p_greater_equal=(1 + exceed) / (1 + draws))
    return out


def intact_profile_control(items, observed, draws, rng):
    """Preserve each judge's retest behavior while randomizing cross-judge alignment."""
    # Across the nine pass pairs, an item's contribution equals the product of its
    # two counts of 7. Permuting these counts gives precisely the same totals as
    # permuting the underlying three-pass profiles, even when pass order differs.
    counts, means, movable = [], [], []
    for j in range(2):
        groups = defaultdict(list)
        frequencies = [r.grades[j].count(7) for r in items]
        for i, r in enumerate(items):
            eligibility = tuple(v >= 6 for v in r.grades[j])
            groups[r.work_id, eligibility].append(i)
        local_means = [0.0] * len(items)
        shifts = []
        for indices in groups.values():
            values = [frequencies[i] for i in indices]
            mean = sum(values) / len(values)
            for i in indices:
                local_means[i] = mean
            if min(values) != max(values):
                shifts.append((indices, values))
        counts.append(frequencies)
        means.append(local_means)
        movable.append(shifts)
    out = dict(observed_joint_assignments=observed,
               expected_joint_assignments=sum(g * c for g, c in zip(*means)),
               strata_with_variable_seven_counts={j: len(s) for j, s in zip(JUDGES, movable)},
               simulated_95=None, p_greater_equal=None, draws=0)
    if not all(map(sum, counts)):
        return out
    null = []
    for _ in range(draws):
        for frequencies, shifts in zip(counts, movable):
            for indices, values in shifts:
                for i, v in zip(indices, rng.sample(values, len(values))):
                    frequencies[i] = v
        null.append(sum(g * c for g, c in zip(*counts)))
    exceed = sum(n >= observed for n in null)
    out.update(simulated_95=percentiles(null), distinct_simulated_totals=len(set(null)), draws=draws,
               simulations_at_least_observed=exceed, p_greater_equal=(1 + exceed) / (1 + draws))
    return out


def analyze(items, draws=DRAWS, seed=SEED):
    if draws < 1:
        raise ValueError('Require at least one draw')
    output = dict(seed=seed, requested_draws=draws, primary_genre='fu', genres={},
                  outcome='Written 音律美, grade 7',
                  permutation_unit='Within each work, judge and pass; keep the observed >=6 eligible set and number of 7s fixed.',
                  intact_profile_control='Permute each judge’s complete three-pass profiles within work and identical per-pass >=6 eligibility. This preserves within-judge stability.',
                  interval_unit='Authors are resampled with replacement, retaining their works and all six grades per sentence.')
    for gi, genre in enumerate(GENRES):
        selected = sorted((r for r in items if r.genre == genre), key=lambda r: r.item_id)
        if not selected:
            raise ValueError(f'Missing required genre: {genre}')
        by_work = defaultdict(list)
        for r in selected:
            by_work[r.work_id].append(r)
        work_counts = {w: (rows[0].author, seven_counts(rows)) for w, rows in by_work.items()}
        result = seven_counts(selected)
        result.update(items=len(selected), works=len(by_work), authors=len({r.author for r in selected}),
                      grade_histograms={judge: [dict(sorted(Counter(r.grades[j][p] for r in selected).items()))
                                               for p in range(3)] for j, judge in enumerate(JUDGES)},
                      work_counts={w: dict(author=a, items=len(by_work[w]), **s)
                                   for w, (a, s) in work_counts.items()})
        result['chance'] = chance_comparison(by_work, result['cross']['pooled_joint_assignments'],
                                             draws, random.Random(seed + gi * 2))
        result['intact_profile_chance'] = intact_profile_control(
            selected, result['cross']['pooled_joint_assignments'], draws, random.Random(seed + gi + 4))
        result['uncertainty'] = author_uncertainty(work_counts, draws, random.Random(seed + gi * 2 + 1))
        output['genres'][genre] = result
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('ratings', type=Path, help='Headered long TSV with all six ratings per sentence')
    parser.add_argument('report', type=Path, help='Destination JSON')
    args = parser.parse_args()
    data = analyze(read_items(args.ratings))
    data['ratings_sha256'] = hashlib.sha256(args.ratings.read_bytes()).hexdigest()
    contents = json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + '\n'
    try:
        with args.report.open('x', encoding='utf-8') as output:
            output.write(contents)
    except FileExistsError:
        if args.report.read_text(encoding='utf-8') != contents:
            parser.error('Existing report differs; choose a new destination')
