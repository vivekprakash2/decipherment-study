"""Write slurm/d27_sweep_grid.tsv: the sign-value, damage and size sweeps of all four versions under the train-small, score-full protocol.

    python3 scripts/make_d27_grid.py

Four versions (Ugaritic-Hebrew noisy and noiseless, Gothic-Old Norse noisy and noiseless) x the cells of the 11/11 sweep, seeds 1 to 5.
  sign values  7 cells: bijective control, many-to-one and one-to-many at 25, 50, 75% of the signs
  damage      26 cells: uniform, contiguous, edge, each marked and unmarked, at 10, 20, 30, 50%, and contiguous marked at 5 and 15%
  size         4 cells: keep 50, 25, 10, 5% of the lost-side words of the training file (Ugaritic versions only: the Gothic size sweep, with
               both ways of thinning, is slurm/gothic_size_grid.tsv)
The cells, parameters and levels are those of scripts/make_pilot_grid.py. Every run trains on the small file of its version, corrupted, and is
scored on the full file corrupted the same way (the full file for size is not thinned), so the scored words do not change with the corruption.
Task numbers: version, then axis (sign values, damage, size), then cell, with the seed changing fastest. Blocks of tasks:
    uga_noisy 0-184   uga_noiseless 185-369   got_noisy 370-534   got_noiseless 535-699
The relatedness axis and the Finnish control are not in this grid: their files have no small and full version yet.
"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('make_pilot_grid', HERE / 'make_pilot_grid.py')
pilot = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pilot)

COLUMNS = ['task', 'version', 'cell', 'axis', 'params', 'level', 'seed', 'data_dir', 'train_file', 'full_file', 'lost', 'known']
UGA_FULL = 'uga-heb.no_spe.cog'
GOT_FULL = 'got-non.lemma.full_noisy.cog'
VERSIONS = {
    'uga_noisy': dict(data_dir='ugaritic', train_file='uga-heb.small.no_spe.cog', full_file=UGA_FULL, lost='uga-no_spe', known='heb-no_spe'),
    'uga_noiseless': dict(data_dir='ugaritic', train_file='uga-heb.small.pairs_only.cog', full_file=UGA_FULL, lost='uga-no_spe', known='heb-no_spe'),
    'got_noisy': dict(data_dir='gothic', train_file='got-non.lemma.noisy.cog', full_file=GOT_FULL, lost='got', known='non'),
    'got_noiseless': dict(data_dir='gothic', train_file='got-non.lemma.small_pairs_only.cog', full_file=GOT_FULL, lost='got', known='non'),
}
SEEDS = (1, 2, 3, 4, 5)


def cells(version):
    """Sign-value and damage cells of the 11/11 sweep, then (Ugaritic only) the size cells."""
    sweep = list(pilot.extra_seed_cells())  # sign values (7), damage (22 + the 4 contiguous marked cells of the damage pilot)
    sweep += [c for c in pilot.cells() if c['axis'] == 'size'] if version.startswith('uga') else []
    return sweep


def rows():
    task = 0
    for version, files in VERSIONS.items():
        for cell in cells(version):
            for seed in SEEDS:
                yield {'task': task, 'version': version, 'cell': cell['cell'], 'axis': cell['axis'], 'params': cell['params'],
                       'level': cell['level'], 'seed': seed, **files}
                task += 1


def render() -> str:
    lines = ['\t'.join(COLUMNS)] + ['\t'.join(str(r[c]) for c in COLUMNS) for r in rows()]
    return '\n'.join(lines) + '\n'


def main():
    out = HERE.parent / 'slurm' / 'd27_sweep_grid.tsv'
    text = render()
    out.write_text(text, encoding='utf8')
    print(f'wrote {out}: {len(text.splitlines()) - 1} runs (array 0-{len(text.splitlines()) - 2})')


if __name__ == '__main__':
    main()
