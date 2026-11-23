"""Split the remaining runs among the four of us, check each share, and submit it to Slurm a queue's worth at a time.

    python3 scripts/team_runs.py plan                          # who runs what: runs and estimated GPU-hours per person and sweep
    python3 scripts/team_runs.py status --person vivek         # your share: finished, in the queue, missing
    python3 scripts/team_runs.py submit --person vivek         # submit your next missing runs, as many as the queue allows
    python3 scripts/team_runs.py submit --person vivek --dry-run --gres gpu:v100:1
    python3 scripts/team_runs.py left --person vivek           # the number of your runs not in results/ yet (slurm/team_keeper.sbatch uses it)

The split covers the three sweeps that are left: slurm/d27_sweep_grid.tsv (700 rows), slurm/gothic_size_grid.tsv (80) and
slurm/relatedness_grid.tsv (40), less the deferred Gothic noisy rows (DEFERRED below: 225 rows, D43), so 595 runs. Each person runs one seed of every
cell (seed 1 Ting-Ya, 2 Vivek, 3 Colin, 4 Soham), and the seed-5 runs of each version are dealt out in turn, so every share is 148 or 149 runs with the
same mix of versions. Why by seed: a difference between people's GPUs lands on every cell alike, and if a share is late every curve still has the
other seeds (docs/RUNNING.md, section 11). `--include-deferred` brings the Gothic noisy rows back (225 runs, about 82 GPU-hours), split the same way;
the grids and run names do not change, so they can be added later without touching what is done.

Order within a share: your own seed before seed 5; within that, Ugaritic noisy, Ugaritic noiseless, Gothic noiseless (and Gothic noisy last, when
included).

A run is finished when results/<sweep>/<run name>/result.json exists (the job script writes it there at the end) or runs/<sweep>/<run name>/result.json
does (then `python3 scripts/collect_results.py --all` copies it). `submit` skips finished runs and runs already in your queue, and fills the queue up to
--limit jobs (PACE-ICE allows 50 queued or running at once, and each array task counts). Run it again when tasks have finished, until `status` says
nothing is missing. Then commit results/ (docs/RUNNING.md, section 11).
"""
import argparse
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PEOPLE = ('tingya', 'vivek', 'colin', 'soham')   # seed 1, 2, 3, 4; seed 5 dealt out in this order
NAMES = {'tingya': 'Ting-Ya', 'vivek': 'Vivek', 'colin': 'Colin', 'soham': 'Soham'}

# Minutes per run, from the zero-corruption runs of 2026-11-16 (5 seeds each, A40 and V100, scoring and the edit-distance reference included).
# Corrupted and thinned runs train on as many or fewer words, so these are upper estimates.
MINUTES = {'uga_noisy': 22, 'uga_noiseless': 9, 'got_noisy': 22, 'got_noiseless': 3}
VERSION_ORDER = ('uga_noisy', 'uga_noiseless', 'got_noiseless', 'got_noisy')
# Gothic noisy is below the edit-distance reference already at zero corruption (D41: A@1 0.075 against 0.132), so its curves would start at the
# floor; deferred on 2026-11-16 (D43) until there is time left over.
DEFERRED = ('got_noisy',)

SWEEPS = {
    'd27_sweep': {'script': 'slurm/d27_sweep.sbatch', 'grid': 'slurm/d27_sweep_grid.tsv', 'job': 'nd-d27-sweep',
                  'name': lambda r: f"{r['version']}_{r['cell']}_seed{r['seed']}", 'version': lambda r: r['version']},
    'gothic_size': {'script': 'slurm/gothic_size.sbatch', 'grid': 'slurm/gothic_size_grid.tsv', 'job': 'nd-gothic-size',
                    'name': lambda r: f"{r['version']}_{r['method']}_{r['level']}_seed{r['seed']}", 'version': lambda r: f"got_{r['version']}"},
    'relatedness': {'script': 'slurm/relatedness.sbatch', 'grid': 'slurm/relatedness_grid.tsv', 'job': 'nd-relatedness',
                    'name': lambda r: f"rel_{r['version']}_known_{r['known']}_seed{r['seed']}", 'version': lambda r: f"got_{r['version']}"},
}


