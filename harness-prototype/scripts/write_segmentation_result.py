#!/usr/bin/env python3
"""Write result.json for one segmentation run and copy its small files into results/segmentation/<name>/ (slurm/segmentation.sbatch).

    python3 scripts/write_segmentation_result.py RUN DEST VERSION CELL PARAMS LEVEL SEED SECONDS [--force]
    python3 scripts/write_segmentation_result.py backfill [--results results/segmentation] [--runs runs/segmentation]

result.json follows the NeuroDecipher results (scripts/write_result_json.py) where it can, so scripts/results_table.py reads both.
`methods.neurodecipher` and `methods.edit_distance` hold the headline scores, which are A@1, A@10 and MRR over every gold token under
the chunk-initial rule. Beside those: any_A@1, any_A@10 and any_MRR (the same tokens, credited wherever they sit in the chunk) and
type_A@1, type_A@10 (the word-list score of the chunk types, from harness.cli evaluate). initial_share is the share of gold tokens
that start a chunk, which is the most the headline rule can score. words_changed is the share of gold tokens that no longer stand as a
chunk of their own, the segmentation entry of the x-axis shared with sign values and damage (D44). `backfill` adds words_changed to
results written before it existed, from the run folder each came from; nothing else in result.json changes. segmentation_version is
a hash of the three files a segmentation run executes (harness/text_wordlist.py, slurm/segmentation.sbatch,
slurm/segmentation_grid.tsv), "-edited" when the run used local changes; code_version is the NeuroDecipher code version of the same
clone. result.json is written last, so a folder without it is incomplete. An existing result is not overwritten unless --force.
"""
import argparse
import gzip
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.text_wordlist import run_words_changed, token_table  # noqa: E402

# What a segmentation run executes, and the word-list sweeps do not. Hashed on their own so adding them does not relabel other results.
SEG_CODE = ('harness/text_wordlist.py', 'slurm/segmentation.sbatch', 'slurm/segmentation_grid.tsv')
FILES = ('manifest.json', 'nd_eval.json', 'nd_eval_any.json', 'nd_eval_types.json', 'edit_eval.json', 'edit_eval_any.json', 'edit_eval_types.json')
METHODS = (('neurodecipher', 'nd'), ('edit_distance', 'edit'))


def segmentation_version():
    def git(*args, stdin=None):
        return subprocess.run(['git', *args], cwd=ROOT, input=stdin, capture_output=True, text=True, check=True).stdout

    try:
        blobs = ''.join(git('rev-parse', f'HEAD:./{rel}').strip() + '\n' for rel in SEG_CODE)
        version = git('hash-object', '--stdin', stdin=blobs).strip()[:8]
    except Exception:
        return 'unknown'
    edited = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', *SEG_CODE], cwd=ROOT, capture_output=True).returncode != 0
    return version + ('-edited' if edited else '')


def method_entry(run: Path, prefix: str):
    """Headline (chunk-initial) scores, plus the any-position and chunk-type scores when those files exist."""
    path = run / f'{prefix}_eval.json'
    if not path.exists():
        return None
    initial = json.loads(path.read_text(encoding='utf8'))
    entry = {k: initial[k] for k in ('n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR')}
    entry['floor_A@10'] = initial['floor']['A@10']
    any_path = run / f'{prefix}_eval_any.json'
    if any_path.exists():
        other = json.loads(any_path.read_text(encoding='utf8'))
        entry.update({'any_A@1': other['A@1'], 'any_A@10': other['A@10'], 'any_MRR': other['MRR']})
    types_path = run / f'{prefix}_eval_types.json'
    if types_path.exists():
        types = json.loads(types_path.read_text(encoding='utf8'))
        entry.update({'type_A@1': types['A@1'], 'type_A@10': types['A@10']})
    if prefix == 'edit':
        entry['distance'] = 'levenshtein'
    return entry


