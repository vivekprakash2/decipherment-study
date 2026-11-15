import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('make_relatedness_grid', ROOT / 'scripts/make_relatedness_grid.py')
grid = importlib.util.module_from_spec(spec)
spec.loader.exec_module(grid)


def test_checked_in_grid_is_what_the_generator_writes():
    assert (ROOT / 'slurm/relatedness_grid.tsv').read_text(encoding='utf8') == grid.render()


def test_grid_cells_levels_and_files():
    rows = list(grid.rows())
    assert len(rows) == 2 * 4 * 5 and [r['task'] for r in rows] == list(range(40))
    assert [(r['version'], r['known'], r['seed']) for r in rows[:2]] == [('noisy', 'pgmc', 1), ('noisy', 'pgmc', 2)]
    assert {r['known']: r['level'] for r in rows} == {'pgmc': 0, 'non': 1, 'ang': 2, 'fin': 4}
    non = next(r for r in rows if (r['version'], r['known'], r['seed']) == ('noiseless', 'non', 3))
    assert non['train_file'] == 'relatedness/got-non.rel.small_pairs_only.cog' and non['full_file'] == 'relatedness/got-non.rel.full_noisy.cog'
    fin = next(r for r in rows if (r['version'], r['known'], r['seed']) == ('noisy', 'fin', 4))
    assert fin['train_file'] == 'relatedness/got-fin.rel.noisy.seed4.cog' and fin['full_file'] == 'relatedness/got-fin.rel.full_noisy.seed4.cog'
    assert {r['full_file'] for r in rows if r['known'] == 'ang'} == {'relatedness/got-ang.rel.full_noisy.cog'}   # both versions share the scoring file
