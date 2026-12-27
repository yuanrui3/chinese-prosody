"""Prepare and replay the within-rhapsody Claude preference study on Gilbreth."""
import argparse
import csv
import hashlib
import itertools
import json
import math
import random
import re
import statistics
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ARCHIVE_HASH = "37c61c43a20fbb6839074cf77a25626381d6eb8559b773291997fb40389669fc"
SEED = 20261209
RULES = """Compare the two complete sentences in each pair, as an editor of classical Chinese.
Which sentence has the finer written 音律美 when you consider its cadence, phrasing, sound pattern and how they serve its expression? Read the supplied wording and punctuation. Both sentences in each pair come from the same work. Choose A or B, or T if neither has a discernible advantage. Judge each pair independently. Return only a JSON object mapping each printed ID to "A", "B", or "T". Include every ID exactly once."""


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def dump(p, data):
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")


def char_count(s):
    return sum(unicodedata.category(c).startswith("L") for c in s)


def prepare(run, corpus, ratings):
    if sha(ratings) != ARCHIVE_HASH:
        raise ValueError("Original rating archive changed")
    items = {}
    for sub in ("", "extension", "shared-title"):
        for item in json.loads((corpus / sub / "inputs/corpus.json").read_text()):
            if item["id"] in items:
                raise ValueError("Duplicate corpus ID")
            items[item["id"]] = item
    grade = defaultdict(lambda: defaultdict(dict))
    with ratings.open() as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if row['genre'] == 'fu':
                g = grade[row['item_id']][row['judge']]
                if row['pass'] in g:
                    raise ValueError("Duplicate rating")
                g[row['pass']] = int(row['grade'])
    groups = defaultdict(lambda: defaultdict(list))
    census = Counter()
    for i, ratings_by_judge in grade.items():
        if any(set(ratings_by_judge[j]) != {"1","2","3"} for j in ('gemini','claude')):
            raise ValueError("Missing grade")
        gg = set(ratings_by_judge['gemini'].values())
        cc = set(ratings_by_judge['claude'].values())
        census['fu'] += 1
        census['gemini777'] += gg == {7}
        if cc == {6}:
            census['claude666'] += 1
            if gg in ({6}, {7}):
                groups[items[i]['work_id']][next(iter(gg))].append(i)
    pairs, excluded = [], []
    for work, strata in sorted(groups.items()):
        targets, controls = strata[7], strata[6]
        if not controls:
            excluded.extend(sorted(targets))
            continue
        # First reserve the closest-length pair for each work. For remaining
        # targets, prefer a less-used control before minimizing the length gap.
        def gap(t, c):
            return abs(math.log(char_count(items[t]['text']) / char_count(items[c]['text'])))
        uses = Counter()
        remaining = sorted(targets)
        while remaining:
            t, c = min(itertools.product(remaining, controls),
                       key=lambda tc: (uses[tc[1]], gap(*tc), *tc))
            layer = len(targets) - len(remaining)
            pairs.append(dict(work=work, target=t, control=c, layer=layer,
                              target_text=items[t]['text'], control_text=items[c]['text']))
            uses[c] += 1
            remaining.remove(t)
    (run/'inputs').mkdir()
    (run/'prompts/claude').mkdir(parents=True)
    rng = random.Random(SEED)
    packet_keys, hashes = {}, {}
    for layer in sorted({p['layer'] for p in pairs}):
        subset = [p for p in pairs if p['layer']==layer]
        sides = (['A','B'] * ((len(subset)+1)//2))[:len(subset)]
        rng.shuffle(sides)
        for k in (1,2):
            packet = f'w{layer+1:02d}-p{k}-b01'
            lines = [RULES]
            key = {}
            order = list(zip(subset,sides))
            rng.shuffle(order)
            for pair, side in order:
                if k==2:
                    side = 'B' if side=='A' else 'A'
                label = f'J{rng.getrandbits(32):08X}'
                a, b = pair['target_text'], pair['control_text']
                if side=='B':
                    a,b = b,a
                lines.append(f'{label}\nA  {a}\nB  {b}')
                key[label] = dict(target=pair['target'], side=side)
            path = run/'prompts/claude'/f'{packet}.txt'
            path.write_text('\n\n'.join(lines))
            hashes['claude/'+packet] = sha(path)
            packet_keys[packet] = key
    dump(run/'inputs/key.json', dict(census=census,pairs=pairs,excluded=excluded,packets=packet_keys))
    dump(run/'inputs/packet-seal.json',dict(packet_sha256=hashes,key_sha256=sha(run/'inputs/key.json'),
                                            ratings_sha256=ARCHIVE_HASH))
    print(dict(census), len(pairs), len(excluded), list(packet_keys))


def score_run(run):
    seal = json.loads((run/'inputs/packet-seal.json').read_text())
    if sha(run/'inputs/key.json') != seal['key_sha256']:
        raise ValueError("Key changed")
    key = json.loads((run/'inputs/key.json').read_text())
    evidence = defaultdict(list)
    sources = set()
    for packet, mapping in key['packets'].items():
        path = run/'readers/claude'/f'{packet}.txt'
        meta = json.loads(path.with_suffix('.metadata.json').read_text())
        h = seal['packet_sha256']['claude/'+packet]
        if h != sha(run/'prompts/claude'/f'{packet}.txt') or h != meta['packet_sha256'] or sha(path)!=meta['reply_sha256']:
            raise ValueError("Packet or response seal mismatch")
        session = re.search(r'claude\.ai/chat/[\w-]+',meta['source']).group()
        if session in sources:
            raise ValueError("Session reused")
        sources.add(session)
        def unique(items):
            if len(dict(items)) != len(items):
                raise ValueError("Duplicate reply key")
            return dict(items)
        choices = json.loads(path.read_text(), object_pairs_hook=unique)
        if set(choices)!=set(mapping) or not set(choices.values()) <= {'A','B','T'}:
            raise ValueError("Incomplete response")
        for i,choice in choices.items():
            m = mapping[i]
            evidence[m['target']].append(dict(side=m['side'],choice=choice,packet=packet,
                                             score=0.5 if choice=='T' else int(choice==m['side'])))
    for pair in key['pairs']:
        votes = evidence[pair['target']]
        if {v['side'] for v in votes} != {'A','B'} or len(votes)!=2:
            raise ValueError("Missing reversal")
        pair['votes'] = votes
        pair['score'] = statistics.mean(v['score'] for v in votes)
    def stats(pairs):
        works = defaultdict(list)
        for p in pairs:
            works[p['work']].append(p['score'])
        margins = [statistics.mean(v)-0.5 for v in works.values()]
        # One-sided work-level sign-flip reference, conditional on symmetric
        # work margins. A work and its reverse-order observations stay together.
        observed = sum(margins)
        null = [sum(s*m for s,m in zip(signs,margins))
                for signs in itertools.product((-1,1), repeat=len(margins))]
        return dict(n=len(pairs), work_scores={w:statistics.mean(v) for w,v in works.items()},
                    work_mean=statistics.mean(margins)+0.5,
                    one_sided_p=sum(x >= observed-1e-12 for x in null)/len(null),
                    votes=dict(Counter(v['score'] for p in pairs for v in p['votes'])),
                    side_choices=dict(Counter(v['choice'] for p in pairs for v in p['votes'])),
                    scores=dict(Counter(p['score'] for p in pairs)))
    result = dict(primary=stats([p for p in key['pairs'] if p['layer']==0]),
                  all_pairs=stats(key['pairs']),pairs=key['pairs'],excluded=key['excluded'],
                  census=key['census'],sessions=len(sources))
    dump(run/'result.json',result)
    print(json.dumps({k:result[k] for k in ('primary','all_pairs','sessions')},indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('action', choices=['prepare','score'])
    parser.add_argument('run',type=Path)
    parser.add_argument('--corpus',type=Path)
    parser.add_argument('--ratings',type=Path)
    args = parser.parse_args()
    if args.action=='prepare':
        prepare(args.run,args.corpus,args.ratings)
    else:
        score_run(args.run)
