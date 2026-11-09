"""Command line entry points.

    python -m harness.cli corrupt --cog data.cog --lost uga-no_spe --known heb-no_spe \\
        --apply damage rate=0.3,pattern=contiguous,marked=false --seed 0 --out runs/d30

    python -m harness.cli evaluate --run-dir runs/d30 --pred preds.tsv

    python -m harness.cli baseline --run-dir runs/d30 --method edit --pred-out preds.tsv

`--apply` may be repeated. Axes run in the order given, so `--apply sign_values ... --apply damage ...`
is a pairwise interaction.
"""
from __future__ import annotations

import argparse
import sys
from typing import Dict, List

from . import baselines, evaluate as ev
from .corruption import AXES
from .dataset import read_cog
from .rundir import write_run


def _coerce(v: str):
    if v.lower() in ('true', 'false'):
        return v.lower() == 'true'
    try:
        return float(v)
    except ValueError:
        return v


def parse_apply(axis: str, spec: str) -> Dict:
    if axis not in AXES:
        raise SystemExit(f'Unknown axis {axis!r}. Choose from {sorted(AXES)}.')
    params = {}
    for pair in filter(None, spec.split(',')):
        k, _, v = pair.partition('=')
        params[k] = _coerce(v)
    return params


def cmd_corrupt(args):
    original = read_cog(args.cog, args.lost, args.known)
    ds, stats = original, []
    for axis, spec in args.apply or []:
        ds, st = AXES[axis](ds, seed=args.seed, **parse_apply(axis, spec))
        stats.append(st)
    out = write_run(ds, original, stats, args.out)
    print(f'wrote {out}  kept={len(ds.items)} scored={len(ds.scored)} of {len(original.scored)}')
    for st in stats:
        print('  ', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()})


def cmd_evaluate(args):
    ev.main(['--run-dir', args.run_dir, '--pred', args.pred, '--key', args.key,
             '--denominator', args.denominator] + (['--json'] if args.json else []))


def cmd_baseline(args):
    baselines.run(args.run_dir, args.method, args.pred_out, args.seed, args.top)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    c = sub.add_parser('corrupt')
    c.add_argument('--cog', required=True)
    c.add_argument('--lost', required=True)
    c.add_argument('--known', required=True)
    c.add_argument('--apply', nargs=2, action='append', metavar=('AXIS', 'PARAMS'))
    c.add_argument('--seed', type=int, default=0)
    c.add_argument('--out', required=True)
    c.set_defaults(fn=cmd_corrupt)

    e = sub.add_parser('evaluate')
    e.add_argument('--run-dir', required=True)
    e.add_argument('--pred', required=True)
    e.add_argument('--key', choices=['id', 'form'], default='id')
    e.add_argument('--denominator', choices=['all', 'surviving'], default='all')
    e.add_argument('--json', action='store_true')
    e.set_defaults(fn=cmd_evaluate)

    b = sub.add_parser('baseline')
    b.add_argument('--run-dir', required=True)
    b.add_argument('--method', choices=['random', 'edit'], required=True)
    b.add_argument('--pred-out', required=True)
    b.add_argument('--seed', type=int, default=0)
    b.add_argument('--top', type=int, default=10)
    b.set_defaults(fn=cmd_baseline)

    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == '__main__':
    main()
