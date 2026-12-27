"""Verify sealed packets and original blind replies before importing a six-pass panel."""

import argparse
import hashlib
import json
import os
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit

from .seven_reliability import FIELDS, JUDGES, read_items


PACKET = re.compile(r'(gemini|claude)/w(\d{2})-p([1-3])-b(\d{2})')
FENCE = re.compile(r'```(?:text|plaintext|tsv|markdown|csv)?', re.I)


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()


def install(path, data):
    """Atomically install or validate identical bytes on reimport."""
    with NamedTemporaryFile(dir=path.parent) as tmp:
        tmp.write(data)
        tmp.flush()
        try:
            os.link(tmp.name, path)
        except FileExistsError:
            require(path.read_bytes() == data, f'Existing {path.name} conflicts with this run')


def source_identity(value, judge):
    require(isinstance(value, str) and value.strip(), 'Missing chat identity')
    parts = value.split()
    token = parts[0]
    if token == 'fresh-chat':
        require(len(parts) >= 3 and re.fullmatch(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z', parts[1]),
                'Temporary chat needs an observed UTC time and a fresh-session description')
        instant = datetime.fromisoformat(parts[1][:-1] + '+00:00')
        return 'observed-session/' + instant.isoformat()
    if token.startswith('https://'):
        url = urlsplit(token)
        domains = {'gemini': {'aistudio.google.com', 'gemini.google.com'}, 'claude': {'claude.ai'}}
        require(url.hostname in domains[judge] and not url.username and not url.password,
                'Unexpected source domain or credentials')
        path = url.path.rstrip('/').split('/')
        require(len(path) >= 3 and path[-2] in ('chat', 'app', 'prompts'), 'Expected a provider chat URL')
        token = path[-1]
    require(re.fullmatch(r'[A-Za-z0-9_-]{6,}', token) and token.lower() not in ('new_chat', 'newchat', 'unknown'),
            'Missing unique provider chat ID')
    return 'provider-chat/' + token


def strip_markup(value):
    value = value.strip()
    for marker in ('**', '__', '`'):
        if value.startswith(marker) and value.endswith(marker):
            return value[len(marker):-len(marker)].strip()
    return value


def parse_reply(blob, expected_ids):
    lines = [line.strip() for line in blob.decode('utf-8-sig').splitlines() if line.strip()]
    if lines and FENCE.fullmatch(lines[0]):
        require(len(lines) >= 2 and lines[-1] == '```', 'Unclosed reply fence')
        lines = lines[1:-1]
    grades = {}
    seen_header = False
    for line_number, line in enumerate(lines, 1):
        fields = [strip_markup(v) for v in re.split(r'\s*(?:[|｜,:：]|\\t)\s*|\s+',
                                                   line.strip('|｜').strip())]
        if line_number == 1 and len(fields) == 2 and fields[0].lower() in ('id', 'blind_id', '编号', '編號'):
            require(fields[1].lower() in ('grade', 'score', 'rating', '分数', '分數', '评分', '評分'),
                    'Malformed grade header')
            seen_header = True
            continue
        if seen_header and line_number == 2 and re.fullmatch(r'\|?\s*:?-{3,}:?\s*\|\s*:?-{3,}:?\s*\|?', line):
            continue
        require(len(fields) == 2, f'Expected an ID and one integer on reply line {line_number}')
        uid, grade = fields
        require(uid in expected_ids and uid not in grades and grade in tuple('1234567'),
                f'Unexpected, duplicate, or invalid row on reply line {line_number}: {line[:55]}')
        grades[uid] = int(grade)
    require(set(grades) == set(expected_ids), 'Reply does not cover all expected blind IDs')
    return grades


def load_roster(run, through):
    inputs = run / 'inputs'
    raw = {name: (inputs / name).read_bytes() for name in ('packet-seal.json', 'packet-key.json', 'corpus.json')}
    seal, keys, corpus = (json.loads(v) for v in raw.values())
    hashes = {name: sha(data) for name, data in raw.items()}
    bound = seal['input_sha256']
    require({'inputs/packet-key.json', 'inputs/corpus.json'} <= bound.keys(), 'Missing source or key binding')
    for relative, expected in bound.items():
        path = (run / relative).resolve()
        require(run.resolve() in path.parents, 'Invalid frozen input path')
        require(sha(path.read_bytes()) == expected, f'Changed frozen input: {relative}')
    packets = seal['packet_sha256']
    require(keys and set(packets) == set(keys), 'Incomplete frozen packet map')
    items = {r['id']: r for r in corpus}
    require(len(items) == len(corpus) and all(items), 'Duplicate or missing corpus ID')
    cells = defaultdict(set)
    selected = []
    for name in sorted(keys):
        match = PACKET.fullmatch(name)
        require(match is not None, f'Invalid sealed packet key: {name}')
        judge, wave, p, batch = match.groups()
        w, b = int(wave), int(batch)
        require(w >= 1 and b >= 1, 'Wave and batch numbers start at one')
        entries = keys[name]
        blind_ids = [x['blind_id'] for x in entries]
        source_ids = {x['item_id'] for x in entries}
        require(entries and len(entries) == len(set(blind_ids)) == len(source_ids), f'Duplicate packet item in {name}')
        require(all(isinstance(uid, str) and uid and not re.search(r'\s', uid) for uid in blind_ids),
                f'Invalid blind ID in {name}')
        cell = cells[w, judge, int(p)]
        require(source_ids <= items.keys() and not cell.intersection(source_ids), f'Unknown or repeated source ID in {name}')
        cell.update(source_ids)
        if w <= through:
            selected.append((name, judge, int(p), entries))
    waves = sorted({w for w, _, _ in cells})
    require(waves == list(range(1, waves[-1]+1)) and through in waves, 'Empty, missing or nonexistent wave')
    enrolled = set()
    all_items = set()
    for w in waves:
        ids = cells[w, JUDGES[0], 1]
        require(ids and all(cells[w, judge, p] == ids for judge in JUDGES for p in (1, 2, 3)),
                f'Six pass rosters differ in wave {w}')
        require(not all_items.intersection(ids), 'Repeated enrollment across waves')
        all_items.update(ids)
        if 'waves' in seal:
            declaration = seal['waves'][str(w)]
            require(len(ids) == declaration['n'] and
                    {items[i]['period_pair'] for i in ids} == set(declaration['period_pairs']),
                    f'Incorrect frozen wave size or membership in wave {w}')
        if w <= through:
            enrolled.update(ids)
    require(all_items == set(items), 'Sealed packet rosters do not cover the complete corpus')
    return selected, items, enrolled, packets, hashes


def verify_prompt(prompt, entries, items):
    blocks = []
    for entry in entries:
        r = items[entry['item_id']]
        blocks.append('\n'.join((entry['blind_id'], 'Before: ' + ''.join(r['before']),
                                 'Target: ' + r['text'], 'After: ' + ''.join(r['after']))))
    require(prompt.endswith(('\n\n' + '\n\n'.join(blocks) + '\n').encode()),
            'Sealed blind IDs, target text or context differ from original prompt')


def collect(run, through):
    packets, items, enrolled, frozen, hashes = load_roster(run, through)
    origins, records, provenance = set(), {}, {}
    for packet, judge, p, entries in packets:
        prompt = (run / 'prompts' / (packet + '.txt')).read_bytes()
        payload = (run / 'readers' / (packet + '.txt')).read_bytes()
        meta = (run / 'readers' / (packet + '.metadata.json')).read_bytes()
        rec = json.loads(meta)
        require(frozen[packet] == sha(prompt) == rec['packet_sha256'], f'Changed prompt or receipt for {packet}')
        require(sha(payload) == rec['reply_sha256'], f'Reply digest mismatch for {packet}')
        verify_prompt(prompt, entries, items)
        identity = source_identity(rec['source'], judge)
        require((judge, identity) not in origins, f'Reused provider chat in {packet}')
        origins.add((judge, identity))
        mapping = {r['blind_id']: r['item_id'] for r in entries}
        grades = parse_reply(payload, mapping)
        for blind, n in grades.items():
            key = mapping[blind], judge, p
            require(key not in records, f'Duplicate canonical judgment for {key}')
            records[key] = n
        provenance[packet] = dict(source_identity=identity, packet_sha256=sha(prompt), reply_sha256=sha(payload),
                                  metadata_sha256=sha(meta), n=len(grades),
                                  source_row_order_matches_packet=list(grades) == list(mapping))
    require(len(records) == 6 * len(enrolled), 'Wrong number of complete ratings')
    return items, records, dict(through_wave=through, enrolled_items=len(enrolled), rows=len(records),
                                frozen_inputs_sha256=hashes, receipts=provenance)


def verify_rows(path, records, items):
    """Independently decode the exported wide panel and compare each cell with its keyed original."""
    panel = read_items(path)
    require(len(panel) * 6 == len(records), 'Unexpected number of canonical items')
    for item in panel:
        original = items[item.item_id]
        require((item.work_id, item.author, item.genre) == tuple(original[k] for k in ('work_id', 'author', 'genre')),
                'Canonical item metadata differs from corpus')
        for j, judge in enumerate(JUDGES):
            for p, grade in enumerate(item.grades[j], 1):
                require(records[item.item_id, judge, p] == grade, 'Canonical grade differs from original provider response')


def import_run(run, through, verify_only=False):
    items, records, receipt = collect(run, through)
    out = run / 'results' / f'w{through:02d}'
    table, log = out / 'ratings.tsv', out / 'rating-receipts.json'
    if not verify_only:
        lines = ['\t'.join(FIELDS)]
        for (uid, judge, p), grade in sorted(records.items()):
            r = items[uid]
            parts = [uid, r['work_id'], r['author'], r['genre'], judge, str(p), str(grade)]
            require(all(isinstance(v, str) and v == v.strip() and v and not re.search(r'[\r\n\t]', v) for v in parts),
                    'Unsafe or empty TSV field')
            lines.append('\t'.join(parts))
        out.mkdir(parents=True, exist_ok=True)
        install(table, ('\n'.join(lines) + '\n').encode())
    verify_rows(table, records, items)
    receipt['canonical_ratings_sha256'] = sha(table.read_bytes())
    if verify_only:
        require(json.loads(log.read_bytes()) == receipt, 'Receipt differs from original submissions')
    else:
        install(log, json_bytes(receipt))
    return receipt


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run', type=Path)
    parser.add_argument('--through-wave', type=int, required=True)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    result = import_run(args.run, args.through_wave, args.verify_only)
    print(f"Verified {result['rows']} judgments for {result['enrolled_items']} sentences against {len(result['receipts'])} provider receipts")