def read_grid(path):
    lines = (ROOT / path).read_text(encoding='utf8').splitlines()
    header = lines[0].split('\t')
    return [dict(zip(header, line.split('\t'))) for line in lines[1:] if line]


def compress(ids):
    """[2, 7, 12, 17, 30, 31] -> '2-17:5,30-31', a Slurm array (runs with a constant step of three or more become a-b:step)."""
    ids, out, i = sorted(set(ids)), [], 0
    while i < len(ids):
        j = i + 1
        if j < len(ids):
            step = ids[j] - ids[i]
            while j + 1 < len(ids) and ids[j + 1] - ids[j] == step:
                j += 1
            if j - i >= 2 or step == 1:
                out.append(f'{ids[i]}-{ids[j]}' + (f':{step}' if step > 1 else ''))
                i = j + 1
                continue
        out.append(str(ids[i]))
        i += 1
    return ','.join(out)


def all_runs(include_deferred=False):
    """Every run of the split: dicts with sweep, task, seed, version, name, person, minutes and a sort key for the order of work."""
    runs = []
    for s_index, (sweep, cfg) in enumerate(SWEEPS.items()):
        seed5 = {}   # per version, so leaving a version out does not move anyone else's seed-5 runs
        for row in read_grid(cfg['grid']):
            seed, version = int(row['seed']), cfg['version'](row)
            if version in DEFERRED and not include_deferred:
                continue
            if seed <= len(PEOPLE):
                person = PEOPLE[seed - 1]
            else:
                k = seed5.get(version, 0)
                seed5[version] = k + 1
                person = PEOPLE[(k + s_index + VERSION_ORDER.index(version)) % len(PEOPLE)]   # the offset spreads the odd runs over people
            # Gothic noisy: the small sweeps before the 165 D27 runs, so those come last of all.
            sweep_rank = (['gothic_size', 'relatedness', 'd27_sweep'] if version == 'got_noisy' else list(SWEEPS)).index(sweep)
            runs.append({'sweep': sweep, 'task': int(row['task']), 'seed': seed, 'version': version, 'name': cfg['name'](row),
                         'person': person, 'minutes': MINUTES[version],
                         'order': (seed > len(PEOPLE), VERSION_ORDER.index(version), sweep_rank, int(row['task']))})
    return runs


def finished(run):
    """'results', 'runs' (finished but not copied into results/ yet) or ''."""
    for where in ('results', 'runs'):
        path = ROOT / where / run['sweep'] / run['name'] / 'result.json'
        if path.exists():
            try:
                if 'neurodecipher' in json.loads(path.read_text(encoding='utf8')).get('methods', {}):
                    return where
            except ValueError:
                pass
    return ''


# Code versions that ran the same code: 2a5f0c7c is a562d3c2 plus slurm/team_keeper.sbatch, which no run executes (D47).
SAME_RUN_CODE = {'2a5f0c7c': 'a562d3c2'}
# Code versions that differ from a562d3c2 only in the edit-distance reference (harness/baselines.py before D46), so they count as a562d3c2
# once scripts/rescore_edit.py has rescored the result (it then has "edit_rescored"). c0e01c23: the code of f541da9 and cbb2df7, which ran
# the first 50 runs of the seed-2 share on 2026-11-22 (D47).
SAME_AFTER_RESCORE = {'c0e01c23': 'a562d3c2'}


def run_code(result):
    """The code version a result counts as: its own, or the one it is the same as (SAME_RUN_CODE, SAME_AFTER_RESCORE)."""
    v = result.get('code_version', 'not recorded')
    v = SAME_RUN_CODE.get(v, v)
    if result.get('edit_rescored') and v in SAME_AFTER_RESCORE:
        v = SAME_AFTER_RESCORE[v]
    return v
