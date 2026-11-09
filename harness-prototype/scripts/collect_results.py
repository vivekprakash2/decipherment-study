"""Copy the result.json of every finished sweep task into the folder that is committed to the repo.

    python3 scripts/collect_results.py                                   # runs/pilot_axes -> results/pilot_axes
    python3 scripts/collect_results.py --runs runs/pilot_axes --dest results/pilot_axes

The sweep tasks write runs/<sweep>/<dataset>_<cell>_seed<N>/ with checkpoints and predictions (large, not committed) and a small
result.json. This copies only the result.json files to results/<sweep>/<same folder name>/result.json (about 1 KB each). Two people
running different tasks write different files, so their commits never collide. A result without a NeuroDecipher score (a run with
SKIP_NEUROD=1, or one that stopped early) is skipped and reported. Then:

    git add results/pilot_axes && git commit -m "Add sweep results for tasks ..." && git push
    python3 scripts/summarize_sweep.py results/damage_pilot/runs.tsv results/pilot_axes
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def collect(runs, dest):
    runs, dest = Path(runs), Path(dest)
    copied, skipped = [], []
    for path in sorted(runs.glob('*/result.json')):
        try:
            result = json.loads(path.read_text(encoding='utf8'))
        except ValueError:
            skipped.append((path.parent.name, 'not valid JSON'))
            continue
        if 'neurodecipher' not in result.get('methods', {}):
            skipped.append((path.parent.name, 'no NeuroDecipher result'))
            continue
        target = dest / path.parent.name / 'result.json'
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        copied.append(path.parent.name)
    return copied, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--runs', default=str(ROOT / 'runs/pilot_axes'))
    ap.add_argument('--dest', default=str(ROOT / 'results/pilot_axes'))
    args = ap.parse_args(argv)
    if not Path(args.runs).is_dir():
        sys.exit(f'{args.runs} does not exist. Run this on the machine where the sweep tasks ran, from the repo root.')
    copied, skipped = collect(args.runs, args.dest)
    print(f'copied {len(copied)} results to {args.dest}')
    for name, why in skipped:
        print(f'skipped {name}: {why}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
