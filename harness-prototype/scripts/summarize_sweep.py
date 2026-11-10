"""Summarize one or more sweeps: mean, 95% confidence interval and standard deviation over seeds for every cell, per method.

    python3 scripts/summarize_sweep.py runs/damage_pilot runs/pilot_axes
    python3 scripts/summarize_sweep.py results/damage_pilot/runs.tsv

Reads <folder>/*/result.json (written by the sweep tasks) or a runs.tsv table of per-run results. Prints one markdown table per
dataset and axis, one row per cell and method, with the number of seeds, and A@1, A@10 and MRR as "mean +- half-width of the 95%
confidence interval (sample standard deviation)", the chance floor for A@10, the median A@1 and how many seeds reached A@1 above
CONVERGED (0.2). NeuroDecipher either finds the alignment or does not, so a mean over seeds hides a split between the two; the
median and the count show it. The interval is the Student t interval of the
mean over seeds, so with few seeds it is wide (3 seeds: 2.5 standard deviations either side; 5 seeds: 1.2). A cell with one seed has
no interval. Cells are ordered by severity level. The clean Ugaritic cell, when present, is repeated at the top of every Ugaritic
table as the reference. Results from the damage pilot have no dataset or axis fields, so they are read as Ugaritic damage (or clean).
"""
import collections
import json
import statistics
import sys
from pathlib import Path

CONVERGED = 0.2  # A@1 above this counts as a seed that found the alignment
METHODS = ('neurodecipher', 'edit_distance', 'edit_span')  # shown in this order; any other method follows, alphabetically


# Two-sided 95% Student t critical values by degrees of freedom (n - 1 seeds); beyond 30, the normal value.
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262, 10: 2.228, 11: 2.201, 12: 2.179,
        13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110, 18: 2.101, 19: 2.093, 20: 2.086, 25: 2.060, 30: 2.042}


def t_critical(df: int) -> float:
    if df > 30:
        return 1.96
    return T975[max(k for k in T975 if k <= df)]


def read_tsv(path):
    """Per-run table (cell, rate, seed, method, A@1, A@10, MRR, floor_A@10, ...) to result.json-like dictionaries."""
    runs = collections.OrderedDict()
    lines = Path(path).read_text(encoding='utf8').splitlines()
    header = lines[0].split('\t')
    for line in lines[1:]:
        row = dict(zip(header, line.split('\t')))
        key = (row.get('dataset', ''), row['cell'], row['seed'])
        r = runs.setdefault(key, {'cell': row['cell'], 'rate': float(row['rate']), 'seed': int(row['seed']), 'methods': {}})
        for extra in ('dataset', 'axis'):  # optional columns; without them a table is read as Ugaritic damage
            if row.get(extra):
                r[extra] = row[extra]
        r['methods'][row['method']] = {k: float(row[k]) for k in ('A@1', 'A@10', 'MRR', 'floor_A@10')}
    return list(runs.values())


def results(folders):
    for folder in folders:
        if Path(folder).suffix == '.tsv':
            yield from read_tsv(folder)
        else:
            for path in sorted(Path(folder).glob('*/result.json')):
                yield json.loads(path.read_text())


def load(folders):
    cells = collections.defaultdict(list)
    for r in results(folders):
        dataset = r.get('dataset', 'ugaritic')
        axis = r.get('axis') or ('clean' if r['cell'] == 'clean' else 'damage')
        level = r.get('level', r.get('rate', 0.0))
        cells[(dataset, axis, r['cell'], level)].append(r)
    return cells


def fmt(values):
    mean = statistics.mean(values)
    if len(values) < 2:
        return f'{mean:.3f} (n=1)'
    sd = statistics.stdev(values)
    half = t_critical(len(values) - 1) * sd / len(values) ** 0.5
    return f'{mean:.3f} \u00b1 {half:.3f} ({sd:.3f})'


def table(cell_rows):
    lines = ['| cell | method | seeds | A@1 | A@10 | MRR | chance A@10 | median A@1 | A@1 > 0.2 |', '|---|---|---|---|---|---|---|---|---|']
    present = {m for _, runs in cell_rows for r in runs for m in r['methods']}
    methods = [m for m in METHODS if m in present] + sorted(present - set(METHODS))
    for (cell, level), runs in cell_rows:
        for method in methods:
            rows = [r['methods'][method] for r in runs if method in r['methods']]
            if rows:
                lines.append(f'| {cell} | {method} | {len(rows)} | ' + ' | '.join(fmt([x[k] for x in rows]) for k in ('A@1', 'A@10', 'MRR'))
                             + f" | {rows[0]['floor_A@10']:.4f} | {statistics.median(x['A@1'] for x in rows):.3f} | "
                             + f"{sum(x['A@1'] > CONVERGED for x in rows)} of {len(rows)} |")
    return '\n'.join(lines)


def summarize(folders) -> str:
    cells = load(folders)
    if not cells:
        return 'no result.json files under ' + ', '.join(str(f) for f in folders)
    clean = {ds: ((c, lv), runs) for (ds, ax, c, lv), runs in cells.items() if ax == 'clean'}
    sections = collections.defaultdict(list)
    for (ds, ax, c, lv), runs in cells.items():
        if ax != 'clean':
            sections[(ds, ax)].append(((c, lv), runs))
    out = []
    for (ds, ax), rows in sorted(sections.items()):
        rows = sorted(rows, key=lambda kv: (kv[0][0].rsplit('_', 1)[0], kv[0][1]))
        if ds in clean:
            rows = [clean[ds]] + rows
        out.append(f'### {ds}: {ax}\n\n{table(rows)}')
    for ds, row in clean.items():
        if not any(k[0] == ds for k in sections):
            out.append(f'### {ds}: clean\n\n{table([row])}')
    return '\n\n'.join(out)


if __name__ == '__main__':
    print(summarize(sys.argv[1:] or ['runs/damage_pilot']))
