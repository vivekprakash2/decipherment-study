"""Audit a pair of NeuroDecipher `.cog` files: format, counts, lengths, duplicates, encoding, and subset overlap.

    python scripts/audit_data.py FULL.cog SMALL.cog [--lost uga-no_spe] [--known heb-no_spe]

Prints a report only. It changes nothing.
"""
import argparse
import statistics
import sys
import unicodedata
from collections import Counter
from pathlib import Path

MISSING = '_'


def load(path):
    raw = Path(path).read_bytes()
    try:
        text = raw.decode('utf-8')
    except UnicodeDecodeError as e:
        sys.exit(f'{path} is not valid UTF-8: {e}')
    lines = text.split('\n')
    if lines and lines[-1] == '':
        lines.pop()
    return text, lines


def quantiles(xs):
    xs = sorted(xs)
    pick = lambda q: xs[min(len(xs) - 1, int(q * len(xs)))]
    return {'min': xs[0], 'p10': pick(.1), 'p25': pick(.25), 'median': statistics.median(xs), 'p75': pick(.75),
            'p90': pick(.9), 'max': xs[-1], 'mean': round(statistics.mean(xs), 2)}


def audit(path, lost_name, known_name):
    text, lines = load(path)
    header = lines[0].split('\t')
    out = {'path': str(path), 'header': header, 'lines': len(lines) - 1}
    li, ki = header.index(lost_name), header.index(known_name)

    bad_cols, stray_ws, empty_cells = [], 0, 0
    rows = []
    for n, line in enumerate(lines[1:], 2):
        cells = line.split('\t')
        if len(cells) != len(header):
            bad_cols.append(n)
            continue
        for c in cells:
            if c == '':
                empty_cells += 1
            if c != c.strip() or ' ' in c:
                stray_ws += 1
        rows.append(cells)
    out.update(rows_with_wrong_column_count=len(bad_cols), empty_cells=empty_cells, cells_with_whitespace=stray_ws)

    both = lost_only = known_only = 0
    lost_tokens, known_tokens = [], []  # Every non-missing word, with repeats across rows.
    multi = Counter()  # Number of known cognates per lost cell.
    lost_pairs = 0
    pairs = set()
    for r in rows:
        lc, kc = r[li], r[ki]
        lw = [] if lc == MISSING else lc.split('|')
        kw = [] if kc == MISSING else kc.split('|')
        lost_tokens += lw
        known_tokens += kw
        if lw and kw:
            both += 1
            multi[len(kw)] += 1
            for a in lw:
                for b in kw:
                    pairs.add((a, b))
        elif lw:
            lost_only += 1
        elif kw:
            known_only += 1
    out.update(rows_both=both, rows_lost_only=lost_only, rows_known_only=known_only,
               lost_tokens=len(lost_tokens), lost_types=len(set(lost_tokens)),
               known_tokens=len(known_tokens), known_types=len(set(known_tokens)),
               distinct_cognate_pairs=len(pairs), known_cognates_per_lost_cell=dict(sorted(multi.items())),
               lost_symbols=''.join(sorted({c for w in lost_tokens for c in w})),
               known_symbols=''.join(sorted({c for w in known_tokens for c in w})))
    out['n_lost_symbols'] = len(out['lost_symbols'])
    out['n_known_symbols'] = len(out['known_symbols'])

    lost_counts = Counter(lost_tokens)
    out['lost_words_appearing_more_than_once'] = sum(1 for v in lost_counts.values() if v > 1)
    known_counts = Counter(known_tokens)
    out['known_words_appearing_more_than_once'] = sum(1 for v in known_counts.values() if v > 1)

    cog_lost = {w for r in rows if r[li] != MISSING and r[ki] != MISSING for w in r[li].split('|')}
    out['lost_len_all_types'] = quantiles([len(w) for w in set(lost_tokens)])
    out['lost_len_cognate_types'] = quantiles([len(w) for w in cog_lost])
    out['cognate_lost_types'] = len(cog_lost)
    for k in (1, 2, 3, 4):
        out[f'cognate_lost_len<={k}'] = sum(1 for w in cog_lost if len(w) <= k)

    nonascii = Counter(c for c in text if ord(c) > 127)
    out['non_ascii_chars'] = {c: (n, unicodedata.name(c, '?')) for c, n in nonascii.items()}
    out['has_bom'] = text.startswith('﻿')
    out['has_crlf'] = '\r' in text
    out['_rows'] = rows
    out['_lines'] = lines[1:]
    out['_li'], out['_ki'] = li, ki
    return out


def show(a):
    print(f"\n=== {a['path']}")
    print(f"header: {a['header']}   data lines: {a['lines']}")
    for k, v in a.items():
        if k.startswith('_') or k in ('path', 'header', 'lines'):
            continue
        print(f'  {k}: {v}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('full')
    ap.add_argument('small')
    ap.add_argument('--lost', default='uga-no_spe')
    ap.add_argument('--known', default='heb-no_spe')
    args = ap.parse_args()
    full, small = audit(args.full, args.lost, args.known), audit(args.small, args.lost, args.known)
    show(full)
    show(small)

    print('\n=== small vs full')
    full_lines = set(full['_lines'])
    in_full = sum(1 for l in small['_lines'] if l in full_lines)
    print(f"  small lines present verbatim in full: {in_full}/{len(small['_lines'])}")
    print(f"  size ratio small/full: {small['lines'] / full['lines']:.3f}")
    for name, a in (('full', full), ('small', small)):
        denom = a['rows_both'] + a['rows_lost_only']
        print(f"  {name}: lost-side rows without a cognate = {a['rows_lost_only']}/{denom} = {a['rows_lost_only'] / denom:.3f}"
              f"   cognate rows share of all rows = {a['rows_both'] / a['lines']:.3f}")
    small_lost = {w for r in small['_rows'] for w in ([] if r[small['_li']] == MISSING else r[small['_li']].split('|'))}
    full_lost = {w for r in full['_rows'] for w in ([] if r[full['_li']] == MISSING else r[full['_li']].split('|'))}
    print(f"  small lost types also in full lost types: {len(small_lost & full_lost)}/{len(small_lost)}")
    # Order check: is the small file a random sample or a contiguous block?
    idx = [i for i, l in enumerate(full['_lines']) if l in set(small['_lines'])]
    if idx:
        print(f"  positions of small rows within full: first={idx[0]} last={idx[-1]} of {len(full['_lines'])}")

    print('\n=== first 20 lines of each file')
    for name, a in (('full', full), ('small', small)):
        print(f'--- {name}')
        for l in a['_lines'][:20]:
            print('  ' + repr(l))


if __name__ == '__main__':
    main()
