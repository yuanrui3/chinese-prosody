"""Import original provider text without changing a judgment and independently recount shortlist outcomes."""

import argparse
from collections import Counter
from csv import reader
import os
from pathlib import Path
import re
from statistics import fmean
from tempfile import NamedTemporaryFile

from .quantitative_ending_functions import check, digest, read
from .yu_review_baseline import save_sealed


FAMILIES = ('gemini', 'claude')
QUOTE_WRAPPERS = [('「','」'), ('“','”'), ('『','』'), ('"','"'), ("'","'"), ('`','`')]


def new_bytes(path, data):
    # Install atomically. A rerun can validate a previous import but cannot replace it.
    with NamedTemporaryFile(dir=path.parent) as temp:
        temp.write(data)
        temp.flush()
        try:
            os.link(temp.name, path)
        except FileExistsError:
            check(path.read_bytes() == data, f'Existing {path.name} differs from the original provider reply')


def fields(line):
    if '\t' in line:
        return line.split('\t')
    if '\\t' in line:
        return line.split('\\t')
    if '|' in line or '｜' in line:
        return re.split('[|｜]', line.strip('|｜'))
    return line.split(None, 3)


def markup(value):
    value = value.strip()
    for marker in ('**', '__', '`'):
        if value.startswith(marker) and value.endswith(marker) and len(value) > 2*len(marker):
            return value[len(marker):-len(marker)].strip()
    return value


def parse_batch(path, packet):
    """Only strip field markup or a quote's surrounding quotation marks; retain an exact source substring."""
    parsed = {}
    normalized_rows = []
    for n, raw in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        line = raw.strip()
        if not line or re.fullmatch(r'```(?:text|plaintext|tsv|markdown)?', line, re.I):
            continue
        if re.fullmatch(r'[\s|｜:：-]+', line):
            continue
        parts = [markup(p) for p in fields(line)]
        if len(parts) == 4 and parts[0].lower() in ('id', 'blind_id', '编号', '編號'):
            continue
        check(len(parts) == 4, f'{path.name}:{n}: expected four fields')
        blind, grade, quote, reason = parts
        check(blind in packet and blind not in parsed, f'{path.name}:{n}: wrong or repeated ID {blind}')
        check(grade in tuple('1234567'), f'{path.name}:{n} {blind}: invalid original grade')
        if quote and quote not in packet[blind]:
            for left, right in QUOTE_WRAPPERS:
                if quote.startswith(left) and quote.endswith(right):
                    interior = quote[len(left):-len(right)]
                    if interior and interior in packet[blind]:
                        quote = interior
                        break
        check(quote and quote in packet[blind], f'{path.name}:{n} {blind}: quotation not in marked target')
        check(reason and '\t' not in reason, f'{path.name}:{n} {blind}: invalid original reason')
        parsed[blind] = (blind, grade, quote, reason)
        if raw != '\t'.join(parsed[blind]):
            normalized_rows.append(blind)
    check(list(parsed) == list(packet), f'{path.name}: missing, extra, or out-of-order IDs')
    return parsed, normalized_rows


def raw_rows(run, family):
    packet = read(run/'inputs/reading.json')
    directory = run/'readers'/family
    rows, receipts = {}, {}
    for i in (1, 2):
        batch = packet[(i-1)*32:i*32]
        block = {x['blind_id']:x['text'] for x in batch}
        check(list(block) == [f'B{n:03d}' for n in range(1+(i-1)*32, 1+i*32)], 'Anonymous batch roster changed')
        file = directory / f'provider-batch-{i:02d}.txt'
        original_hash = digest(file)
        parsed, changed = parse_batch(file, block)
        check(digest(file) == original_hash, 'Original provider reply changed while importing')
        receipts[file.name] = {'sha256': original_hash, 'n': len(parsed), 'format_normalized_rows': changed}
        rows.update(parsed)
    return rows, receipts


def import_all(run):
    # Complete all validation before committing either family output.
    raw = {family: raw_rows(run, family) for family in FAMILIES}
    sources = [run/'readers'/f/f'provider-batch-{i:02d}.txt' for f in FAMILIES for i in (1,2)]
    check(len({(p.stat().st_dev, p.stat().st_ino) for p in sources}) == len(sources), 'Reused original submission file')
    receipts = {}
    for family, (rows, originals) in raw.items():
        path = run/'readers'/family/'ratings.tsv'
        new_bytes(path, ''.join('\t'.join(r)+'\n' for r in rows.values()).encode())
        receipts[family] = {'originals': originals, 'ratings_sha256': digest(path)}
    save_sealed(run/'results/provider-import.json', receipts)


