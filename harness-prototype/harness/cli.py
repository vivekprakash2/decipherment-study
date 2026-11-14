"""Command line entry points.

    python -m harness.cli corrupt --cog data.cog --lost uga-no_spe --known heb-no_spe \\
        --apply damage rate=0.3,pattern=contiguous,marked=false --seed 0 --out runs/d30

    python -m harness.cli evaluate --run-dir runs/d30 --pred preds.tsv

    python -m harness.cli baseline --run-dir runs/d30 --method edit --pred-out preds.tsv

Segmentation works on running text and has its own commands: `corrupt-text`, `baseline-text` and `evaluate-text`.

`--apply` may be repeated. Axes run in the order given, so `--apply sign_values ... --apply damage ...`
is a pairwise interaction.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Dict, List

from . import baselines, evaluate as ev, evaluate_text as evt, fullfile, text, text_baselines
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
    if args.score_cog:
        return corrupt_full_file(args, original)
    ds, stats = original, []
    for axis, spec in args.apply or []:
        ds, st = AXES[axis](ds, seed=args.seed, **parse_apply(axis, spec))
        stats.append(st)
    out = write_run(ds, original, stats, args.out)
    print(f'wrote {out}  kept={len(ds.items)} scored={len(ds.scored)} of {len(original.scored)}')
    for st in stats:
        print('  ', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()})


def corrupt_full_file(args, small):
    """Train on `--cog`, score on `--score-cog` (see harness/fullfile.py). The evaluation run is `<out>/eval`."""
    full = read_cog(args.score_cog, args.lost, args.known)
    axes = [(axis, parse_apply(axis, spec)) for axis, spec in args.apply or []]
    run = fullfile.build(small, full, axes, args.seed)
    out = write_run(run.train, run.train_original, run.stats, args.out)
    eval_dir = write_run(run.evaluation, run.evaluation_original, run.stats, Path(args.out) / 'eval')
    fullfile.write_splits(run.splits, eval_dir)
    fullfile.note_in_manifest(out, run)
    counts = {s: sum(v == s for v in run.splits.values()) for s in fullfile.SPLITS}
    print(f'wrote {out}  training: kept={len(run.train.items)} scored={len(run.train.scored)} of {len(small.scored)}')
    print(f'wrote {eval_dir}  scoring: scored={len(run.evaluation.scored)} of {len(full.scored)} pool={len(full.known_vocab)} splits={counts}')
    for st in run.stats:
        print('  ', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in st.items()})


def cmd_evaluate(args):
    ev.main(['--run-dir', args.run_dir, '--pred', args.pred, '--key', args.key,
             '--denominator', args.denominator] + (['--json'] if args.json else []) + (['--by-split'] if args.by_split else []))


def cmd_baseline(args):
    baselines.run(args.run_dir, args.method, args.pred_out, args.seed, args.top)


def cmd_corrupt_text(args):
    ds = text.read_text_dataset(args.text, args.known_vocab, args.lost, args.known)
    chunks, tokens, stats = text.segment(ds, args.ratio, args.join_lines, args.seed)
    out = text.write_text_run(ds, chunks, tokens, stats, args.out)
    print(f"wrote {out}  chunks={stats['chunks']} scored_tokens={stats['scored_tokens']} "
          f"realized_ratio={stats['realized_ratio']:.3f} mean_chunk_chars={stats['mean_chunk_chars']:.1f}")


def cmd_baseline_text(args):
    n = text_baselines.run(args.run_dir, args.pred_out, args.min_len, args.max_len, args.top)
    print(f'wrote {args.pred_out} ({n} candidates)')


def cmd_evaluate_text(args):
    evt.main(['--run-dir', args.run_dir, '--pred', args.pred] + (['--json'] if args.json else []))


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
    c.add_argument('--score-cog', default=None, help='full .cog file to score on while training on --cog '
                   '(its words must all be in this file). The scoring run directory is <out>/eval.')
    c.set_defaults(fn=cmd_corrupt)

    e = sub.add_parser('evaluate')
    e.add_argument('--run-dir', required=True)
    e.add_argument('--pred', required=True)
    e.add_argument('--key', choices=['id', 'form'], default='id')
    e.add_argument('--denominator', choices=['all', 'surviving'], default='all')
    e.add_argument('--json', action='store_true')
    e.add_argument('--by-split', action='store_true', help='also score each split in split.tsv (a full-file scoring run directory)')
    e.set_defaults(fn=cmd_evaluate)

    b = sub.add_parser('baseline')
    b.add_argument('--run-dir', required=True)
    b.add_argument('--method', choices=['random', 'edit'], required=True)
    b.add_argument('--pred-out', required=True)
    b.add_argument('--seed', type=int, default=0)
    b.add_argument('--top', type=int, default=10)
    b.set_defaults(fn=cmd_baseline)

    ct = sub.add_parser('corrupt-text', help='segmentation axis on a running-text dataset (see harness/text.py)')
    ct.add_argument('--text', required=True, help='JSONL of lines: group, ref, words, gold')
    ct.add_argument('--known-vocab', required=True, help='one known-language word per line')
    ct.add_argument('--lost', default='lost')
    ct.add_argument('--known', default='known')
    ct.add_argument('--ratio', type=float, required=True, help='fraction of word boundaries kept (1 = fully segmented, 0 = no spaces)')
    ct.add_argument('--join-lines', action='store_true', help='remove line breaks with the same probability as spaces')
    ct.add_argument('--seed', type=int, default=0)
    ct.add_argument('--out', required=True)
    ct.set_defaults(fn=cmd_corrupt_text)

    bt = sub.add_parser('baseline-text', help='edit-distance span matcher for unbroken text')
    bt.add_argument('--run-dir', required=True)
    bt.add_argument('--pred-out', required=True)
    bt.add_argument('--min-len', type=int, default=2)
    bt.add_argument('--max-len', type=int, default=8)
    bt.add_argument('--top', type=int, default=10)
    bt.set_defaults(fn=cmd_baseline_text)

    et = sub.add_parser('evaluate-text', help="score span predictions with Luo et al.'s rule")
    et.add_argument('--run-dir', required=True)
    et.add_argument('--pred', required=True)
    et.add_argument('--json', action='store_true')
    et.set_defaults(fn=cmd_evaluate_text)

    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == '__main__':
    main()
