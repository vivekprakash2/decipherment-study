import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness.cli import parse_apply  # noqa: E402
from harness.corruption import AXES  # noqa: E402


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


grid = _load('make_pilot_grid', 'scripts/make_pilot_grid.py')
summ = _load('summarize_sweep', 'scripts/summarize_sweep.py')


def parsed_rows():
    lines = (ROOT / 'slurm/pilot_axes_grid.tsv').read_text(encoding='utf8').splitlines()
    assert lines[0].split('\t') == grid.COLUMNS
    return [dict(zip(grid.COLUMNS, line.split('\t'))) for line in lines[1:]]


def test_checked_in_grid_is_up_to_date():
    assert (ROOT / 'slurm/pilot_axes_grid.tsv').read_text(encoding='utf8') == grid.render()


def test_grid_rows_are_valid_and_unique():
    rows = parsed_rows()
    assert [int(r['task']) for r in rows] == list(range(len(rows))) and len(rows) == 111
    assert len({(r['dataset'], r['cell'], r['seed']) for r in rows}) == len(rows)      # run folders never collide
    assert {r['seed'] for r in rows} == {'1', '2', '3'}
    for r in rows:
        assert '\t' not in r['params'] and r['cell'] and r['dataset'] in ('ugaritic', 'gothic')
        if r['axis'] == 'relatedness':
            expected = f"got-fin.control.seed{r['seed']}.cog" if r['known'] == 'fin' else f"got-{r['known']}.common.single.pairs_only.cog"
            assert r['dataset'] == 'gothic' and r['inc'] == 'auto' and r['cog_file'] == expected
        else:
            assert r['axis'] in AXES and r['dataset'] == 'ugaritic' and r['inc'] == '50'
            parse_apply(r['axis'], r['params'])                                        # parameters the harness accepts


def test_grid_cells_by_axis():
    cells = {}
    for r in parsed_rows():
        cells.setdefault(r['axis'], set()).add(r['cell'])
    assert len(cells['relatedness']) == 4 and len(cells['sign_values']) == 7 and 'known_fin' in cells['relatedness']
    assert len(cells['size']) == 4 and len(cells['damage']) == 22
    assert 'size_0.05' in cells['size'] and 'size_0.75' not in cells['size']     # the proposal's levels
    assert {'edge_marked_0.1', 'edge_unmarked_0.5', 'uniform_marked_0.3', 'contiguous_unmarked_0.5'} <= cells['damage']
    assert 'contiguous_marked_0.5' not in cells['damage']                        # that one is in the damage pilot
    assert 'contiguous_marked_0.1' not in cells['damage']                              # already in the damage pilot


def test_seeds45_grid_is_up_to_date_and_adds_new_runs_only():
    text = (ROOT / 'slurm/pilot_axes_seeds45_grid.tsv').read_text(encoding='utf8')
    assert text == grid.render_extra()
    rows = [dict(zip(grid.COLUMNS, line.split('\t'))) for line in text.splitlines()[1:]]
    assert [int(r['task']) for r in rows] == list(range(66)) and {r['seed'] for r in rows} == {'4', '5'}
    assert {r['axis'] for r in rows} == {'sign_values', 'damage'} and len({r['cell'] for r in rows}) == 33
    assert {'contiguous_marked_0.1', 'contiguous_marked_0.5', 'contiguous_marked_0.05', 'edge_marked_0.1'} <= {r['cell'] for r in rows}
    first = {(r['dataset'], r['cell'], r['seed']) for r in parsed_rows()}
    assert not first & {(r['dataset'], r['cell'], r['seed']) for r in rows}      # new run folders, nothing to overwrite
    for r in rows:
        parse_apply(r['axis'], r['params'])


def test_sbatch_script_syntax():
    for script in ('slurm/pilot_axes.sbatch', 'slurm/pilot_damage.sbatch'):
        assert subprocess.run(['bash', '-n', str(ROOT / script)]).returncode == 0


