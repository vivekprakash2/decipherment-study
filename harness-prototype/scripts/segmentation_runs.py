#!/usr/bin/env python3
"""Submit and follow the segmentation runs (slurm/segmentation.sbatch, slurm/segmentation_grid.tsv) on PACE GPU nodes.

    python3 scripts/segmentation_runs.py status                         # seeds 1-3: finished, in the queue, missing
    python3 scripts/segmentation_runs.py submit [--dry-run]             # submit the missing ones, as many as the queue allows
    python3 scripts/segmentation_runs.py submit --gres gpu:v100:1       # when no A40 is free
    python3 scripts/segmentation_runs.py submit --account coc --gres gpu:1 \\
        --constraint 'gpu-a40|gpu-a100|gpu-rtx6000|gpu-v100' --time 03:00:00
    python3 scripts/segmentation_runs.py submit --max-seed 5            # add seeds 4 and 5 once 1-3 look right; the grid is unchanged
    python3 scripts/segmentation_runs.py status --tasks 0-2             # one slice of the grid

A run is finished when results/segmentation/<version>_<cell>_seed<N>/result.json holds a NeuroDecipher score. The queue is read as in
scripts/team_runs.py, and every array task counts towards the 50-job limit of PACE-ICE together with any other jobs of yours. Seeds above
--max-seed (default 3) are left unsubmitted, so the same command with --max-seed 5 is the whole sweep. The job script is also told that
cap, and a run already in results/ is skipped.
"""
import argparse
import importlib.util
import json
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('team_runs', ROOT / 'scripts' / 'team_runs.py')
team = importlib.util.module_from_spec(spec)
spec.loader.exec_module(team)
JOB = 'nd-segmentation'


def grid():
    lines = (ROOT / 'slurm' / 'segmentation_grid.tsv').read_text(encoding='utf8').splitlines()
    header = lines[0].split('\t')
    return [dict(zip(header, line.split('\t'))) for line in lines[1:] if line]


def run_name(row):
    return f"{row['version']}_{row['cell']}_seed{row['seed']}"


def select(rows, max_seed, tasks):
    """The rows this command acts on: seeds up to max_seed, and, if given, only these task ids."""
    out = [r for r in rows if int(r['seed']) <= max_seed]
    if tasks:
        wanted = set(team.array_ids(tasks))
        out = [r for r in out if int(r['task']) in wanted]
    return out


def finished(row):
    path = ROOT / 'results' / 'segmentation' / run_name(row) / 'result.json'
    if not path.exists():
        return False
    try:
        return 'neurodecipher' in json.loads(path.read_text(encoding='utf8')).get('methods', {})
    except ValueError:
        return False


def status(rows, max_seed):
    n_queue, queued = team.queue()
    in_queue = {t for j, t in queued if j == JOB}
    done = [r for r in rows if finished(r)]
    waiting = [r for r in rows if not finished(r) and int(r['task']) in in_queue]
    missing = [r for r in rows if not finished(r) and int(r['task']) not in in_queue]
    print(f'Segmentation (seeds 1-{max_seed}): {len(done)} of {len(rows)} runs finished, {len(waiting)} in the queue, {len(missing)} not submitted')
    for version in dict.fromkeys(r['version'] for r in rows):
        part = [r for r in rows if r['version'] == version]
        print(f'  {version:<16} {sum(finished(r) for r in part):>4} of {len(part)}')
    if n_queue is None:
        print('(squeue is not available here, so runs in the queue are counted as not submitted)')
    return missing, n_queue


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('status', 'submit'))
    ap.add_argument('--max-seed', type=int, default=3, help='submit seeds 1..N (default 3; 5 is the whole grid)')
    ap.add_argument('--tasks', help='only these grid tasks, as a Slurm array (e.g. 0-2 or 20,45)')
    ap.add_argument('--limit', type=int, default=50, help='jobs allowed in the queue at once (default 50 on PACE-ICE)')
    ap.add_argument('--account', help='Slurm account, overriding the cse account in the job script (coc on this login)')
    ap.add_argument('--constraint', help='node features, for example gpu-a40|gpu-a100|gpu-rtx6000|gpu-v100')
    ap.add_argument('--time', help='time limit, overriding the 4 hours in the job script (for example 03:00:00)')
    ap.add_argument('--gres', help='GPU request, overriding gpu:a40:1 (gpu:1 with --constraint, or gpu:v100:1)')
    ap.add_argument('--dry-run', action='store_true', help='print the sbatch command without running it')
    args = ap.parse_args(argv)
    if args.max_seed < 1:
        ap.error('--max-seed must be at least 1')
    rows = select(grid(), args.max_seed, args.tasks)
    missing, n_queue = status(rows, args.max_seed)
    if args.command == 'status':
        return 0
    if n_queue is None and not args.dry_run:
        sys.exit('squeue and sbatch are not available here: run this on a PACE login node, from harness-prototype/')
    room = args.limit - (n_queue or 0)
    if not missing:
        print('nothing to submit')
        return 0
    if room <= 0:
        print(f'the queue is full ({n_queue} of {args.limit} jobs); run this again when some tasks have finished')
        return 0
    batch = missing[:room]
    cmd = ['sbatch', f"--array={team.compress([int(r['task']) for r in batch])}", f'--export=ALL,MAX_SEED={args.max_seed}']
    for flag, value in (('--account', args.account), ('--constraint', args.constraint), ('--gres', args.gres), ('--time', args.time)):
        if value:
            cmd.append(f'{flag}={value}')
    cmd.append('slurm/segmentation.sbatch')
    shown = ' '.join(shlex.quote(part) for part in cmd)
    print(f"{'would run' if args.dry_run else 'running'}: {shown}   ({len(batch)} runs)")
    if not args.dry_run:
        (ROOT / 'runs' / 'slurm').mkdir(parents=True, exist_ok=True)
        subprocess.run(cmd, cwd=ROOT, check=True)
    left = len(missing) - len(batch)
    print(f"{'would submit' if args.dry_run else 'submitted'} {len(batch)} runs" + (f'; {left} more after these finish' if left else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