def build(run, version, cell, params, level, seed, seconds, gpu='unknown', commit='unknown', code_version='unknown', seg_version='unknown'):
    run = Path(run)
    manifest = json.loads((run / 'manifest.json').read_text(encoding='utf8'))
    methods = {}
    for name, prefix in METHODS:
        entry = method_entry(run, prefix)
        if entry is not None:
            methods[name] = entry
    if 'neurodecipher' not in methods:
        raise SystemExit(f'{run} has no nd_eval.json; nothing to publish')
    return {
        'dataset': version, 'cell': cell, 'axis': 'segmentation', 'params': params, 'level': float(level), 'seed': int(seed),
        'seconds': int(seconds), 'gpu': gpu, 'code_commit': commit, 'code_version': code_version, 'segmentation_version': seg_version,
        'corruption': manifest.get('axes', []), 'training_pairs': manifest.get('items_scored'),
        'initial_share': manifest.get('initial_share'),
        'words_changed': manifest['words_changed'] if 'words_changed' in manifest else run_words_changed(run),
        'realized_ratio': manifest.get('realized_ratio'),
        'chunks': manifest.get('chunks'), 'mean_chunk_chars': manifest.get('mean_chunk_chars'),
        'max_chunk_chars': manifest.get('max_chunk_chars'), 'gold_chunks_only': manifest.get('gold_chunks_only', False),
        'items': manifest.get('items'), 'methods': methods,
    }


def backfill(argv):
    """Add words_changed to every result that lacks it, from runs/segmentation/<name>/. Returns 1 if some could not be filled."""
    ap = argparse.ArgumentParser(prog='write_segmentation_result.py backfill')
    ap.add_argument('--results', default=str(ROOT / 'results' / 'segmentation'))
    ap.add_argument('--runs', default=str(ROOT / 'runs' / 'segmentation'))
    args = ap.parse_args(argv)
    filled, missing = 0, []
    for path in sorted(Path(args.results).glob('*/result.json')):
        result = json.loads(path.read_text(encoding='utf8'))
        if result.get('words_changed') is not None:
            continue
        value = run_words_changed(Path(args.runs) / path.parent.name)
        if value is None:
            missing.append(path.parent.name)
            continue
        result['words_changed'] = value
        path.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
        filled += 1
    print(f'words_changed added to {filled} results')
    for name in missing:
        print(f'  no run folder with chunks.tsv and tokens.tsv for {name}', file=sys.stderr)
    return 1 if missing else 0


def main(argv=None):
    argv = sys.argv[1:] if argv is None else list(argv)
    if argv[:1] == ['backfill']:
        return backfill(argv[1:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('run')
    ap.add_argument('dest')
    for name in ('version', 'cell', 'params', 'level', 'seed', 'seconds'):
        ap.add_argument(name)
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args(argv)

    spec = importlib.util.spec_from_file_location('write_result_json', ROOT / 'scripts' / 'write_result_json.py')
    wrj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrj)

    def git(*a):
        try:
            return subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip() or 'unknown'
        except Exception:
            return 'unknown'

    try:
        gpu = subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'], capture_output=True, text=True,
                             check=True).stdout.splitlines()[0]
    except Exception:
        gpu = 'none'
    result = build(args.run, args.version, args.cell, args.params, args.level, args.seed, args.seconds, gpu,
                   git('rev-parse', '--short', 'HEAD'), wrj.code_version(), segmentation_version())
    dest = Path(args.dest)
    text = json.dumps(result, indent=2, ensure_ascii=False) + '\n'
    old = dest / 'result.json'
    if old.exists() and not args.force:
        print(f'{old} already holds a result; not overwritten (--force replaces it)', file=sys.stderr)
        return 1
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    run = Path(args.run)
    for name in FILES:
        if (run / name).exists():
            shutil.copyfile(run / name, dest / name)
    lines = token_table(run)
    if lines is not None:
        with gzip.GzipFile(dest / 'words.tsv.gz', 'wb', mtime=0) as f:   # mtime=0: the same run gives the same bytes
            f.write(('\n'.join(lines) + '\n').encode('utf8'))
    (dest / 'result.json').write_text(text, encoding='utf8')   # last, so a folder without result.json is incomplete
    nd = result['methods']['neurodecipher']
    print(f"{dest.name}: chunk-initial A@1 {nd['A@1']:.3f}, any-position A@1 {nd.get('any_A@1', float('nan')):.3f}, "
          f"initial_share {result['initial_share']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
