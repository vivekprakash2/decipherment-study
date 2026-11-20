"""Copy the small files of finished runs into results/, the folder that is committed to the repo.

    python3 scripts/collect_results.py --run runs/d27_sweep/uga_noisy_damage_x_seed1 --dest results/d27_sweep   # one run (the job scripts call this)
    python3 scripts/collect_results.py --sweep zero_corruption                                                  # runs/zero_corruption -> results/zero_corruption
    python3 scripts/collect_results.py --all                                                                    # every sweep of the team split (docs/RUNNING.md)
    python3 scripts/collect_results.py --runs runs/pilot_axes --dest results/pilot_axes                         # any two folders

A run writes runs/<sweep>/<run name>/ with checkpoints and predictions (large, not committed). This copies, for each run that has a NeuroDecipher
result, into results/<sweep>/<run name>/:

    result.json          the summary that scripts/summarize_sweep.py and scripts/results_table.py read (written last, so a folder without it is incomplete)
    manifest.json        the corruption applied and the number of training words
    nd_eval.json         NeuroDecipher scored on the full file, with the splits (train_cognate, train_other, unseen)
    nd_eval_train.json   the same model scored the old way (the training words, the training pool)
    edit_eval.json       the edit-distance reference
    words.tsv.gz         one line per scored word: id, split, original form, corrupted form, gold, and the rank of the first gold cognate and the top
                         candidate of NeuroDecipher and of edit distance (rank empty = not in the top 10)

About 10 to 40 KB per run. Every run has its own folder, so two people's results never touch the same file. A folder that already holds a
different result is not overwritten unless --force (FORCE=1 in the job scripts). A result without a NeuroDecipher score (a run with SKIP_NEUROD=1, or
one that stopped early) is skipped and reported.
"""
import argparse
import gzip
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# The sweeps of the team split: runs/<name> -> results/<name>.
SWEEPS = ('fullscore', 'zero_corruption', 'd27_sweep', 'gothic_size', 'relatedness')
SMALL_FILES = ('manifest.json', 'nd_eval.json', 'nd_eval_train.json', 'edit_eval.json')


def load_result(run):
    """The run's result.json with a NeuroDecipher score, or (None, why not)."""
    path = Path(run) / 'result.json'
    if not path.exists():
        return None, 'no result.json'
    try:
        result = json.loads(path.read_text(encoding='utf8'))
    except ValueError:
        return None, 'not valid JSON'
    if 'neurodecipher' not in result.get('methods', {}):
        rebuilt = rebuild_clean_check(Path(run), result)
        if rebuilt is None:
            return None, 'no NeuroDecipher result'
        result = rebuilt
    return result, ''


def rebuild_clean_check(run, result):
    """slurm/fullscore_clean.sbatch wrote only {"seed", "seconds"} before 2026-11-16. Its runs are Ugaritic noisy with no corruption, so the
    full result can be rebuilt from the evaluation files."""
    m = re.fullmatch(r'clean_seed(\d+)', run.name)
    if not m or not (run / 'nd_eval.json').exists():
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location('write_result_json', ROOT / 'scripts' / 'write_result_json.py')
    wrj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrj)
    return wrj.build(run, 'uga_noisy', 'clean', 'clean', 'none', 0, m.group(1), result.get('seconds', 0), 'not recorded', 'not recorded')


