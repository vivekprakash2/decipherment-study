"""Write slurm/pilot_axes_grid.tsv: one row per run of the all-axes pilot sweep (every axis a method can run today).

    python3 scripts/make_pilot_grid.py            # rewrites slurm/pilot_axes_grid.tsv and slurm/pilot_axes_seeds45_grid.tsv

The grid is checked in, so the Slurm script needs no Python to read it. Task numbers follow the order below, with the seed
changing fastest: relatedness on Gothic first (short runs), then sign values, size (the proposal's 50, 25, 10 and 5%), and the damage cells on Ugaritic: all six variants (uniform, contiguous, edge, each marked and unmarked) at the proposal's 10, 20, 30 and 50%.
Three seeds per cell; the seed sets both the corruption and the model. The clean Ugaritic cell and the contiguous-marked damage
cells at 10, 20, 30 and 50% come from the damage pilot (slurm/pilot_damage.sbatch) and are not repeated here; this grid adds contiguous marked at 5 and 15%.
The Finnish control is the last three tasks.
A second grid, slurm/pilot_axes_seeds45_grid.tsv, adds seeds 4 and 5 for every sign-value and damage cell of the 11/11 sweep (33 cells, 66 runs; tasks 0-65, run with
GRID=slurm/pilot_axes_seeds45_grid.tsv). It includes the contiguous marked cells at 10, 20, 30 and 50%, which the first grid leaves to the damage pilot, so every cell has five seeds. Segmentation is not in the grid (it has its own sweep, scripts/segmentation_ref_sweep.py): it needs running text, a span scorer and a method that accepts unbroken chunks.
"""
import sys
from pathlib import Path

SEEDS = (1, 2, 3)
COLUMNS = ['task', 'dataset', 'cell', 'axis', 'params', 'level', 'seed', 'cog_file', 'lost', 'known', 'inc']
UGARITIC = dict(dataset='ugaritic', cog_file='uga-heb.small.no_spe.cog', lost='uga-no_spe', known='heb-no_spe', inc='50')
KNOWN_ORDER = (('pgmc', 0), ('non', 1), ('ang', 2))  # from the ancestor outward; the level is the rank on that scale


def cells():
    # Relatedness: the same 717 Gothic words against one cognate each (equalized files), noiseless, no corruption.
    for code, rank in KNOWN_ORDER:
        yield dict(dataset='gothic', cell=f'known_{code}', axis='relatedness', params=f'known={code}', level=rank,
                   cog_file=f'got-{code}.common.single.pairs_only.cog', lost='got', known=code, inc='auto')
    # Sign values: bijective as the control, then two lossy modes at 25, 50 and 75% of the signs.
    yield dict(UGARITIC, cell='sign_bijective_1.0', axis='sign_values', params='mode=bijective,fraction=1.0', level=1.0)
    for mode in ('many_to_one', 'one_to_many'):
        for fraction in (0.25, 0.5, 0.75):
            yield dict(UGARITIC, cell=f'sign_{mode}_{fraction}', axis='sign_values',
                       params=f'mode={mode},fraction={fraction}', level=fraction)
    # Size: keep a fraction of the lost-side words.
    for keep in (0.5, 0.25, 0.1, 0.05):          # the proposal's levels
        yield dict(UGARITIC, cell=f'size_{keep}', axis='size', params=f'keep_fraction={keep}', level=keep)
    # Damage cells not covered by the damage pilot.
    # Contiguous marked at 5 and 15% (around the cliff the pilot found), then the other five variants at all four proposal levels.
    extra = [('contiguous', True, 0.05), ('contiguous', True, 0.15)]
    extra += [(pattern, marked, rate) for pattern, marked in (('contiguous', False), ('uniform', True), ('uniform', False), ('edge', True), ('edge', False))
              for rate in (0.1, 0.2, 0.3, 0.5)]
    for pattern, marked, rate in extra:
        name = f"{pattern}_{'marked' if marked else 'unmarked'}_{rate}"
        yield dict(UGARITIC, cell=name, axis='damage', params=f'rate={rate},pattern={pattern},marked={str(marked).lower()}', level=rate)
    # The unrelated control, last so the other task numbers do not move. Finnish has no cognates: each seed has its own random
    # pairing of the Gothic words with Finnish words (finnish-control/), so the expected score is the chance floor.
    yield dict(dataset='gothic', cell='known_fin', axis='relatedness', params='known=fin', level=4,
               cog_file='got-fin.control.seed{seed}.cog', lost='got', known='fin', inc='auto')


def extra_seed_cells():
    """The sign-value and damage cells of the 11/11 sweep, including the contiguous marked cells that the damage pilot ran."""
    for cell in cells():
        if cell['axis'] == 'sign_values' or cell['axis'] == 'damage':
            yield cell
    for rate in (0.1, 0.2, 0.3, 0.5):
        yield dict(UGARITIC, cell=f'contiguous_marked_{rate}', axis='damage', params=f'rate={rate},pattern=contiguous,marked=true', level=rate)


def rows(cell_list=None, seeds=SEEDS):
    task = 0
    for cell in (cells() if cell_list is None else cell_list):
        for seed in seeds:
            yield {**cell, 'seed': seed, 'task': task, 'cog_file': cell['cog_file'].format(seed=seed)}
            task += 1


def render(cell_list=None, seeds=SEEDS) -> str:
    lines = ['\t'.join(COLUMNS)]
    for row in rows(cell_list, seeds):
        lines.append('\t'.join(str(row[c]) for c in COLUMNS))
    return '\n'.join(lines) + '\n'


EXTRA_SEEDS = (4, 5)


def render_extra() -> str:
    return render(list(extra_seed_cells()), EXTRA_SEEDS)


def main(argv=None):
    out = Path(__file__).resolve().parents[1] / 'slurm' / 'pilot_axes_grid.tsv'
    text = render()
    out.write_text(text, encoding='utf8')
    print(f'wrote {out}: {len(text.splitlines()) - 1} runs (array 0-{len(text.splitlines()) - 2})')
    extra = out.with_name('pilot_axes_seeds45_grid.tsv')
    text = render_extra()
    extra.write_text(text, encoding='utf8')
    print(f'wrote {extra}: {len(text.splitlines()) - 1} runs (array 0-{len(text.splitlines()) - 2}; GRID=slurm/{extra.name})')


if __name__ == '__main__':
    sys.exit(main())