MAX_TRIES = 3   # a run with this many job logs and no result is not submitted again (look at its log)
ACTIVE = {'PENDING', 'RUNNING', 'CONFIGURING', 'COMPLETING', 'SUSPENDED', 'REQUEUED', 'REQUEUE_HOLD', 'REQUEUE_FED', 'RESIZING', 'SIGNALING',
          'STAGE_OUT'}


def array_ids(spec):
    """Slurm's ArrayTaskId, '246' or '1-241:5,250%4', -> [task numbers] (the %throttle is dropped).

    Slurm shortens a long list to SLURM_BITSTR_LEN characters and ends it with '...' ('281,286,...,346,351,...', 2026-11-23). queue() asks for
    the whole list; if one is shortened anyway, this stops rather than count part of it: the tasks after the cut would look unsubmitted, and
    submitting them again would start a second job in the same run folder, which the first deletes on start."""
    if '.' in spec:
        raise RuntimeError(f"Slurm cut a job array's task list short ({spec}); not counting the queue from it. Is SLURM_BITSTR_LEN=0 honoured?")
    ids = set()
    for part in spec.split('%')[0].split(','):
        span, _, step = part.strip().partition(':')
        if span:
            lo, _, hi = span.partition('-')
            ids.update(range(int(lo), int(hi or lo) + 1, int(step or 1)))
    return sorted(ids)


def parse_scontrol(text, user):
    """`scontrol show job -o` output -> (number of your queued or running jobs, counting each array task, {(job name, array task)}).

    Read from scontrol, not `squeue -r`: on PACE-ICE `squeue -r` leaves out the record of the array's parent job, which holds one pending task
    (the last one, 2026-11-22), so that task looked unsubmitted and the next submit would have sent it again."""
    plain, array_tasks, tasks = 0, set(), set()
    for line in text.splitlines():
        fields = dict(tok.split('=', 1) for tok in line.split() if '=' in tok)
        if fields.get('UserId', '').split('(')[0] != user or fields.get('JobState') not in ACTIVE:
            continue
        if 'ArrayTaskId' not in fields:
            plain += 1
            continue
        # The parent record holds the pending tasks as a range ('6-246:5'); a task that has started gets a record of its own. Count each task once.
        ids = array_ids(fields['ArrayTaskId'])
        array_tasks.update((fields.get('ArrayJobId', fields.get('JobId')), t) for t in ids)
        tasks.update((fields.get('JobName', ''), t) for t in ids)
    return plain + len(array_tasks), tasks


def queue():
    """(number of your jobs in the queue, {(job name, array task)} of the queued or running tasks), or (None, set()) without Slurm."""
    if not (shutil.which('squeue') and shutil.which('scontrol')):
        return None, set()
    user = os.environ.get('USER') or getpass.getuser()
    # SLURM_BITSTR_LEN=0: print a pending array's whole task list. By default Slurm cuts it at 64 characters with '...', and the cut end holds the
    # last task, which squeue -r leaves out too, so that task would look unsubmitted.
    env = {**os.environ, 'SLURM_BITSTR_LEN': '0'}
    job_ids = sorted(set(subprocess.run(['squeue', '-u', user, '-h', '-o', '%F'], capture_output=True, text=True, check=True, env=env).stdout.split()))
    if not job_ids:
        return 0, set()
    # One scontrol call per job: given several IDs joined by commas (an interactive session plus an array), it printed nothing (2026-11-22).
    # No check: a job that ends between the two calls makes scontrol fail ('Invalid job id'), and it is then simply not in the queue.
    out = ''.join(subprocess.run(['scontrol', '-o', 'show', 'job', j], capture_output=True, text=True, env=env).stdout for j in job_ids)
    n, tasks = parse_scontrol(out, user)
    # Also take every task squeue -r lists, so a task is counted even if one of the two readings misses it.
    rows = subprocess.run(['squeue', '-r', '-u', user, '-h', '-o', '%j|%K'], capture_output=True, text=True, check=True, env=env).stdout.splitlines()
    for row in rows:
        name, _, task = row.partition('|')
        if task.strip().isdigit():
            tasks.add((name, int(task)))
    return max(n, len(rows)), tasks



