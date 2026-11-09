"""Summarize a sweep: mean and standard deviation over seeds for every cell, per method.

    python3 scripts/summarize_sweep.py runs/damage_pilot

Reads <folder>/*/result.json (written by the sweep tasks). Prints a markdown table, one row per cell and method, with the
number of seeds, A@1, A@10 and MRR as mean (sample std), and the chance floor for A@10. Cells are ordered clean first, then
by damage pattern and rate.
"""
import collections
import json
import statistics
import sys
from pathlib import Path


def load(folder: Path):
    cells = collections.defaultdict(list)
    for path in sorted(folder.glob('*/result.json')):
        r = json.loads(path.read_text())
        cells[(r['cell'], r['rate'])].append(r)
    return cells


def fmt(values):
    mean = statistics.mean(values)
    return f'{mean:.3f} ({statistics.stdev(values):.3f})' if len(values) > 1 else f'{mean:.3f} (n=1)'


def summarize(folder: Path) -> str:
    cells = load(folder)
    if not cells:
        return f'no result.json files under {folder}'
    lines = ['| cell | method | seeds | A@1 | A@10 | MRR | chance A@10 |', '|---|---|---|---|---|---|---|']
    for (cell, rate), runs in sorted(cells.items(), key=lambda kv: (kv[0][0] != 'clean', kv[0][0].rsplit('_', 1)[0], kv[0][1])):
        for method in ('neurodecipher', 'edit_distance'):
            rows = [r['methods'][method] for r in runs if method in r['methods']]
            if rows:
                lines.append(f'| {cell} | {method} | {len(rows)} | ' + ' | '.join(fmt([x[k] for x in rows]) for k in ('A@1', 'A@10', 'MRR'))
                             + f" | {rows[0]['floor_A@10']:.4f} |")
    return '\n'.join(lines)


if __name__ == '__main__':
    print(summarize(Path(sys.argv[1] if len(sys.argv) > 1 else 'runs/damage_pilot')))