def _write_result(folder: Path, name: str, **fields):
    run = folder / name
    run.mkdir(parents=True)
    methods = {m: {'n_scored': 221, 'n_dropped': 0, 'n_pool': 4103, 'A@1': a1, 'A@10': 0.5, 'MRR': 0.4, 'floor_A@10': 0.0034}
               for m, a1 in (('neurodecipher', fields.pop('a1')), ('edit_distance', 0.6))}
    (run / 'result.json').write_text(json.dumps({'seed': 1, 'seconds': 10, 'methods': methods, **fields}))


def test_summarize_groups_by_dataset_axis_and_cell(tmp_path):
    old, new = tmp_path / 'damage_pilot', tmp_path / 'pilot_axes'
    _write_result(old, 'clean_seed1', cell='clean', rate=0.0, a1=0.6)                  # old format: no dataset, axis or level
    _write_result(old, 'clean_seed2', cell='clean', rate=0.0, a1=0.7)
    _write_result(old, 'contiguous_marked_0.1_seed1', cell='contiguous_marked_0.1', rate=0.1, a1=0.4)
    _write_result(new, 'ugaritic_sign_many_to_one_0.25_seed1', dataset='ugaritic', cell='sign_many_to_one_0.25', axis='sign_values', level=0.25, a1=0.5)
    _write_result(new, 'gothic_known_non_seed1', dataset='gothic', cell='known_non', axis='relatedness', level=1.0, a1=0.3)
    text = summ.summarize([old, new])
    assert '### ugaritic: damage' in text and '### ugaritic: sign_values' in text and '### gothic: relatedness' in text
    assert text.count('| clean | neurodecipher | 2 | 0.650 \u00b1 0.635 (0.071)') == 2   # t interval, 1 degree of freedom; repeated in both Ugaritic tables
    assert '| known_non | neurodecipher | 1 | 0.300 (n=1)' in text
    assert 'no result.json files' in summ.summarize([tmp_path / 'empty'])


def test_confidence_interval_and_tsv_input(tmp_path):
    assert summ.t_critical(2) == 4.303 and summ.t_critical(4) == 2.776 and summ.t_critical(100) == 1.96
    assert summ.fmt([0.5, 0.6, 0.7]) == '0.600 \u00b1 0.248 (0.100)'                     # 4.303 * 0.1 / sqrt(3)
    assert summ.fmt([0.5]) == '0.500 (n=1)'
    tsv = tmp_path / 'runs.tsv'
    header = ['cell', 'rate', 'seed', 'method', 'n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR', 'floor_A@10', 'seconds']
    lines = ['\t'.join(header)]
    for seed, a1 in ((1, 0.4), (2, 0.5), (3, 0.6)):
        for method in ('neurodecipher', 'edit_distance'):
            lines.append('\t'.join(['contiguous_marked_0.1', '0.1', str(seed), method, '221', '0', '4103', str(a1), '0.7', '0.5', '0.0034', '9']))
    tsv.write_text('\n'.join(lines) + '\n')
    text = summ.summarize([tsv])
    assert '### ugaritic: damage' in text and '| contiguous_marked_0.1 | neurodecipher | 3 | 0.500 \u00b1 0.248 (0.100)' in text


def test_tsv_with_dataset_and_axis_columns(tmp_path):
    tsv = tmp_path / 'runs.tsv'
    header = ['dataset', 'axis', 'cell', 'rate', 'seed', 'method', 'n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR', 'floor_A@10', 'seconds']
    lines = ['\t'.join(header)]
    for seed, a1 in ((1, 0.5), (2, 0.6)):
        lines.append('\t'.join(['ugaritic_text', 'segmentation', 'seg_ratio_0.5', '0.5', str(seed), 'edit_span', '100', '0', '2767', str(a1), '0.8', '0.6', '0.0036', '5']))
    tsv.write_text('\n'.join(lines) + '\n')
    text = summ.summarize([tsv])
    assert '### ugaritic_text: segmentation' in text and '| seg_ratio_0.5 | edit_span | 2 | 0.550 \u00b1 0.635 (0.071)' in text