def tries(run):
    """The Slurm logs of this run's earlier jobs (runs/slurm/<job name>_<job id>_<task>.out), oldest first."""
    pattern = re.compile(rf"{re.escape(SWEEPS[run['sweep']]['job'])}_\d+_{run['task']}\.out")
    return sorted((p for p in (ROOT / 'runs/slurm').glob(f"{SWEEPS[run['sweep']]['job']}_*.out") if pattern.fullmatch(p.name)),
                  key=lambda p: p.stat().st_mtime)


def left(runs, person, active=False):
    """How many of the person's runs are not in results/ yet (finished only in runs/ counts as left: it is not pushed). active: leave out the runs
    given up after MAX_TRIES failed jobs, which nothing will submit again."""
    mine = [r for r in runs if r['person'] == person and finished(r) != 'results']
    if not active:
        return len(mine)
    jobs = {cfg['job']: s for s, cfg in SWEEPS.items()}
    queued = {(jobs[j], t) for j, t in queue()[1] if j in jobs}
    return sum(finished(r) or (r['sweep'], r['task']) in queued or len(tries(r)) < MAX_TRIES for r in mine)

def hours(runs):
    return sum(r['minutes'] for r in runs) / 60


def plan(runs):
    print(f'{len(runs)} runs, about {hours(runs):.0f} GPU-hours (upper estimate; minutes per run: '
          + ', '.join(f'{v} {m}' for v, m in MINUTES.items()) + ')\n')
    sweeps = list(SWEEPS)
    print('person    seed  ' + ''.join(f'{s:>18}' for s in sweeps) + '        total')
    for person in PEOPLE:
        mine = [r for r in runs if r['person'] == person]
        cells = ''.join(f"{len([r for r in mine if r['sweep'] == s]):>7} runs {hours([r for r in mine if r['sweep'] == s]):>4.1f} h"
                        for s in sweeps)
        print(f'{NAMES[person]:<9} {PEOPLE.index(person) + 1}+5 {cells}   {len(mine)} runs {hours(mine):.0f} h')
    print('\nBy version (all people):')
    for version in VERSION_ORDER:
        mine = [r for r in runs if r['version'] == version]
        if not mine:
            print(f'  {version:<14} deferred (python3 scripts/team_runs.py plan --include-deferred)')
            continue
        print(f'  {version:<14} {len(mine):>4} runs  {hours(mine):>5.0f} GPU-hours')


