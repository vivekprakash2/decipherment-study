#!/usr/bin/env python3
"""Make the noiseless Ugaritic-Hebrew control file: the small file with only its true cognate pairs.

    python3 scripts/make_pairs_only.py [--small data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog] [--out ...small.pairs_only.cog]

The released small file holds 221 cognate pairs plus Ugaritic words and Hebrew words with no partner (a "_" on the other side). This keeps
only the rows with both sides, in the original order, so the Ugaritic and Hebrew words and their gold are exactly those of the small file
and only the unpaired words are gone. It is the Ugaritic counterpart of the Gothic pairs-only files, for comparing noisy and noiseless
settings on the same language pair. Train on it and score on the full file as usual (`corrupt --cog <this file> --score-cog <full file>`).
"""
import argparse
from pathlib import Path

MISSING = '_'
HERE = Path(__file__).resolve().parents[1]


def pairs_only(lines):
    """The header and the rows that have a word on both sides. A row of the released file never has a word on neither side."""
    header, rows = lines[0], [line for line in lines[1:] if line]
    kept = []
    for row in rows:
        lost, known = row.split('\t')
        if lost != MISSING and known != MISSING:
            kept.append(row)
    return header, kept


def main():
    default_dir = HERE / 'data' / 'raw' / 'ugaritic_hebrew'
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--small', type=Path, default=default_dir / 'uga-heb.small.no_spe.cog')
    ap.add_argument('--out', type=Path, default=default_dir / 'uga-heb.small.pairs_only.cog')
    args = ap.parse_args()
    header, kept = pairs_only(args.small.read_text(encoding='utf8').split('\n'))
    args.out.write_text('\n'.join([header] + kept) + '\n', encoding='utf8')
    known = {w for row in kept for w in row.split('\t')[1].split('|')}
    print(f'{args.out}: {len(kept)} pairs, {len({w for row in kept for w in row.split(chr(9))[0].split("|")})} Ugaritic words, {len(known)} Hebrew words')


if __name__ == '__main__':
    main()
