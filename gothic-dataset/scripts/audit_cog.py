"""Audit one NeuroDecipher-format `.cog` file: row types, vocabulary sizes, symbols, word lengths, multiple cognates.

    python3 scripts/audit_cog.py out/got-non.lemma.noisy.cog [--lost got --known non] [--provenance out/got-non.lemma.provenance.tsv]

Prints a markdown report. Reads only; changes nothing.
"""
import argparse
import collections
import statistics
from pathlib import Path

MISSING = '_'


def lengths(words):
    xs = sorted(len(w) for w in words)
    return f'min {xs[0]}, median {statistics.median(xs):g}, mean {statistics.mean(xs):.2f}, max {xs[-1]}' if xs else 'none'


def audit(path: Path, lost: str, known: str, provenance: Path = None) -> str:
    lines = path.read_text(encoding='utf8').split('\n')
    header = lines[0].split('\t')
    li, ki = header.index(lost), header.index(known)
    rows = [l.split('\t') for l in lines[1:] if l]
    paired = [r for r in rows if r[li] != MISSING and r[ki] != MISSING]
    lost_only = [r for r in rows if r[ki] == MISSING and r[li] != MISSING]
    known_only = [r for r in rows if r[li] == MISSING and r[ki] != MISSING]
    lost_words = [w for r in rows if r[li] != MISSING for w in r[li].split('|')]
    known_words = [w for r in rows if r[ki] != MISSING for w in r[ki].split('|')]
    lost_types, known_types = set(lost_words), set(known_words)
    paired_lost = {r[li] for r in paired}
    paired_known = {w for r in paired for w in r[ki].split('|')}
    multi = collections.Counter(len(r[ki].split('|')) for r in paired)
    sym_l, sym_k = collections.Counter(c for w in lost_types for c in w), collections.Counter(c for w in known_types for c in w)
    plain = set('abcdefghijklmnopqrstuvwxyz')
    odd_k = {c for c in sym_k if c not in plain}
    odd_words = sum(1 for w in known_types if any(c in odd_k for c in w))
    out = [f'# Audit of {path.name}', '',
           f'- rows: {len(rows)} (pairs {len(paired)}, {lost}-only {len(lost_only)}, {known}-only {len(known_only)})',
           f'- {lost} words: {len(lost_types)} ({len(paired_lost)} paired, {len(paired_lost) / len(lost_types):.1%}); '
           f'{known} words: {len(known_types)} ({len(paired_known)} paired, {len(paired_known) / len(known_types):.1%})',
           f'- word-pair matrix: {len(lost_types) * len(known_types) / 1e6:.2f} million (small Ugaritic file: 3.02 million)',
           f'- symbols: {lost} {len(sym_l)} ({"".join(sorted(sym_l))}); {known} {len(sym_k)}',
           f'- {known} symbols outside a-z: {"".join(sorted(odd_k))}; {odd_words} of {len(known_types)} {known} words contain one '
           f'({odd_words / len(known_types):.1%})',
           f'- word length, {lost}: {lengths(lost_types)}', f'- word length, {known}: {lengths(known_types)}',
           f'- cognates per paired {lost} word: {dict(sorted(multi.items()))}',
           f'- repeated words: {lost} {len(lost_words) - len(lost_types)}, {known} {len(known_words) - len(known_types)}']
    if provenance:
        names = collections.Counter()
        for r in (l.split('\t') for l in provenance.read_text(encoding='utf8').split('\n')[1:] if l):
            names[(r[0], r[2], r[3])] += 1
        out.append('- proper-noun flags (language, role, is_name): ' + ', '.join(f'{k[0]}/{k[1]}/{k[2]}={v}' for k, v in sorted(names.items())))
    return '\n'.join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('cog', type=Path)
    ap.add_argument('--lost', default='got')
    ap.add_argument('--known', default='non')
    ap.add_argument('--provenance', type=Path)
    args = ap.parse_args()
    print(audit(args.cog, args.lost, args.known, args.provenance))


if __name__ == '__main__':
    main()
