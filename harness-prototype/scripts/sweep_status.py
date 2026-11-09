"""Check which tasks of a sweep have a finished result, and print the sbatch command for the ones that are missing.

    python3 scripts/sweep_status.py                      # the 11/11 scope: tasks 9-29 and 42-107 of slurm/pilot_axes_grid.tsv
    python3 scripts/sweep_status.py --seed 2             # only the runs with seed 2 (one person's share)
    python3 scripts/sweep_status.py --tasks 48-71        # any list of tasks; steps are allowed: 9-29:3,42-107:3
    python3 scripts/sweep_status.py --results results/pilot_axes --runs runs/pilot_axes

A task is done when <folder>/<dataset>_<cell>_seed<N>/result.json exists with a NeuroDecipher result, in the committed results folder
or in the local runs folder (the second is where a task writes its result before scripts/collect_results.py copies it). Prints the
count per axis and a `sbatch --array=...` line for the missing tasks.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TASKS = '9-29,42-107'


def parse_tasks(spec):
    """'9-11,15,42-107:3' -> sorted task numbers; 'a-b:c' takes every c-th task, as in a Slurm array."""
    ids = set()
    for part in spec.split(','):
        part = part.strip()
        if not part:
            continue
        span, _, step = part.partition(':')
        lo, _, hi = span.partition('-')
        ids.update(range(int(lo), int(hi or lo) + 1, int(step or 1)))
    return sorted(ids)


def compress(ids):
    """[9, 10, 11, 15] -> '9-11,15'."""
    out, start, prev = [], None, None
    for i in sorted(ids):
        if start is None:
            start = prev = i
        elif i == prev + 1:
            prev = i
        else:
            out.append((start, prev))
            start = prev = i
    if start is not None:
        out.append((start, prev))
    return ','.join(str(a) if a == b else f'{a}-{b}' for a, b in out)


def read_grid(path):
    lines = Path(path).read_text(encoding='utf8').splitlines()
    header = lines[0].split('\t')
    return [dict(zip(header, line.split('\t'))) for line in lines[1:] if line]


def find_result(folders, name):
    """The parsed result.json of a run with a NeuroDecipher score, or None."""
    for folder in folders:
        path = Path(folder) / name / 'result.json'
        if path.exists():
            try:
                result = json.loads(path.read_text(encoding='utf8'))
            except ValueError:
                continue
            if 'neurodecipher' in result.get('methods', {}):
                return result
    return None


def run_name(row):
    return f"{row['dataset']}_{row['cell']}_seed{row['seed']}"


def status(grid_rows, tasks, folders):
    """Returns (done, missing), each a list of grid rows, for the chosen task numbers."""
    wanted = set(tasks)
    done, missing = [], []
    for row in grid_rows:
        if int(row['task']) in wanted:
            (done if find_result(folders, run_name(row)) else missing).append(row)
    return done, missing


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--grid', default=str(ROOT / 'slurm/pilot_axes_grid.tsv'))
    ap.add_argument('--tasks', default=DEFAULT_TASKS, help=f'task numbers, for example 9-29,42-107 (default {DEFAULT_TASKS})')
    ap.add_argument('--seed', help='only the runs with this seed (for example 2), within --tasks')
    ap.add_argument('--results', default=str(ROOT / 'results/pilot_axes'))
    ap.add_argument('--runs', default=str(ROOT / 'runs/pilot_axes'))
    args = ap.parse_args(argv)

    rows = read_grid(args.grid)
    tasks = parse_tasks(args.tasks)
    if args.seed:
        by_task = {int(r['task']): r for r in rows}
        tasks = [t for t in tasks if t in by_task and by_task[t]['seed'] == args.seed]
    unknown = set(tasks) - {int(r['task']) for r in rows}
    if unknown:
        sys.exit(f'tasks not in the grid: {compress(unknown)}')
    done, missing = status(rows, tasks, [args.results, args.runs])

    print(f'{len(done)} of {len(tasks)} tasks finished ({args.tasks}' + (f', seed {args.seed}' if args.seed else '') + ')')
    axes = sorted({r['axis'] for r in rows if int(r['task']) in set(tasks)})
    for axis in axes:
        total = sum(1 for r in rows if int(r['task']) in set(tasks) and r['axis'] == axis)
        have = sum(1 for r in done if r['axis'] == axis)
        print(f'  {axis}: {have} of {total}')
    commits, gpus = {}, {}
    for row in done:
        result = find_result([args.results, args.runs], run_name(row))
        version = result.get('code_version') or result.get('code_commit', 'not recorded')   # content-based when recorded
        commits[version] = commits.get(version, 0) + 1
        gpus[result.get('gpu', 'not recorded')] = gpus.get(result.get('gpu', 'not recorded'), 0) + 1
    if done:
        print('code versions: ' + ', '.join(f'{c} ({n} runs)' for c, n in sorted(commits.items())))
        print('GPUs: ' + ', '.join(f'{g} ({n} runs)' for g, n in sorted(gpus.items())))
        if len(commits) > 1:
            print('warning: results come from more than one code version; everyone should run the same code version (docs/RUNNING.md)')
    if missing:
        print('missing tasks: ' + compress(int(r['task']) for r in missing))
        print('resubmit:  sbatch --array=' + compress(int(r['task']) for r in missing) + ' slurm/pilot_axes.sbatch')
    return 0 if not missing else 1


if __name__ == '__main__':
    sys.exit(main())