def status(runs, person):
    mine = [r for r in runs if person in (None, r['person'])]
    n_queue, queued = queue()
    jobs = {cfg['job']: s for s, cfg in SWEEPS.items()}
    in_queue = {(jobs[j], t) for j, t in queued if j in jobs}
    where = {id(r): finished(r) for r in mine}
    done = [r for r in mine if where[id(r)]]
    waiting = [r for r in mine if not where[id(r)] and (r['sweep'], r['task']) in in_queue]
    missing = [r for r in mine if not where[id(r)] and (r['sweep'], r['task']) not in in_queue]
    given_up = [r for r in missing if len(tries(r)) >= MAX_TRIES]
    missing = [r for r in missing if r not in given_up]
    who = NAMES[person] if person else 'everyone'
    print(f'{who}: {len(done)} of {len(mine)} runs finished, {len(waiting)} in the queue, {len(missing)} not submitted '
          f'(about {hours(missing) + hours(waiting):.0f} GPU-hours left)' + (f', {len(given_up)} given up' if given_up else ''))
    for sweep in SWEEPS:
        part = [r for r in mine if r['sweep'] == sweep]
        print(f"  {sweep:<12} {len([r for r in done if r['sweep'] == sweep]):>4} of {len(part)}")
    unpublished = [r for r in done if where[id(r)] == 'runs']
    if unpublished:
        print(f'{len(unpublished)} finished runs are not in results/ yet: python3 scripts/collect_results.py --all')
    versions = {}
    for r in done:
        path = ROOT / where[id(r)] / r['sweep'] / r['name'] / 'result.json'
        v = run_code(json.loads(path.read_text(encoding='utf8')))
        versions[v] = versions.get(v, 0) + 1
    if versions:
        print('code versions: ' + ', '.join(f'{v} ({n} runs)' for v, n in sorted(versions.items())))
        if len(versions) > 1:
            print('warning: these results come from more than one code version; everyone should run the same code (docs/RUNNING.md, section 11)')
    if given_up:
        print(f'{len(given_up)} runs failed {MAX_TRIES} times and are not submitted again; read the last log, fix the cause, and delete its logs to retry:')
        for r in given_up:
            print(f'  {r["sweep"]} {r["name"]}: {tries(r)[-1].relative_to(ROOT)}')
    if n_queue is None:
        print('(squeue is not available here, so runs in the queue are counted as not submitted)')
    return missing


def submit(runs, person, limit, gres, dry_run):
    missing = sorted(status(runs, person), key=lambda r: r['order'])
    n_queue, _ = queue()
    if n_queue is None and not dry_run:
        sys.exit('squeue and sbatch are not available here: run this on a PACE login node, from harness-prototype/')
    room = limit - (n_queue or 0)
    if not missing:
        print('nothing to submit: every run of this share is finished or in the queue')
        return 0
    if room <= 0:
        print(f'the queue is full ({n_queue} of {limit} jobs); run this again when some tasks have finished')
        return 0
    batch = missing[:room]
    (ROOT / 'runs/slurm').mkdir(parents=True, exist_ok=True)
    for sweep in SWEEPS:
        tasks = [r['task'] for r in batch if r['sweep'] == sweep]
        if not tasks:
            continue
        cmd = ['sbatch', f'--array={compress(tasks)}'] + ([f'--gres={gres}'] if gres else []) + [SWEEPS[sweep]['script']]
        print(f"{'would run' if dry_run else 'running'}: {' '.join(cmd)}   ({len(tasks)} runs)")
        if not dry_run:
            subprocess.run(cmd, cwd=ROOT, check=True)
    left = len(missing) - len(batch)
    print(f"{'would submit' if dry_run else 'submitted'} {len(batch)} runs" + (f'; {left} more after these finish (run this command again)' if left else '; that is all of them'))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('plan', 'status', 'submit', 'left'))
    ap.add_argument('--person', choices=PEOPLE, help='your share (status and submit)')
    ap.add_argument('--limit', type=int, default=50, help='jobs allowed in the queue at once (default 50 on PACE-ICE)')
    ap.add_argument('--gres', help='another GPU type, for example gpu:v100:1 when no A40 is free')
    ap.add_argument('--dry-run', action='store_true', help='print the sbatch commands without running them')
    ap.add_argument('--active', action='store_true', help='left: leave out the runs given up after failing MAX_TRIES times')
    ap.add_argument('--include-deferred', action='store_true', help='also the deferred Gothic noisy runs (D43)')
    args = ap.parse_args(argv)
    runs = all_runs(args.include_deferred)
    if args.command == 'plan':
        plan(runs)
        return 0
    if args.command == 'status':
        return 1 if status(runs, args.person) else 0
    if not args.person:
        ap.error(f'{args.command} needs --person')
    if args.command == 'left':
        print(left(runs, args.person, args.active))
        return 0
    return submit(runs, args.person, args.limit, args.gres, args.dry_run)


if __name__ == '__main__':
    sys.exit(main())
