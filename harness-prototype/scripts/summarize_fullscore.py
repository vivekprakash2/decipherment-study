"""Summarize runs/fullscore/clean_seed*/ : mean, standard deviation and the per-seed values, for the full-file scoring check.

    python3 scripts/summarize_fullscore.py runs/fullscore [--published 0.659]

Prints the five-seed A@1, A@10 and MRR on the full file (all scored words and each split), the old-protocol score of the same models
(221 words, 4,103 candidates) next to the earlier reproduction, and the edit-distance reference on the full file.
"""
import argparse
import json
import statistics
from pathlib import Path

METRICS = ('A@1', 'A@10', 'MRR')


def load(run, name):
    p = run / name
    return json.loads(p.read_text()) if p.exists() else None


def cell(values):
    sd = statistics.stdev(values) if len(values) > 1 else float('nan')
    return f'{statistics.mean(values):.3f} (sd {sd:.3f})'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('base')
    ap.add_argument('--published', type=float, default=0.659, help='Luo et al. (2019) top-1 on the small file')
    args = ap.parse_args(argv)
    runs = sorted(Path(args.base).glob('clean_seed*'))
    runs = [r for r in runs if (r / 'result.json').exists()]
    if not runs:
        raise SystemExit(f'no finished runs under {args.base}')
    print(f'{len(runs)} finished seeds: ' + ', '.join(r.name for r in runs))

    def rows(title, jsons, key=None):
        print(f'\n{title}')
        print('| group | scored | pool | A@1 | A@10 | MRR | chance A@10 |')
        print('|---|---|---|---|---|---|---|')
        for group in jsons[0]:
            parts = [j[group] for j in jsons]
            print(f"| {group} | {parts[0]['n_scored']} | {parts[0]['n_pool']} | "
                  + ' | '.join(cell([p[m] for p in parts]) for m in METRICS) + f" | {parts[0]['floor']['A@10']:.4f} |")

    def with_splits(j):
        return {'all': j, **j.get('splits', {})}

    nd = [with_splits(load(r, 'nd_eval.json')) for r in runs]
    rows('NeuroDecipher, trained on the small file, scored on the full file (ranking by the model\'s own likelihood)', nd)
    old = [{'old protocol (small file)': load(r, 'nd_eval_train.json')} for r in runs if load(r, 'nd_eval_train.json')]
    if old:
        rows(f'The same models scored the old way (published {args.published:.3f}; earlier five-seed reproduction 0.642, sd 0.058)', old)
    ed = [with_splits(load(r, 'edit_eval.json')) for r in runs if load(r, 'edit_eval.json')]
    if ed:
        rows('Edit-distance reference on the full file (deterministic)', ed[:1])
    print('\nper seed, all words, A@1: ' + ', '.join(f"{r.name[-1]}={g['all']['A@1']:.3f}" for r, g in zip(runs, nd)))


if __name__ == '__main__':
    main()