def word_lines(run):
    """The lines of words.tsv: every scored word of the run (the words with a gold cognate), with the rank NeuroDecipher and edit distance gave it."""
    from harness.evaluate import rank_of_first_hit
    from harness.rundir import read_items

    run = Path(run)
    scored_dir = run / 'eval' if (run / 'eval' / 'items.tsv').exists() else run   # full-file runs score in eval/
    if not (scored_dir / 'items.tsv').exists():
        return None
    items = read_items(scored_dir)
    splits = {}
    if (scored_dir / 'split.tsv').exists():
        from harness.fullfile import read_splits
        splits = read_splits(scored_dir)

    def preds(name):
        out = {}
        path = run / name
        if path.exists():
            for line in path.read_text(encoding='utf8').splitlines():
                cells = line.split('\t')
                if cells and cells[0]:
                    out[cells[0]] = [c for c in cells[1:] if c]
        return out

    nd, edit = preds('nd_preds.tsv'), preds('edit_preds.tsv')
    lines = ['id\tsplit\tkept\toriginal\tform\tgold\tnd_rank\tnd_top1\tedit_rank\tedit_top1']
    words = [(it, 1) for it in items['kept'] if it.gold] + [(it, 0) for it in items['dropped'] if it.gold]
    for it, kept in sorted(words, key=lambda w: w[0].id):
        cells = [str(it.id), splits.get(it.id, ''), str(kept), it.original, it.form, '|'.join(sorted(it.gold))]
        for ranked in (nd.get(str(it.id), []) if kept else [], edit.get(str(it.id), []) if kept else []):
            rank = rank_of_first_hit(ranked, it.gold)
            cells += ['' if rank is None else str(rank), ranked[0] if ranked else '']
        lines.append('\t'.join(cells))
    return lines


def publish(run, dest, force=False):
    """Copy one run into dest/<run name>/. Returns '' when published (or already there), or why not."""
    run, dest = Path(run), Path(dest)
    result, why = load_result(run)
    if result is None:
        return why
    target = dest / run.name
    text = json.dumps(result, indent=2) + '\n'
    old = target / 'result.json'
    if old.exists() and not force:
        if old.read_text(encoding='utf8') == text:
            return ''
        return f'{old} already holds a different result (someone ran this task too?); not overwritten. FORCE=1 or --force replaces it'
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for name in SMALL_FILES:
        if (run / name).exists():
            shutil.copyfile(run / name, target / name)
    lines = word_lines(run)
    if lines is not None:
        with gzip.GzipFile(target / 'words.tsv.gz', 'wb', mtime=0) as f:   # mtime=0: the same run gives the same bytes
            f.write(('\n'.join(lines) + '\n').encode('utf8'))
    (target / 'result.json').write_text(text, encoding='utf8')   # last, so a folder without result.json is incomplete
    return ''


def collect(runs, dest, force=False):
    runs, dest = Path(runs), Path(dest)
    copied, skipped = [], []
    for path in sorted(runs.glob('*/result.json')):
        why = publish(path.parent, dest, force)
        (skipped.append((path.parent.name, why)) if why else copied.append(path.parent.name))
    return copied, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run', help='one run folder (with --dest)')
    ap.add_argument('--sweep', choices=SWEEPS, help='runs/<sweep> -> results/<sweep>')
    ap.add_argument('--all', action='store_true', help='every sweep of the team split')
    ap.add_argument('--runs', default=str(ROOT / 'runs/pilot_axes'))
    ap.add_argument('--dest', default=str(ROOT / 'results/pilot_axes'))
    ap.add_argument('--force', action='store_true', help='replace a different result that is already in the destination')
    args = ap.parse_args(argv)

    if args.run:
        why = publish(args.run, args.dest, args.force)
        print(f'published {Path(args.run).name} to {args.dest}' if not why else f'not published: {why}', file=sys.stderr if why else sys.stdout)
        return 1 if why else 0
    pairs = [(ROOT / 'runs' / s, ROOT / 'results' / s) for s in (SWEEPS if args.all else [args.sweep] if args.sweep else [])]
    pairs = pairs or [(Path(args.runs), Path(args.dest))]
    status = 0
    for runs, dest in pairs:
        if not runs.is_dir():
            if not args.all:
                sys.exit(f'{runs} does not exist. Run this on the machine where the runs ran, from harness-prototype/.')
            continue
        copied, skipped = collect(runs, dest, args.force)
        print(f'{runs.name}: {len(copied)} results in {dest}')
        for name, why in skipped:
            print(f'  skipped {name}: {why}')
            status = 1 if 'different result' in why else status
    return status


if __name__ == '__main__':
    sys.exit(main())
