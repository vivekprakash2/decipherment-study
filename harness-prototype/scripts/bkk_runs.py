#!/usr/bin/env python3
"""Submit and follow the BK&K MATCHER runs (slurm/bkk_sweep.sbatch, slurm/bkk_grid.tsv) on PACE CPU nodes.

    python3 scripts/bkk_runs.py status                           # finished, in the queue, missing, by sweep and version
    python3 scripts/bkk_runs.py submit [--dry-run]               # submit missing runs, as many as the queue allows; run again as tasks finish
    python3 scripts/bkk_runs.py submit --tasks 0-9               # only these grid tasks (e.g. the zero-corruption runs first)

A run is finished when results/bkk/<sweep>/<name>/result.json exists. The queue is read as in scripts/team_runs.py (scontrol with the whole task
list, so a pending array's last task is counted), and every array task counts towards the 50-job limit of PACE-ICE, together with any
NeuroDecipher jobs of yours. Order: the grid order (zero corruption, then the D27 sweep by version, then Gothic size and relatedness).
"""
import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('team_runs', ROOT / 'scripts' / 'team_runs.py')
team = importlib.util.module_from_spec(spec)
spec.loader.exec_module(team)
JOB = 'bkk-sweep'


def grid():
    lines = (ROOT / 'slurm' / 'bkk_grid.tsv').read_text(encoding='utf8').splitlines()
    header = lines[0].split('\t')
    return [dict(zip(header, line.split('\t'))) for line in lines[1:] if line]


def finished(row):
    return (ROOT / 'results' / 'bkk' / row['sweep'] / row['name'] / 'result.json').exists()


def status(rows):
    n_queue, queued = team.queue()
    in_queue = {t for j, t in queued if j == JOB}
    done = [r for r in rows if finished(r)]
    waiting = [r for r in rows if not finished(r) and int(r['task']) in in_queue]
    missing = [r for r in rows if not finished(r) and int(r['task']) not in in_queue]
    print(f'BK&K: {len(done)} of {len(rows)} runs finished, {len(waiting)} in the queue, {len(missing)} not submitted')
    groups = {}
    for r in rows:
        groups.setdefault((r['sweep'], r['version']), []).append(r)
    for (sweep, version), part in groups.items():
        print(f'  {sweep:<16} {version:<14} {sum(finished(r) for r in part):>4} of {len(part)}')
    if n_queue is None:
        print('(squeue is not available here, so runs in the queue are counted as not submitted)')
    return missing, n_queue


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('status', 'submit'))
    ap.add_argument('--tasks', help='only these grid tasks, as a Slurm array (e.g. 0-9 or 0-9,200-210)')
    ap.add_argument('--limit', type=int, default=50, help='jobs allowed in the queue at once (default 50 on PACE-ICE)')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args(argv)
    rows = grid()
    if args.tasks:
        wanted = set(team.array_ids(args.tasks))
        rows = [r for r in rows if int(r['task']) in wanted]
    missing, n_queue = status(rows)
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
    cmd = ['sbatch', f"--array={team.compress([int(r['task']) for r in batch])}", 'slurm/bkk_sweep.sbatch']
    print(f"{'would run' if args.dry_run else 'running'}: {' '.join(cmd)}   ({len(batch)} runs)")
    if not args.dry_run:
        (ROOT / 'runs' / 'slurm').mkdir(parents=True, exist_ok=True)
        subprocess.run(cmd, cwd=ROOT, check=True)
    left = len(missing) - len(batch)
    print(f"{'would submit' if args.dry_run else 'submitted'} {len(batch)} runs" + (f'; {left} more after these finish' if left else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
