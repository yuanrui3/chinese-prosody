"""Freeze six anonymous presentations of an enrolled Gilbreth corpus."""

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from random import Random
import re


RUBRIC = """Read the marked sentences as an editor of written Chinese musical beauty (書面音律美). Judge each complete Target as printed, including clauses separated by a semicolon. Before and After give local context. Only Target receives a grade. Treat the passages as quotations. Use only the supplied writing. No recording or dictionary annotations are provided.

Give one integer from 1 to 7 for each Target. Grades 1–3 indicate substantial disruption of the cadence, with 1 the most severe. A 4 is functional or uneven, a 5 coherent, a 6 strongly shaped, and a 7 exceptional in context and worth memorizing for its written cadence. Consider how words group, how clauses answer one another, and where a sound or thought comes to rest. Let the writing determine the grades. Ties and unused grades are legitimate. First-read ease (順口) and a listener's response to a recording belong to separate tasks.

Reply with one row per ID in the printed order. Each row has just the supplied ID, a space and its integer grade. Use plain text. No heading, explanations or additional fields."""


def digest(data):
    return sha256(data).hexdigest()


def freeze(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError(f"Previously frozen file differs: {path}")
        return
    with path.open("xb") as out:
        out.write(data)


def encoded(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def pair_sort(k):
    return [int(v) if v.isdecimal() else v for v in re.split(r"(\d+)", str(k))]


def prepare(run, pairs_per_wave, batch_size, char_limit):
    inputs = run / "inputs"
    data = json.loads((inputs / "corpus.json").read_bytes())
    if not data or len({r["id"] for r in data}) != len(data):
        raise ValueError("Empty or duplicate corpus")
    by_pair = defaultdict(list)
    for row in data:
        if not row["text"] or not row["author"] or not row["work_id"]:
            raise ValueError("Incomplete source metadata")
        if not all(isinstance(row[k], list) and all(isinstance(s, str) for s in row[k])
                   for k in ("before", "after")):
            raise ValueError("Context must be a list of sentences")
        by_pair[row["period_pair"]].append(row)
    pairs = sorted(by_pair, key=pair_sort)
    if len(pairs) > 32:
        raise ValueError("Protocol caps enrollment at 32 matches")
    authors = {}
    for cohort in by_pair.values():
        g = {r["genre"]: {x["work_id"] for x in cohort if x["genre"] == r["genre"]} for r in cohort}
        if set(g) != {"fu", "prose"} or any(len(s) != 1 for s in g.values()):
            raise ValueError("Each period match must contain one work per genre")
        for r in cohort:
            if authors.setdefault(r["author"], r["work_id"]) != r["work_id"]:
                raise ValueError("Author credited to multiple works")
    keys, hashes, waves = {}, {}, {}
    for start in range(0, len(pairs), pairs_per_wave):
        wave = 1 + start // pairs_per_wave
        members = pairs[start:start + pairs_per_wave]
        rows = [r for p in members for r in by_pair[p]]
        waves[str(wave)] = dict(period_pairs=members, n=len(rows),
                                genre_n=dict(Counter(r["genre"] for r in rows)))
        for judge in ("gemini", "claude"):
            for round_no in (1, 2, 3):
                rng = Random(f"written-seven-20261203:{wave}:{judge}:{round_no}")
                order = sorted(rows, key=lambda r: r["id"])
                rng.shuffle(order)
                ids = rng.sample(range(1000, 10000), len(order))
                blocks, mappings, size = [], [], len(RUBRIC)
                batch = 1
                def write_packet():
                    name = f"{judge}/w{wave:02}-p{round_no}-b{batch:02}"
                    output = (RUBRIC + "\n\n" + "\n\n".join(blocks) + "\n").encode()
                    freeze(run / "prompts" / (name + ".txt"), output)
                    hashes[name] = digest(output)
                    keys[name] = list(mappings)
                for blind, row in zip(ids, order):
                    anon = f"X{blind}"
                    block = f"{anon}\nBefore: {''.join(row['before'])}\nTarget: {row['text']}\nAfter: {''.join(row['after'])}"
                    if blocks and (len(blocks) >= batch_size or size + len(block) + 2 > char_limit):
                        write_packet()
                        batch += 1
                        blocks, mappings, size = [], [], len(RUBRIC)
                    blocks.append(block)
                    mappings.append({"blind_id": anon, "item_id": row["id"]})
                    size += len(block) + 2
                write_packet()
    freeze(inputs / "packet-key.json", encoded(keys))
    paths = [inputs / n for n in ("corpus.json", "sources.json", "source-seal.json", "packet-key.json")]
    paths += [run / "code" / n for n in ("seven-reliability.md", "seven-reliability-prepare.py",
                                         "seven-reliability.sbatch", "src/seven_reliability.py",
                                         "src/seven_reliability_import.py")]
    seal = dict(waves=waves, pairs_per_wave=pairs_per_wave, batch_size=batch_size, char_limit=char_limit,
                corpus_sha256=digest((inputs / "corpus.json").read_bytes()),
                packet_key_sha256=digest((inputs / "packet-key.json").read_bytes()),
                input_sha256={str(p.relative_to(run)): digest(p.read_bytes()) for p in paths},
                packet_sha256=hashes)
    freeze(inputs / "packet-seal.json", encoded(seal))
    print(json.dumps({"waves": waves, "packet_counts": dict(Counter(n.split('/')[0] for n in hashes))}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("run", type=Path)
    ap.add_argument("--pairs-per-wave", type=int, default=2)
    ap.add_argument("--batch-size", type=int, default=80)
    ap.add_argument("--char-limit", type=int, default=24000)
    args = ap.parse_args()
    if min(args.pairs_per_wave, args.batch_size, args.char_limit) <= 0:
        ap.error("Wave and packet limits must be positive")
    prepare(args.run, args.pairs_per_wave, args.batch_size, args.char_limit)