def verify(archive, run):
    """Reconstruct choices from the source grade/score arrays and counts from original provider replies."""
    report = read(run/'results/cross-family.json')
    key = read(archive/'inputs/reader-key.json')
    corpus = {r['id']:r for r in read(archive/'inputs/corpus.json') if r['target']}
    nominations = {r['id']:r for r in read(archive/'results/shortlist.json')['predictions']}
    numerical = {r['id']:r['predictions']['current'] for r in read(archive/'results/forecasts.json')['predictions']}
    fixed = read(run/'inputs/frozen-shortlists.json')
    check(len(key) == len(corpus) == 64 and set(key.values()) == corpus.keys() == fixed.keys()
          == nominations.keys() == numerical.keys(), 'Incorrect independent source roster')
    p = {i for i in corpus if nominations[i]['close_score'] == 7}
    q = set()
    for work in {t['work_id'] for t in corpus.values()}:
        ids = {i for i in corpus if corpus[i]['work_id'] == work}
        q.update(sorted(ids, key=lambda i: (-numerical[i], i))[:len(p & ids)])
    check(p == {i for i in fixed if fixed[i]['close']} and q == {i for i in fixed if fixed[i]['equal_size_numerical']},
          'Reconstructed lists disagree with original pre-grading freeze')
    families = {}
    verified = {}
    receipts = read(run/'results/provider-import.json')
    for f in FAMILIES:
        raw, source_hashes = raw_rows(run, f)
        tsv = run/'readers'/f/'ratings.tsv'
        with tsv.open(encoding='utf-8', newline='') as stream:
            check([tuple(x) for x in reader(stream, delimiter='\t', quoting=3)] == list(raw.values()),
                  'Original judgments differ from the canonical TSV')
        check(receipts[f] == {'originals': source_hashes, 'ratings_sha256': digest(tsv)}
              and digest(tsv) == report['hashes'][f], 'Changed original or imported judgments')
        grades = {key[b]:int(raw[b][1]) for b in raw}
        families[f] = grades
        verified[f] = {}
        for g in ('fu', 'prose', 'all'):
            table = report['readers'][f][g]
            ids = {i for i in corpus if g == 'all' or corpus[i]['genre'] == g}
            works = {r['work_id'] for i, r in corpus.items() if i in ids}
            grades_7 = {i for i in ids if grades[i] == 7}
            grades_6 = {i for i in ids if grades[i] == 6}
            lower = ids - grades_7 - grades_6
            check((len(grades_7), len(grades_6), len(lower)) == (table['seven_recall']['reference_n'],
                  table['six_promotion']['reference_n'], table['reference_1_to_5']), 'Incorrect grade denominator')
            for m, called in [('close', p), ('same_capacity', q)]:
                original = table['methods'][m]
                counts = [len(called & bucket) for bucket in (ids, grades_7, grades_6, lower)]
                check(counts == [original[k] for k in ('nominated', 'hits_7', 'promoted_6', 'promoted_1_to_5')],
                      f'{f}/{g}: incorrect raw counts for {m}')
                for name, reference in [('seven_recall', grades_7), ('six_promotion', grades_6)]:
                    parts = [{i for i in reference if corpus[i]['work_id'] == w} for w in works]
                    rates = [len(part & called)/len(part) for part in parts if part]
                    check((fmean(rates) if rates else None) == table[name]['work_equal'][m],
                          f'{f}/{g}: incorrect work-equal {name}')
            cells = table['reference_7_ids']
            check({k:set(v) for k,v in cells.items()} == {'both':grades_7 & p & q, 'close_only':(grades_7 & p)-q,
                  'numerical_only':(grades_7 & q)-p, 'neither':grades_7-p-q}, 'Incorrect caught or missed 7 IDs')
            verified[f][g] = {'n': len(ids), 'reference_7': len(grades_7), 'reference_6': len(grades_6),
                              'close_hits':len(grades_7 & p), 'numerical_hits':len(grades_7 & q),
                              'close_sixes':len(grades_6 & p), 'numerical_sixes':len(grades_6 & q)}
    agreement = {}
    for g in ('fu', 'prose', 'all'):
        ids = {i for i in corpus if g == 'all' or corpus[i]['genre'] == g}
        both = {i for i in ids if families['gemini'][i] == families['claude'][i] == 7}
        t = report['agreement'][g]
        check(set(t['joint_7_ids']) == both and set(t['joint_7s_both_methods_missed']) == both-p-q,
              'Incorrect jointly awarded or jointly missed sevens')
        matrix = Counter(f"{families['gemini'][i]},{families['claude'][i]}" for i in ids)
        diff = [abs(families['gemini'][i]-families['claude'][i]) for i in ids]
        agreement[g] = {'n':len(diff), 'exact':diff.count(0), 'within_one':sum(x<=1 for x in diff),
                        'grade_pairs_gemini_claude':dict(sorted(matrix.items()))}
    save_sealed(run/'results/cross-family-verification.json', {'verified':verified, 'agreement': agreement,
                'report_sha256':digest(run/'results/cross-family.json'), 'import_sha256':digest(run/'results/provider-import.json')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('import','verify'))
    parser.add_argument('archive',type=Path)
    parser.add_argument('run',type=Path)
    args = parser.parse_args()
    check(not args.run.resolve().is_relative_to(args.archive.resolve()), 'Use a new study directory')
    if args.phase == 'import':
        import_all(args.run)
    else:
        verify(args.archive,args.run)
