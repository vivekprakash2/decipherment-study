"""Summarize runs/gothic_size/<version>_<method>_<level>_seed<N>/ (slurm/gothic_size.sbatch): the Gothic size sweep.

    python3 scripts/summarize_gothic_size.py runs/gothic_size [--zero runs/zero_corruption]

One table per noise version and thinning method (word list, corpus text), one row per level, with the training pairs left, the number of seeds
and A@1, A@10 and MRR on the 866 scored words as "mean +- half-width of the 95% interval (sd)", plus A@1 on the words the model never saw in
training. With --zero, the zero-corruption runs of the same version (got_noisy, got_noiseless) are the 100% row. Ends with the edit-distance
reference, which does not depend on the training file.
"""
import argparse
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from summarize_sweep import t_critical  # noqa: E402

LEVELS = (1.0, 0.5, 0.25, 0.1, 0.05)
METHODS = (('list', 'thin the word list'), ('text', 'thin the corpus text'))


def load(run, name):
    p = run / name
    return json.loads(p.read_text()) if p.exists() else None


def cell(values):
    if not values:
        return 'n/a'
    if len(values) == 1:
        return f'{values[0]:.3f}'
    sd = statistics.stdev(values)
    return f'{statistics.mean(values):.3f} +- {t_critical(len(values) - 1) * sd / len(values) ** 0.5:.3f} ({sd:.3f})'


def row(level, runs):
    nd = [j for j in (load(r, 'nd_eval.json') for r in runs) if j]
    if not nd:
        return None
    pairs = [m['items_scored'] for m in (load(r, 'manifest.json') for r in runs) if m]
    unseen = [j['splits']['unseen']['A@1'] for j in nd if 'splits' in j]
    return (f"| {level:g} | {statistics.mean(pairs):.0f} | {len(nd)} | " + ' | '.join(cell([j[m] for j in nd]) for m in ('A@1', 'A@10', 'MRR'))
            + f" | {cell(unseen)} |")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('base')
    ap.add_argument('--zero', help='the zero-corruption folder, for the 100% row')
    args = ap.parse_args(argv)
    base = Path(args.base)
    edit = None
    for version in ('noisy', 'noiseless'):
        for method, title in METHODS:
            print(f'\nGothic-Old Norse, {version}, {title}')
            print('| keep | training pairs | seeds | A@1 | A@10 | MRR | A@1 on unseen words |')
            print('|---|---|---|---|---|---|---|')
            for level in LEVELS:
                if level == 1.0:
                    runs = [r for r in sorted(Path(args.zero).glob(f'got_{version}_seed*')) if (r / 'result.json').exists()] if args.zero else []
                else:
                    runs = [r for r in sorted(base.glob(f'{version}_{method}_{level}_seed*')) if (r / 'result.json').exists()]
                    edit = edit or next((load(r, 'edit_eval.json') for r in runs if load(r, 'edit_eval.json')), None)
                line = row(level, runs)
                print(line if line else f'| {level:g} | | 0 | | | | |')
    if edit:
        print(f"\nEdit-distance reference on the full file (deterministic): A@1 {edit['A@1']:.3f}, A@10 {edit['A@10']:.3f}")


if __name__ == '__main__':
    main()
