"""Summarize runs/zero_corruption/<version>_seed<N>/ (slurm/zero_corruption.sbatch): the zero-corruption starting point of each version.

    python3 scripts/summarize_zero_corruption.py runs/zero_corruption

Prints one table with the mean and standard deviation over the finished seeds of A@1, A@10 and MRR for the versions (NeuroDecipher
ranked by its own likelihood), the chance floor, and the edit-distance reference. For the versions scored on a full file the second table splits
the scores by training status and gives the score of the same models the old way (the training words and pool).
"""
import argparse
import json
import statistics
from pathlib import Path

VERSIONS = (('uga_noisy', 'Ugaritic-Hebrew, noisy'), ('uga_noiseless', 'Ugaritic-Hebrew, noiseless'),
            ('got_noisy', 'Gothic-Old Norse, noisy'), ('got_noiseless', 'Gothic-Old Norse, noiseless'),
            ('got_pairs866', 'Gothic-Old Norse, 866 pairs (reference, scored on its own file)'))
METRICS = ('A@1', 'A@10', 'MRR')


def load(run, name):
    p = run / name
    return json.loads(p.read_text()) if p.exists() else None


def cell(values):
    if not values:
        return 'n/a'
    sd = statistics.stdev(values) if len(values) > 1 else float('nan')
    return f'{statistics.mean(values):.3f} (sd {sd:.3f})' if len(values) > 1 else f'{values[0]:.3f}'


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('base')
    args = ap.parse_args(argv)
    base = Path(args.base)

    print('| version | seeds | scored | candidates | NeuroDecipher A@1 | A@10 | MRR | chance A@10 | edit distance A@1 | A@10 |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    detail = []
    for key, title in VERSIONS:
        runs = [r for r in sorted(base.glob(f'{key}_seed*')) if (r / 'result.json').exists()]
        nd = [j for j in (load(r, 'nd_eval.json') for r in runs) if j]
        ed = [j for j in (load(r, 'edit_eval.json') for r in runs) if j]
        if not nd and not ed:
            print(f'| {title} | 0 | | | | | | | | |')
            continue
        ref = (nd or ed)[0]
        print(f"| {title} | {len(nd)} | {ref['n_scored']} | {ref.get('n_pool', '')} | "
              + ' | '.join(cell([j[m] for j in nd]) for m in METRICS) + f" | {ref['floor']['A@10']:.4f} | "
              + f"{cell([j['A@1'] for j in ed])} | {cell([j['A@10'] for j in ed])} |")
        if nd and 'splits' in nd[0]:
            detail.append((title, nd, [j for j in (load(r, 'nd_eval_train.json') for r in runs) if j]))
    for title, nd, old in detail:
        print(f'\n{title}: by training status (full-file scoring)')
        print('| group | scored | A@1 | A@10 | MRR |')
        print('|---|---|---|---|---|')
        groups = ['all'] + list(nd[0].get('splits', {}))
        for g in groups:
            parts = [j if g == 'all' else j['splits'][g] for j in nd]
            print(f"| {g} | {parts[0]['n_scored']} | " + ' | '.join(cell([p[m] for p in parts]) for m in METRICS) + ' |')
        if old:
            print(f"| old protocol (training words and pool) | {old[0]['n_scored']} | "
                  + ' | '.join(cell([p[m] for p in old]) for m in METRICS) + ' |')


if __name__ == '__main__':
    main()
