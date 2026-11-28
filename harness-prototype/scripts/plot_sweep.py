"""Make the report figures from the sweep results.

    python3 scripts/plot_sweep.py --out results/figures
    python3 scripts/plot_sweep.py results/damage_pilot/runs.tsv results/pilot_axes --seg results/segmentation_ref/runs.tsv --out results/figures
    python3 scripts/plot_sweep.py --seg-results results/segmentation --out results/figures

Inputs are the same as for scripts/summarize_sweep.py: folders of <run>/result.json and per-run runs.tsv tables (default: the damage pilot
table and the committed sweep results). Needs matplotlib. Writes PNG and PDF files (a figure for the report needs the PDF):

    damage_a1, damage_a10      one panel per method; one line per damage variant (colour = pattern, solid = lacunae marked, dashed = unmarked)
    sign_values_a1, _a10       NeuroDecipher only: many-to-one and one-to-many against the share of signs changed, bijective control as a line
    segmentation               the span matcher against the fraction of spaces kept, one panel per dataset (needs --seg)
    segmentation_nd            NeuroDecipher and edit distance on merged chunks (needs --seg-results): solid is the
                               chunk-initial score, dashed is any position, dotted is the share of tokens that start a chunk

The edit-distance reference is left out of the sign-value figures: relabelling the signs removes every letter it could match, so it ranks
by word length alone and scores the same in every cell (A@10 about 0.036) whatever the mapping.

Points are means over seeds, with bars showing the 95% Student t interval (wide with 3 seeds; a cell with one seed has no bar). Chance A@10
is drawn as a dotted line. Colours are the first three slots of the reference categorical palette, which keep their separation for
colour-blind readers when all three are on screen at once; lines also differ in dash, so identity never rests on colour alone.
"""
import argparse
import importlib.util
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load_summarizer():
    spec = importlib.util.spec_from_file_location('summarize_sweep', ROOT / 'scripts/summarize_sweep.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


summ = _load_summarizer()

INK, MUTED, GRID = '#0b0b0b', '#52514e', '#e4e3df'
SERIES = ['#2a78d6', '#eb6834', '#1baf7a']          # blue, orange, aqua: slots 1 to 3, validated for all pairs
NEUTRAL = '#8a8985'
METHOD_TITLES = {'neurodecipher': 'NeuroDecipher', 'edit_distance': 'Edit-distance reference', 'edit_span': 'Edit-distance span matcher'}
PATTERNS = ['contiguous', 'uniform', 'edge']
MODES = ['many_to_one', 'one_to_many']


def mean_ci(values):
    """(mean, 95% half-width) over seeds; the half-width is 0 for a single seed."""
    mean = statistics.mean(values)
    if len(values) < 2:
        return mean, 0.0
    sd = statistics.stdev(values)
    return mean, summ.t_critical(len(values) - 1) * sd / len(values) ** 0.5


def series_points(runs_by_level, method, metric):
    """[(level, mean, half-width, chance)] sorted by level, for one line."""
    points = []
    for level, runs in sorted(runs_by_level.items()):
        rows = [r['methods'][method] for r in runs if method in r['methods']]
        if rows:
            mean, half = mean_ci([row[metric] for row in rows])
            points.append((level, mean, half, rows[0]['floor_A@10']))
    return points


def damage_lines(cells):
    """{(pattern, marked): {level: runs}} for the damage axis, with the clean cell at level 0 in every line."""
    lines, clean = {}, []
    for (dataset, axis, cell, level), runs in cells.items():
        if dataset != 'ugaritic':
            continue
        if axis == 'clean':
            clean = runs
        elif axis == 'damage':
            name = cell.rsplit('_', 1)[0]
            pattern, _, marked = name.partition('_')
            lines.setdefault((pattern, marked == 'marked'), {})[level] = runs
    for line in lines.values():
        if clean:
            line[0.0] = clean
    return lines


def sign_lines(cells):
    """({mode: {fraction: runs}}, bijective runs) for the sign-value axis."""
    modes, bijective = {}, []
    for (dataset, axis, cell, level), runs in cells.items():
        if dataset == 'ugaritic' and axis == 'sign_values':
            name = cell.rsplit('_', 1)[0].replace('sign_', '')
            if name == 'bijective':
                bijective = runs
            else:
                modes.setdefault(name, {})[level] = runs
    return modes, bijective


def _style(ax, xlabel, ylabel):
    ax.set_xlabel(xlabel, color=MUTED)
    ax.set_ylabel(ylabel, color=MUTED)
    ax.set_ylim(0, 1)
    ax.grid(axis='y', color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ('top', 'right'):
        ax.spines[side].set_visible(False)
    for side in ('left', 'bottom'):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=MUTED)


def _draw(ax, points, color, dash, label, percent=False):
    xs = [p[0] * 100 if percent else p[0] for p in points]
    ax.errorbar(xs, [p[1] for p in points], yerr=[p[2] for p in points], color=color, linestyle=dash, linewidth=1.6, marker='o',
                markersize=4, capsize=2.5, elinewidth=0.9, label=label)


def damage_figure(plt, cells, methods, metric, out):
    lines = damage_lines(cells)
    if not lines:
        return None
    fig, axes = plt.subplots(1, len(methods), figsize=(3.4 * len(methods) + 1.8, 3.4), sharey=True, squeeze=False)
    for ax, method in zip(axes[0], methods):
        chance = None
        for (pattern, marked), by_level in sorted(lines.items(), key=lambda kv: (PATTERNS.index(kv[0][0]), not kv[0][1])):
            points = series_points(by_level, method, metric)
            if points:
                chance = points[0][3]
                _draw(ax, points, SERIES[PATTERNS.index(pattern)], '-' if marked else (0, (4, 2)),
                      f"{pattern}, {'marked' if marked else 'unmarked'}", percent=True)
        if metric == 'A@10' and chance is not None:
            ax.axhline(chance, color=NEUTRAL, linestyle=':', linewidth=1.0, label='chance')
        _style(ax, 'characters deleted (%)', metric)
        ax.set_title(METHOD_TITLES.get(method, method), color=INK, fontsize=10, loc='left')
    handles, labels = axes[0][-1].get_legend_handles_labels()
    fig.legend(handles, labels, loc='center right', frameon=False, fontsize=8, labelcolor=INK)
    fig.tight_layout(rect=(0, 0, 0.82, 1))
    return _save(fig, out)


def sign_figure(plt, cells, methods, metric, out):
    modes, bijective = sign_lines(cells)
    if not modes:
        return None
    fig, axes = plt.subplots(1, len(methods), figsize=(3.4 * len(methods) + 1.8, 3.4), sharey=True, squeeze=False)
    for ax, method in zip(axes[0], methods):
        for i, mode in enumerate(MODES):
            if mode in modes:
                points = series_points(modes[mode], method, metric)
                if points:
                    _draw(ax, points, SERIES[i], '-' if i == 0 else (0, (4, 2)), mode.replace('_', '-'), percent=True)
        ref = [r['methods'][method][metric] for r in bijective if method in r['methods']]
        if ref:
            ax.axhline(statistics.mean(ref), color=NEUTRAL, linestyle='-.', linewidth=1.0, label='bijective control')
        _style(ax, 'signs changed (%)', metric)
        ax.set_title(METHOD_TITLES.get(method, method), color=INK, fontsize=10, loc='left')
    handles, labels = axes[0][-1].get_legend_handles_labels()
    fig.legend(handles, labels, loc='center right', frameon=False, fontsize=8, labelcolor=INK)
    fig.tight_layout(rect=(0, 0, 0.82, 1))
    return _save(fig, out)


def _panels(grouped):
    """Dataset names in a stable order: Ugaritic, then Gothic, then anything else alphabetically."""
    order = ['ugaritic_text', 'gothic_text_lemma', 'uga_text', 'uga_text_gold', 'got_text_lemma', 'got_text_lemma_gold']
    return [name for name in order if name in grouped] + sorted(set(grouped) - set(order))


def segmentation_figure(plt, seg_cells, out):
    """The span matcher against the fraction of spaces kept; the level without line breaks is drawn as separate points.

    One panel per dataset. A second running text used to be drawn on top of the first, because every dataset shared one dict.
    """
    grouped = {}
    for (dataset, axis, cell, level), runs in seg_cells.items():
        if axis != 'segmentation':
            continue
        panel = grouped.setdefault(dataset, {'plain': {}, 'joined': {}})
        (panel['joined'] if 'joined' in cell else panel['plain'])[level] = runs
    datasets = _panels({name: panel for name, panel in grouped.items() if panel['plain']})
    if not datasets:
        return None
    fig, axes = plt.subplots(1, len(datasets), figsize=(5.2 * len(datasets), 3.4), squeeze=False)
    for ax, dataset in zip(axes[0], datasets):
        plain, joined = grouped[dataset]['plain'], grouped[dataset]['joined']
        chance = None
        for metric, color, dash in (('A@1', SERIES[0], '-'), ('A@10', SERIES[1], (0, (4, 2)))):
            points = series_points(plain, 'edit_span', metric)
            if not points:
                continue
            _draw(ax, points, color, dash, metric, percent=True)
            chance = points[0][3]
            for level, mean, half, _ in series_points(joined, 'edit_span', metric):
                ax.errorbar([level * 100], [mean], yerr=[half], color=color, marker='s', markersize=5, capsize=2.5, linestyle='none')
        if chance is not None:
            ax.axhline(chance, color=NEUTRAL, linestyle=':', linewidth=1.0, label='chance A@10')
        _style(ax, 'spaces kept (%); squares: line breaks also removed', 'score')
        title = METHOD_TITLES['edit_span']
        ax.set_title(title if len(datasets) == 1 else f'{title}: {dataset}', color=INK, fontsize=10, loc='left')
        if len(datasets) == 1:
            ax.legend(frameon=False, fontsize=8, labelcolor=INK)
    if len(datasets) > 1:
        handles, labels = axes[0][-1].get_legend_handles_labels()
        fig.legend(handles, labels, loc='center right', frameon=False, fontsize=8, labelcolor=INK)
        fig.tight_layout(rect=(0, 0, 0.82, 1))
    else:
        fig.tight_layout()
    return _save(fig, out)


def _metric_points(runs_by_level, method, metric):
    """series_points, skipping runs that do not carry `metric` (the any-position scores exist only for segmentation)."""
    kept = {}
    for level, runs in runs_by_level.items():
        ok = [r for r in runs if metric in r.get('methods', {}).get(method, {})]
        if ok:
            kept[level] = ok
    return series_points(kept, method, metric) if kept else []


def segmentation_nd_figure(plt, cells, out):
    """NeuroDecipher and the edit-distance reference on merged chunks, one panel per text.

    Solid: a gold token counts only when it starts its chunk (the headline). Dashed: it counts wherever it sits.
    The dotted line is the share of gold tokens that start a chunk, which is the most the solid lines can score.
    """
    grouped = {}
    for (dataset, axis, cell, level), runs in cells.items():
        if axis == 'segmentation' and 'joined' not in cell:
            grouped.setdefault(dataset, {})[level] = runs
    datasets = _panels(grouped)
    if not datasets:
        return None
    styles = (
        ('neurodecipher', 'A@1', SERIES[0], '-', 'NeuroDecipher, chunk-initial'),
        ('neurodecipher', 'any_A@1', SERIES[0], (0, (4, 2)), 'NeuroDecipher, any position'),
        ('edit_distance', 'A@1', SERIES[1], '-', 'Edit distance, chunk-initial'),
        ('edit_distance', 'any_A@1', SERIES[1], (0, (4, 2)), 'Edit distance, any position'),
    )
    fig, axes = plt.subplots(1, len(datasets), figsize=(5.4 * len(datasets) + 2.2, 3.6), sharey=True, squeeze=False)
    for ax, dataset in zip(axes[0], datasets):
        by_level = grouped[dataset]
        for method, metric, color, dash, label in styles:
            points = _metric_points(by_level, method, metric)
            if points:
                _draw(ax, points, color, dash, label, percent=True)
        shares = []
        for level, runs in sorted(by_level.items()):
            vals = [r['initial_share'] for r in runs if isinstance(r.get('initial_share'), (int, float))]
            if vals:
                mean, half = mean_ci(vals)
                shares.append((level, mean, half, None))
        if shares:
            _draw(ax, shares, NEUTRAL, ':', 'initial share (ceiling)', percent=True)
        _style(ax, 'spaces kept (%)', 'A@1')
        ax.set_title(dataset, color=INK, fontsize=10, loc='left')
    handles, labels = axes[0][-1].get_legend_handles_labels()
    fig.legend(handles, labels, loc='center right', frameon=False, fontsize=8, labelcolor=INK)
    fig.tight_layout(rect=(0, 0, 0.74, 1))
    return _save(fig, out)


def _save(fig, out):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out.with_suffix('.png'), dpi=200, facecolor='white')
    fig.savefig(out.with_suffix('.pdf'), facecolor='white')
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('inputs', nargs='*', default=[str(ROOT / 'results/damage_pilot/runs.tsv'), str(ROOT / 'results/pilot_axes')])
    ap.add_argument('--seg', default=str(ROOT / 'results/segmentation_ref/runs.tsv'), help='segmentation runs.tsv (skipped if missing)')
    ap.add_argument('--seg-results', default=str(ROOT / 'results/segmentation'),
                    help='NeuroDecipher segmentation results (skipped if that folder has none)')
    ap.add_argument('--out', default=str(ROOT / 'results/figures'))
    args = ap.parse_args(argv)
    try:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
    except ImportError:
        sys.exit('matplotlib is needed: python3 -m pip install matplotlib')

    out = Path(args.out)
    cells = summ.load([i for i in args.inputs if Path(i).exists()])
    methods = ['neurodecipher', 'edit_distance']
    made = []
    for metric in ('A@1', 'A@10'):
        tag = metric.replace('@', '')
        for name, fn, used in (('damage', damage_figure, methods), ('sign_values', sign_figure, methods[:1])):
            path = fn(plt, cells, used, metric, out / f'{name}_{tag.lower()}')
            if path:
                made.append(path)
    if Path(args.seg).exists():
        path = segmentation_figure(plt, summ.load([args.seg]), out / 'segmentation')
        if path:
            made.append(path)
    seg_results = Path(args.seg_results)
    if seg_results.is_dir() and any(seg_results.glob('*/result.json')):
        path = segmentation_nd_figure(plt, summ.load([seg_results]), out / 'segmentation_nd')
        if path:
            made.append(path)
    for path in made:
        print('wrote', path.with_suffix('.png'), 'and .pdf')
    if not made:
        print('no results found for any figure')
    return 0


if __name__ == '__main__':
    sys.exit(main())
