"""Evaluate internal intoning boundaries on approved, locally supplied CFE tables."""
import argparse
from collections import Counter, defaultdict
import csv
from functools import lru_cache
import json
from pathlib import Path
import random
import unicodedata

from data.phonology.annotate import candidates_for, han
from data.phonology.historical import load_historical
from data.phonology.modern import load_modern


def historical_tones(root):
    raw = root / 'data/raw/phonology'
    index = load_historical(raw)['guangyun']
    _, variants = load_modern(raw)

    @lru_cache(None)
    def lookup(char):
        readings, _ = candidates_for(char, index, variants)
        values = {r['pingze'] for r in readings if r['pingze']}
        if len(values) == 1:
            return next(iter(values))
        return 'ambiguous' if values else 'missing'

    return lookup


def syllable(ch):
    return han(ch) or unicodedata.category(ch) == 'Co'


def parse_lines(text, flags):
    """Accept per-character or Han-only binary flags. Reject uncertain line splits."""
    text = text.translate(str.maketrans('', '', '《》“”'))
    if len(text) == len(flags):
        for ch, flag in zip(text, flags):
            if not syllable(ch) and flag not in (ch, '0', '1'):
                raise ValueError('Misaligned punctuation')
        flags = ''.join(flag for ch, flag in zip(text, flags) if syllable(ch))
    flags = ''.join(flags.split())
    if not flags or set(flags) - {'0', '1'}:
        raise ValueError('Check stop encoding')
    if len(flags) != sum(map(syllable, text)):
        raise ValueError('Stop alignment mismatch')
    lines, chars = [], []
    offset = 0
    for ch in text + '。':
        if syllable(ch):
            chars.append(ch)
        elif ch in '，。！？；、：,;!?.\n':
            if chars:
                end = offset + len(chars)
                lines.append((''.join(chars), flags[offset:end]))
                offset = end
                chars = []
        elif not ch.isspace():
            raise ValueError(f'Unreviewed separator {ch!r}')
    if len(lines) < 2:
        raise ValueError('Verify line segmentation before scoring')
    return lines


def load_table(path, lookup):
    """Reserve every text identity, including those with unusable labels."""
    records = defaultdict(set)
    skipped = 0
    with path.open(encoding='utf-8-sig', newline='') as source:
        for row in csv.DictReader(source, delimiter='|'):
            text = row['诗词']
            identity = unicodedata.normalize('NFKC', ''.join(c for c in text if syllable(c)))
            entries = records[identity]
            try:
                lines = parse_lines(text, row['停顿'])
            except ValueError:
                skipped += 1
                continue
            features = tuple((tuple(map(lookup, s)), flags) for s, flags in lines)
            entries.add((row['体裁'], features))
    poems = [(key, *next(iter(values))) for key, values in records.items() if len(values) == 1]
    return poems, set(records), skipped


def examples(poems, rng=None):
    for i, (_, form, lines) in enumerate(poems):
        for number, (tones, flags) in enumerate(lines, 1):
            t = list(tones)
            if rng is not None:
                # Preserve dictionary coverage and ambiguity at their actual positions.
                known = [v for v in t if v in ('平', '仄')]
                rng.shuffle(known)
                t = [known.pop() if v in ('平', '仄') else v for v in t]
            for j in range(1, len(t)):
                position = (form, len(t), number, j)
                yield i, position, (t[j-1], t[j]), int(flags[j-1])


def predict(train, test, rng=None):
    base, detail = defaultdict(Counter), defaultdict(Counter)
    for _, pos, pair, y in examples(train, rng):
        base[pos][y] += 1
        detail[pos, pair][y] += 1
    counts = [[Counter() for _ in test] for _ in range(2)]
    for i, pos, pair, y in examples(test, rng):
        b, d = base[pos], detail[pos, pair]
        p = (b[1] + 1) / (sum(b.values()) + 2)
        # Ten baseline pseudo-observations stabilize sparse tone contexts.
        pt = (d[1] + 10 * p) / (sum(d.values()) + 10)
        for result, prob in zip(counts, (p, pt)):
            result[i][y, int(prob > 0.5)] += 1
    return counts


def metrics(rows, indices):
    total = Counter()
    for i in indices:
        total.update(rows[i])
    tp, fp, fn = total[1, 1], total[0, 1], total[1, 0]
    return dict(tp=tp, fp=fp, fn=fn, precision=tp/max(1, tp+fp),
                recall=tp/max(1, tp+fn), f1=2*tp/max(1, 2*tp+fp+fn))


def evaluate(train, test, draws=199, boot=2000):
    keys = {key for key, _, _ in test}
    before = len(train)
    train = [p for p in train if p[0] not in keys]
    if not train or not test or len(keys) != len(test):
        raise ValueError('Check split sizes and duplicate evaluation poems')
    groups = defaultdict(list)
    for i, (_, form, _) in enumerate(test):
        groups['overall'].append(i)
        groups['form/' + form].append(i)
    base, tone = predict(train, test)
    null = defaultdict(list)
    for seed in range(draws):
        _, shuffled = predict(train, test, random.Random(19001 + seed))
        for form, idx in groups.items():
            null[form].append(metrics(shuffled, idx)['f1'])
    results = {}
    rng = random.Random(7123)
    for form, idx in groups.items():
        b, t = metrics(base, idx), metrics(tone, idx)
        deltas = []
        for _ in range(boot):
            sample = rng.choices(idx, k=len(idx))
            deltas.append(metrics(tone, sample)['f1'] - metrics(base, sample)['f1'])
        deltas.sort()
        results[form] = dict(poems=len(idx), position=b, historical=t,
                             delta=t['f1']-b['f1'], interval=[deltas[boot//40], deltas[39*boot//40]],
                             shuffled_mean=sum(null[form])/draws,
                             shuffle_p=(1+sum(f >= t['f1'] for f in null[form]))/(1+draws))
    return dict(train=len(train), excluded=before-len(train), test=len(test),
                coverage=Counter(v for _, _, lines in test for tones, _ in lines for v in tones),
                results=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('tables', type=Path, help='Directory of approved CFE text files')
    args = parser.parse_args()
    lookup = historical_tones(args.root)
    test, held, skipped_test = load_table(args.tables / 'eval_paper.csv', lookup)
    train, _, skipped_train = load_table(args.tables / 'train.csv', lookup)
    train = [poem for poem in train if poem[0] not in held]
    result = evaluate(train, test)
    result['audit'] = dict(held_texts=len(held), skipped_test_rows=skipped_test,
                           skipped_train_rows=skipped_train)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
