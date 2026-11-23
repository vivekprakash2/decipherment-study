#!/usr/bin/env python3
"""Write result.json for one BK&K MATCHER run and copy its small files into results/bkk/<sweep>/<name>/ (called by slurm/bkk_sweep.sbatch).

    python3 scripts/write_bkk_result.py RUN_DIR DEST_DIR SWEEP NAME VERSION CELL AXIS PARAMS LEVEL SEED SECONDS

result.json follows the NeuroDecipher results (scripts/write_result_json.py) where it can, so results_table-style analysis reads both: version,
cell, axis, params, level, seed, and a "methods" entry, here "bkk_matcher", with A@1, A@10, MRR, the floor and A@1 per split. It adds what is
specific to MATCHER: restarts, the objective, the training matching accuracy (the paper's metric), and bkk_version, a hash of the committed
adapters/bkk_matcher.py ("-edited" if the run used local changes). code_version is the NeuroDecipher code version of the same clone, so both
methods can be checked against the same harness code. result.json is written last, so a folder without it is incomplete. An existing different
result is not overwritten unless --force.
"""
import argparse
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ('manifest.json', 'bkk_eval.json', 'bkk_eval_train.json')


def bkk_version():
    try:
        blob = subprocess.run(['git', 'rev-parse', 'HEAD:./adapters/bkk_matcher.py'], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    except Exception:
        return 'unknown'
    edited = subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'adapters/bkk_matcher.py'], cwd=ROOT, capture_output=True).returncode != 0
    return blob.strip()[:8] + ('-edited' if edited else '')


def build(run, sweep, name, version, cell, axis, params, level, seed, seconds, code_version='unknown', bkk='unknown'):
    run = Path(run)
    manifest = json.loads((run / 'manifest.json').read_text(encoding='utf8'))
    ev = json.loads((run / 'bkk_eval.json').read_text(encoding='utf8'))
    info = json.loads((run / 'bkk_info.json').read_text(encoding='utf8'))
    entry = {k: ev[k] for k in ('n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR')}
    entry['floor_A@10'] = ev['floor']['A@10']
    for split, s in ev.get('splits', {}).items():
        entry[f'A@1_{split}'] = s['A@1']
    if (run / 'bkk_eval_train.json').exists():
        entry['old_protocol_A@1'] = json.loads((run / 'bkk_eval_train.json').read_text(encoding='utf8'))['A@1']
    entry.update(restarts=info['restarts'], best_restart=info.get('best_restart'), objective=info['objective'],
                 train_matching_accuracy=info['train_matching_accuracy'], tau=info['tau'], num_pairs=info['num_pairs'],
                 alphabet_matching=info['alphabet_matching'], objectives=sorted(round(h['objective'], 4) for h in info['history']))
    return {'sweep': sweep, 'name': name, 'dataset': version, 'cell': cell, 'axis': axis, 'params': params, 'level': float(level), 'seed': int(seed),
            'seconds': int(seconds), 'code_version': code_version, 'bkk_version': bkk, 'corruption': manifest.get('axes', []),
            'training_pairs': manifest.get('items_scored'), 'methods': {'bkk_matcher': entry}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('run'); ap.add_argument('dest')
    for a in ('sweep', 'name', 'version', 'cell', 'axis', 'params', 'level', 'seed', 'seconds'):
        ap.add_argument(a)
    ap.add_argument('--force', action='store_true')
    args = ap.parse_args(argv)
    spec = importlib.util.spec_from_file_location('write_result_json', ROOT / 'scripts' / 'write_result_json.py')
    wrj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(wrj)
    result = build(args.run, args.sweep, args.name, args.version, args.cell, args.axis, args.params, args.level, args.seed, args.seconds,
                   wrj.code_version(), bkk_version())
    dest = Path(args.dest)
    text = json.dumps(result, indent=2, ensure_ascii=False) + '\n'
    old = dest / 'result.json'
    if old.exists() and not args.force:
        print(f'{old} already holds a result; not overwritten (--force replaces it)', file=sys.stderr)
        return 1
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    for f in FILES:
        if (Path(args.run) / f).exists():
            shutil.copyfile(Path(args.run) / f, dest / f)
    (dest / 'result.json').write_text(text, encoding='utf8')
    m = result['methods']['bkk_matcher']
    print(f"{args.name}: A@1 {m['A@1']:.3f}, A@10 {m['A@10']:.3f}, training matching {m['train_matching_accuracy']:.3f}, objective {m['objective']:.3f}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
