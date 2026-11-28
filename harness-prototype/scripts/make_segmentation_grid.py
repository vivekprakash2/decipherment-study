#!/usr/bin/env python3
"""Write slurm/segmentation_grid.tsv: NeuroDecipher on running text with word boundaries removed.

    python3 scripts/make_segmentation_grid.py
    python3 scripts/make_segmentation_grid.py --max-chunk-chars 400   # withhold longer chunks; record the cap in every row

80 runs, seed changing fastest. Tasks 0-24 are Ugaritic running text at every whitespace ratio (keep 100, 75, 50, 25, 0% of
the spaces) and tasks 25-29 are Gothic lemma text fully segmented: the same 30 rows as before, kept so a job already queued
still reads its row. Gothic below 100% spacing is not an all-chunk row; that training list is almost entirely words with no
cognate, and the 100% cell scored at chance. Tasks 30-54 and 55-79 repeat both texts as the gold-chunk versions
(uga_text_gold, got_text_lemma_gold): the job trains only on chunk types that contain a cognate. Task 20 is Ugaritic with no
spaces kept, seed 1. The level that also removes line breaks is not a row. Raising the seed count later does not rebuild
the grid: scripts/segmentation_runs.py --max-seed 5 submits the rows that are already here.
"""
import argparse
from pathlib import Path

COLUMNS = ('task', 'version', 'cell', 'ratio', 'level', 'seed', 'text', 'known_vocab', 'max_chunk_chars')
TEXT = 'data/raw/text'
# Labels stay stable in run names (1.0, not 1). The same string is the cell, the ratio and the level.
RATIOS = (('1.0', 'seg_ratio_1.0'), ('0.75', 'seg_ratio_0.75'), ('0.5', 'seg_ratio_0.5'), ('0.25', 'seg_ratio_0.25'), ('0.0', 'seg_ratio_0.0'))
SEEDS = (1, 2, 3, 4, 5)


def _block(version, text, known, ratios, max_chunk_chars, task):
    out = []
    for ratio, cell in ratios:
        for seed in SEEDS:
            out.append({'task': str(task), 'version': version, 'cell': cell, 'ratio': ratio, 'level': ratio, 'seed': str(seed),
                        'text': f'{TEXT}/{text}', 'known_vocab': f'{TEXT}/{known}', 'max_chunk_chars': str(max_chunk_chars)})
            task += 1
    return out, task


def rows(max_chunk_chars=0):
    """Tasks 0-29 match the grid that was already submitted. The gold-chunk versions follow."""
    out, task = _block('uga_text', 'uga_text.jsonl', 'uga_text.known.txt', RATIOS, max_chunk_chars, 0)
    # Gothic all-chunk is kept only at full segmentation: the reported floor. The lower ratios are not rows.
    more, task = _block('got_text_lemma', 'got_text.lemma.jsonl', 'got_text.lemma.known.txt', RATIOS[:1], max_chunk_chars, task)
    out += more
    for version, text, known in (('uga_text_gold', 'uga_text.jsonl', 'uga_text.known.txt'),
                                 ('got_text_lemma_gold', 'got_text.lemma.jsonl', 'got_text.lemma.known.txt')):
        more, task = _block(version, text, known, RATIOS, max_chunk_chars, task)
        out += more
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
