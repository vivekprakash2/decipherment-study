"""Rescore the edit-distance reference of finished runs with Levenshtein distance (D46). NeuroDecipher's scores are not touched.

    python scripts/rescore_edit.py --all                                        # every sweep of the team split (push_results.sh runs this)
    python scripts/rescore_edit.py --sweep zero_corruption                      # runs/zero_corruption
    python scripts/rescore_edit.py --run runs/d27_sweep/uga_noisy_clean_seed1   # one run

Until 2026-11-22 the edit baseline on PACE used the `editdistance` package that NeuroDecipher bundles, and Luo's copy counts a substitution as 2.
A run scored that way has no "distance" field in the edit_distance entry of its result.json. For each such run this reranks the pool
(edit_preds.tsv), rescores it (edit_eval.json), updates result.json and replaces the run's folder in results/<sweep>/. Runs that already have
the field are skipped, so it is safe to run again. A few seconds per run on the CPU; it needs rapidfuzz (envs/requirements.txt).
"""
import argparse
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


collect = _load('collect_results')
wrj = _load('write_result_json')


def needs_rescore(run) -> bool:
    """Read the run's own result.json, not the one collect_results rebuilds: an old stub (fullscore clean_seedN, {"seed", "seconds"}) is rebuilt
    from the old edit_eval.json and would look rescored."""
    try:
        raw = json.loads((Path(run) / 'result.json').read_text(encoding='utf8'))
    except (OSError, ValueError):
        return False
    edit = raw.get('methods', {}).get('edit_distance')
    if edit is None:
        return (Path(run) / 'edit_eval.json').exists()
    return edit.get('distance') != 'levenshtein'


def rescore(run, dest) -> str:
    """Rescore one run and publish it to dest/<run name>/. Returns what happened."""
    run = Path(run)
    result, why = collect.load_result(run)
    if result is None:
        return f'skipped ({why})'
    if not needs_rescore(run):
        return 'already Levenshtein'
    scored = run / 'eval' if (run / 'eval' / 'items.tsv').exists() else run
    cli = [sys.executable, '-m', 'harness.cli']
    subprocess.run(cli + ['baseline', '--run-dir', str(scored), '--method', 'edit', '--pred-out', str(run / 'edit_preds.tsv')], cwd=ROOT, check=True)
    by_split = ['--by-split'] if scored != run else []
    ev = subprocess.run(cli + ['evaluate', '--run-dir', str(scored), '--pred', str(run / 'edit_preds.tsv'), *by_split, '--json'], cwd=ROOT,
                        check=True, capture_output=True, text=True).stdout
    (run / 'edit_eval.json').write_text(ev)
    old = result['methods']['edit_distance']['A@1']
    result['methods']['edit_distance'] = wrj.method_entry(run, 'edit_distance')
    result['edit_rescored'] = wrj.code_version()
    (run / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
    why = collect.publish(run, dest, force=True)
    new = result['methods']['edit_distance']['A@1']
    return f'edit A@1 {old:.3f} -> {new:.3f}' + (f'; not published: {why}' if why else '')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run', help='one run folder; published to results/<its sweep folder name>')
    ap.add_argument('--sweep', choices=collect.SWEEPS)
    ap.add_argument('--all', action='store_true', help='every sweep of the team split')
    args = ap.parse_args(argv)
    if args.run:
        runs = [(Path(args.run), ROOT / 'results' / Path(args.run).resolve().parent.name)]
    else:
        sweeps = collect.SWEEPS if args.all else [args.sweep] if args.sweep else ap.error('give --run, --sweep or --all')
        runs = [(p.parent, ROOT / 'results' / s) for s in sweeps for p in sorted((ROOT / 'runs' / s).glob('*/result.json'))]
    done = 0
    for run, dest in runs:
        what = rescore(run, dest)
        if what.startswith('edit A@1'):
            done += 1
            print(f'{dest.name}/{run.name}: {what}')
    print(f'{done} runs rescored with Levenshtein distance')
    return 0


if __name__ == '__main__':
    sys.exit(main())
