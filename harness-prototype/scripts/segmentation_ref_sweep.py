"""Segmentation sweep with the edit-distance span matcher on running text (a reference method, not one of the project's methods).

    python3 scripts/segmentation_ref_sweep.py --text uga_text.jsonl --known uga_text.known.txt --out results/segmentation_ref \\
        [--seeds 1 2 3] [--ratios 1 0.75 0.5 0.25 0] [--max-groups N]
    python3 scripts/segmentation_ref_sweep.py --dataset gothic_text_lemma --text got_text.lemma.jsonl \\
        --known got_text.lemma.known.txt --out results/segmentation_ref

For every level and seed it corrupts the text (harness.text.segment), runs the matcher (harness.text_baselines.run), scores the
predictions with Luo et al.'s rule (harness.evaluate_text) and appends one row to <out>/runs.tsv, which scripts/summarize_sweep.py reads.
Levels follow Luo et al. (2021): the fraction of word boundaries kept is 1 (fully segmented, the zero-corruption case), 0.75, 0.5, 0.25
and 0. The last extra level removes the line breaks as well (all spaces and all line divisions, the proposal's second step).
Install rapidfuzz for speed. --max-groups keeps only the first N groups, for a quick check.
"""
import argparse
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness import evaluate_text, text, text_baselines  # noqa: E402

COLUMNS = ['dataset', 'axis', 'cell', 'rate', 'seed', 'method', 'n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR', 'floor_A@10', 'seconds']


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--text', required=True)
    ap.add_argument('--known', required=True)
    ap.add_argument('--dataset', default='ugaritic_text', help='name recorded in runs.tsv (gothic_text_lemma for the Gothic lemma text)')
    ap.add_argument('--out', required=True)
    ap.add_argument('--seeds', type=int, nargs='+', default=[1, 2, 3])
    ap.add_argument('--ratios', type=float, nargs='+', default=[1.0, 0.75, 0.5, 0.25, 0.0])
    ap.add_argument('--no-joined', action='store_true', help='skip the extra level that also removes line breaks')
    ap.add_argument('--max-groups', type=int, default=0)
    args = ap.parse_args(argv)

    ds = text.read_text_dataset(args.text, args.known)
    if args.max_groups:
        keep, groups = [], []
        for line in ds.lines:
            if line.group not in groups:
                groups.append(line.group)
            if len(groups) <= args.max_groups:
                keep.append(line)
        ds.lines = keep
    levels = [(f'seg_ratio_{r}', r, False) for r in args.ratios]
    if not args.no_joined:
        levels.append(('seg_joined_0.0', 0.0, True))

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    table = out / 'runs.tsv'
    if not table.exists():
        table.write_text('\t'.join(COLUMNS) + '\n', encoding='utf8')
    for cell, ratio, join in levels:
        for seed in args.seeds:
            start = time.time()
            chunks, tokens, stats = text.segment(ds, ratio, join, seed)
            with tempfile.TemporaryDirectory() as tmp:
                run = text.write_text_run(ds, chunks, tokens, stats, Path(tmp) / 'run')
                pred = Path(tmp) / 'pred.tsv'
                text_baselines.run(run, pred)
                res = evaluate_text.evaluate_text(run, pred)
            seconds = int(time.time() - start)
            row = [args.dataset, 'segmentation', cell, ratio, seed, 'edit_span', res['n_scored'], 0, res['n_pool'],
                   f"{res['A@1']:.4f}", f"{res['A@10']:.4f}", f"{res['MRR']:.4f}", f"{res['floor']['A@10']:.5f}", seconds]
            with table.open('a', encoding='utf8') as f:
                f.write('\t'.join(str(x) for x in row) + '\n')
            print(f"{cell} seed {seed}: chunks={stats['chunks']} scored={res['n_scored']} A@1={res['A@1']:.3f} A@10={res['A@10']:.3f} "
                  f"MRR={res['MRR']:.3f} ({seconds}s)", flush=True)


if __name__ == '__main__':
    main()
