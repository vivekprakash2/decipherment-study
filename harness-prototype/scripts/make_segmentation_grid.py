#!/usr/bin/env python3
"""Write slurm/segmentation_grid.tsv: NeuroDecipher on running text with word boundaries removed.

    python3 scripts/make_segmentation_grid.py
    python3 scripts/make_segmentation_grid.py --max-chunk-chars 400   # withhold longer chunks; record the cap in every row

Two texts (Ugaritic running text, Gothic lemma running text) x Luo et al. (2021)'s whitespace ratios (keep 100, 75, 50, 25,
0% of the spaces) x seeds 1 to 5 = 50 runs. Seed changes fastest, then the ratio, then the text, so tasks 0-24 are Ugaritic
and 25-49 are Gothic. Task 20 is Ugaritic with no spaces kept, seed 1. The level that also removes line breaks is not a row:
chunks there are thousands of characters, and the proposal's rule is that a method which cannot take the input fails at that
severity. Raising the seed count later does not rebuild the grid: scripts/segmentation_runs.py --max-seed 5 submits the rows
that are already here.
"""
import argparse
from pathlib import Path

COLUMNS = ('task', 'version', 'cell', 'ratio', 'level', 'seed', 'text', 'known_vocab', 'max_chunk_chars')
TEXT = 'data/raw/text'
VERSIONS = (
    ('uga_text', 'uga_text.jsonl', 'uga_text.known.txt'),
    ('got_text_lemma', 'got_text.lemma.jsonl', 'got_text.lemma.known.txt'),
)
# Labels stay stable in run names (1.0, not 1). The same string is the cell, the ratio and the level.
RATIOS = (('1.0', 'seg_ratio_1.0'), ('0.75', 'seg_ratio_0.75'), ('0.5', 'seg_ratio_0.5'), ('0.25', 'seg_ratio_0.25'), ('0.0', 'seg_ratio_0.0'))
SEEDS = (1, 2, 3, 4, 5)


def rows(max_chunk_chars=0):
    task = 0
    out = []
    for version, text, known in VERSIONS:
        for ratio, cell in RATIOS:
            for seed in SEEDS:
                out.append({'task': str(task), 'version': version, 'cell': cell, 'ratio': ratio, 'level': ratio, 'seed': str(seed),
                            'text': f'{TEXT}/{text}', 'known_vocab': f'{TEXT}/{known}', 'max_chunk_chars': str(max_chunk_chars)})
                task += 1
    return out


def render(max_chunk_chars=0) -> str:
    grid = rows(max_chunk_chars)
    return '\t'.join(COLUMNS) + '\n' + ''.join('\t'.join(r[c] for c in COLUMNS) + '\n' for r in grid)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--max-chunk-chars', type=int, default=0, help='withhold chunks longer than this (0 = no cap)')
    ap.add_argument('--out', default=None)
    args = ap.parse_args(argv)
    text = render(args.max_chunk_chars)
    out = Path(args.out) if args.out else Path(__file__).resolve().parents[1] / 'slurm' / 'segmentation_grid.tsv'
    out.write_text(text, encoding='utf8')
    n = len(text.splitlines()) - 1
    print(f'wrote {out}: {n} runs (array 0-{n - 1}), max_chunk_chars={args.max_chunk_chars}')


if __name__ == '__main__':
    main()
