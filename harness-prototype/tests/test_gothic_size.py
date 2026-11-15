import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


grid = load('make_gothic_size_grid', 'scripts/make_gothic_size_grid.py')
summ = load('summarize_gothic_size', 'scripts/summarize_gothic_size.py')


def test_checked_in_grid_is_what_the_generator_writes():
    assert (ROOT / 'slurm/gothic_size_grid.tsv').read_text(encoding='utf8') == grid.render()


def test_grid_has_every_cell_once_in_the_documented_order():
    rows = list(grid.rows())
    assert len(rows) == 2 * 2 * 4 * 5 and [r['task'] for r in rows] == list(range(80))
    assert len({(r['version'], r['method'], r['level'], r['seed']) for r in rows}) == 80
    assert (rows[0]['version'], rows[0]['method'], rows[0]['level'], rows[0]['seed']) == ('noisy', 'list', 0.5, 1)
    assert rows[20]['train_file'] == 'size_text/noisy_0.5_seed1.cog' and rows[20]['params'] == '-'
    assert rows[40]['train_file'] == 'got-non.lemma.small_pairs_only.cog' and rows[40]['params'] == 'keep_fraction=0.5'
    assert rows[79]['train_file'] == 'size_text/noiseless_0.05_seed5.cog'


def test_text_files_named_in_the_grid_are_the_ones_the_generator_writes():
    # gothic-dataset/scripts/make_text_size_files.py writes <version>_<level>_seed<seed>.cog for these versions, levels and seeds
    path = ROOT.parent / 'gothic-dataset' / 'scripts' / 'make_text_size_files.py'
    if not path.exists():
        return
    gen = load('make_text_size_files', 'scripts/../../gothic-dataset/scripts/make_text_size_files.py')
    assert set(gen.VERSIONS) == set(grid.VERSIONS) and gen.LEVELS == grid.LEVELS and gen.SEEDS == grid.SEEDS


def make_run(base, name, a1, pairs, unseen):
    run = base / name
    run.mkdir(parents=True)
    result = {'n_scored': 866, 'A@1': a1, 'A@10': a1 + 0.1, 'MRR': a1 + 0.05, 'floor': {'A@10': 0.002},
              'splits': {'unseen': {'A@1': unseen, 'A@10': 0, 'MRR': 0, 'n_scored': 616, 'floor': {'A@10': 0.002}}}}
    (run / 'nd_eval.json').write_text(json.dumps(result))
    (run / 'edit_eval.json').write_text(json.dumps({**result, 'A@1': 0.156, 'A@10': 0.396}))
    (run / 'manifest.json').write_text(json.dumps({'items_scored': pairs}))
    (run / 'result.json').write_text('{}')


def test_summary_rows_and_zero_corruption_reference(tmp_path, capsys):
    for seed, a1 in ((1, 0.2), (2, 0.4)):
        make_run(tmp_path / 'sweep', f'noisy_text_0.5_seed{seed}', a1, 200 + seed, a1 - 0.05)
        make_run(tmp_path / 'zero', f'got_noisy_seed{seed}', a1 + 0.3, 250, a1)
    (tmp_path / 'sweep' / 'noisy_text_0.25_seed1').mkdir()   # started, not finished
    summ.main([str(tmp_path / 'sweep'), '--zero', str(tmp_path / 'zero')])
    out = capsys.readouterr().out
    assert '| 0.5 | 202 | 2 | 0.300 +- 1.271 (0.141)' in out
    assert '| 1 | 250 | 2 | 0.600 +- 1.271 (0.141)' in out
    assert '| 0.25 | | 0 |' in out and 'A@1 0.156, A@10 0.396' in out
