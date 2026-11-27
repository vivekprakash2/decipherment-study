#!/usr/bin/env python3
"""Write <run>/result.json for a run of the train-small, score-full sweeps, in the format scripts/summarize_sweep.py reads.

    python3 scripts/write_result_json.py RUN DATASET CELL AXIS PARAMS LEVEL SEED SECONDS

Reads <run>/manifest.json and, when present, nd_eval.json (NeuroDecipher scored on the full file), nd_eval_train.json (the same model scored the old
way) and edit_eval.json. Per method it keeps the usual scores on the scored words of the full file; for NeuroDecipher it adds the A@1 of each split
(`A@1_<split>`) and `old_protocol_A@1`. The dataset field is the version (uga_noisy, uga_noiseless, got_noisy, got_noiseless), so summarize_sweep
prints one section per version and axis. Zero-corruption runs use cell "clean" and axis "clean", which summarize_sweep repeats at the top of a section.
"""
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
# What a run's result depends on: the harness, the adapter, the patches, the job scripts and grids, and the pinned third-party commits.
CODE_PATHS = ('harness', 'adapters', 'patches', 'slurm', 'third_party/MANIFEST.tsv')
# Files under CODE_PATHS that the NeuroDecipher and edit-distance sweeps do not execute. The keeper only submits jobs; leaving it out keeps the
# version of 2026-11-22 (a562d3c2), which PR 23 had changed to 2a5f0c7c for the same run code. The BK&K matcher is a separate method, and the
# segmentation front-end (harness/text_wordlist.py and its job script and grid) is a separate sweep, so adding either does not relabel the runs
# that never call them.
NOT_RUN_CODE = ('slurm/team_keeper.sbatch', 'adapters/bkk_matcher.py', 'slurm/bkk_sweep.sbatch', 'slurm/bkk_grid.tsv',
                'harness/text_wordlist.py', 'slurm/segmentation.sbatch', 'slurm/segmentation_grid.tsv')


def code_version() -> str:
    """A hash of the committed content of CODE_PATHS, so it does not change when someone commits results or documents, and it is the same in any
    clone at the same code. "-edited" means the run used local changes to those paths."""
    def git(*args, stdin=None):
        return subprocess.run(['git', *args], cwd=ROOT, input=stdin, capture_output=True, text=True, check=True).stdout

    def tree(path):
        skip = {Path(f).name for f in NOT_RUN_CODE if Path(f).parent == Path(path)}
        if not skip:
            return git('rev-parse', f'HEAD:./{path}').strip()
        entries = [e for e in git('ls-tree', '--full-tree', f'HEAD:./{path}').splitlines() if e.split('\t', 1)[1] not in skip]
        return git('mktree', stdin=''.join(e + '\n' for e in entries)).strip()   # the same tree id as if those files were absent

    try:
        trees = ''.join(tree(p) + '\n' for p in CODE_PATHS)
        version = git('hash-object', '--stdin', stdin=trees).strip()[:8]
    except Exception:
        return 'unknown'
    edited = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', *CODE_PATHS, *[f':(exclude){f}' for f in NOT_RUN_CODE]], cwd=ROOT,
                            capture_output=True).returncode != 0
    return version + ('-edited' if edited else '')


def build(run: Path, dataset, cell, axis, params, level, seed, seconds, gpu='unknown', commit='unknown', version='unknown') -> dict:
    manifest = json.loads((run / 'manifest.json').read_text())
    result = {'dataset': dataset, 'cell': cell, 'axis': axis, 'params': params, 'level': float(level), 'seed': int(seed),
              'seconds': int(seconds), 'gpu': gpu, 'code_commit': commit, 'code_version': version, 'corruption': manifest.get('axes', []),
              'training_pairs': manifest.get('items_scored'), 'methods': {}}
    for method in ('neurodecipher', 'edit_distance'):
        entry = method_entry(run, method)
        if entry is not None:
            result['methods'][method] = entry
    return result


def method_entry(run: Path, method: str):
    """One method's scores from its evaluation file, or None if the run has none."""
    p = run / ('nd_eval.json' if method == 'neurodecipher' else 'edit_eval.json')
    if not p.exists():
        return None
    r = json.loads(p.read_text())
    entry = {k: r[k] for k in ('n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR')}
    entry['floor_A@10'] = r['floor']['A@10']
    for split, s in r.get('splits', {}).items():
        entry[f'A@1_{split}'] = s['A@1']
    if method == 'neurodecipher' and (run / 'nd_eval_train.json').exists():
        entry['old_protocol_A@1'] = json.loads((run / 'nd_eval_train.json').read_text())['A@1']
    if method == 'edit_distance':
        entry['distance'] = 'levenshtein'   # results without this field used Luo's editdistance, where a substitution costs 2 (D46)
    return entry


def main(argv=None):
    run, dataset, cell, axis, params, level, seed, seconds = (argv if argv is not None else sys.argv[1:])
    run = Path(run)

    def git(*args):
        try:
            return subprocess.run(['git', *args], capture_output=True, text=True, check=True).stdout.strip() or 'unknown'
        except Exception:
            return 'unknown'

    try:
        gpu = subprocess.run(['nvidia-smi', '--query-gpu=name', '--format=csv,noheader'], capture_output=True, text=True,
                             check=True).stdout.splitlines()[0]
    except Exception:
        gpu = 'none'
    result = build(run, dataset, cell, axis, params, level, seed, seconds, gpu, git('rev-parse', '--short', 'HEAD'), code_version())
    (run / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: v for k, v in result.items() if k != 'corruption'}))


if __name__ == '__main__':
    main()
