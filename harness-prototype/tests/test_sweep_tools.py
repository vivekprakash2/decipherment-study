import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


status = _load('sweep_status')
collect = _load('collect_results')


def write_result(folder, name, methods=('neurodecipher', 'edit_distance'), **extra):
    result = {'dataset': 'ugaritic', 'cell': extra.get('cell', 'x'), 'axis': extra.get('axis', 'damage'), 'level': extra.get('level', 0.1),
              'seed': extra.get('seed', 1), 'methods': {m: {'A@1': 0.5, 'A@10': 0.7, 'MRR': 0.6, 'floor_A@10': 0.003} for m in methods}}
    path = Path(folder) / name / 'result.json'
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(result))


def test_task_ranges_round_trip():
    assert status.parse_tasks('9-11,15') == [9, 10, 11, 15]
    assert status.compress([9, 10, 11, 15]) == '9-11,15'
    assert status.compress([]) == ''
    assert status.parse_tasks(status.compress([1, 2, 4, 7, 8])) == [1, 2, 4, 7, 8]


def test_task_steps_and_seed_shares_cover_the_scope_exactly_once():
    assert status.parse_tasks('9-29:3') == [9, 12, 15, 18, 21, 24, 27]
    rows = status.read_grid(ROOT / 'slurm/pilot_axes_grid.tsv')
    shares = [status.parse_tasks(spec) for spec in ('9-29:3,42-107:3', '10-29:3,43-107:3', '11-29:3,44-107:3')]
    assert sorted(t for share in shares for t in share) == status.parse_tasks(status.DEFAULT_TASKS)
    assert [len(share) for share in shares] == [29, 29, 29]
    for seed, share in zip('123', shares):
        assert {rows[t]['seed'] for t in share} == {seed}


def test_default_scope_is_the_87_ugaritic_sign_and_damage_runs():
    rows = status.read_grid(ROOT / 'slurm/pilot_axes_grid.tsv')
    tasks = set(status.parse_tasks(status.DEFAULT_TASKS))
    chosen = [r for r in rows if int(r['task']) in tasks]
    assert len(chosen) == 87
    assert {r['dataset'] for r in chosen} == {'ugaritic'}
    assert {r['axis'] for r in chosen} == {'sign_values', 'damage'}


def test_status_counts_finished_and_missing_runs(tmp_path):
    rows = status.read_grid(ROOT / 'slurm/pilot_axes_grid.tsv')
    first, second = rows[9], rows[10]
    write_result(tmp_path / 'results', f"{first['dataset']}_{first['cell']}_seed{first['seed']}")
    write_result(tmp_path / 'runs', f"{second['dataset']}_{second['cell']}_seed{second['seed']}", methods=('edit_distance',))  # no NeuroDecipher yet
    done, missing = status.status(rows, [9, 10, 11], [tmp_path / 'results', tmp_path / 'runs'])
    assert [r['task'] for r in done] == ['9']
    assert [r['task'] for r in missing] == ['10', '11']


def test_collect_copies_only_results_with_a_neurodecipher_score(tmp_path):
    write_result(tmp_path / 'runs', 'good')
    write_result(tmp_path / 'runs', 'partial', methods=('edit_distance',))
    (tmp_path / 'runs' / 'broken').mkdir()
    (tmp_path / 'runs' / 'broken' / 'result.json').write_text('{')
    copied, skipped = collect.collect(tmp_path / 'runs', tmp_path / 'results')
    assert copied == ['good']
    assert {name for name, _ in skipped} == {'partial', 'broken'}
    assert (tmp_path / 'results' / 'good' / 'result.json').exists()
    assert not (tmp_path / 'results' / 'partial').exists()


def test_figures_are_written_from_result_folders(tmp_path):
    pytest.importorskip('matplotlib')
    plot = _load('plot_sweep')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    results = tmp_path / 'results'
    for seed in (1, 2, 3):
        write_result(results, f'ugaritic_contiguous_unmarked_0.1_seed{seed}', cell='contiguous_unmarked_0.1', level=0.1, seed=seed)
        write_result(results, f'ugaritic_sign_many_to_one_0.25_seed{seed}', cell='sign_many_to_one_0.25', axis='sign_values', level=0.25, seed=seed)
        write_result(results, f'ugaritic_sign_bijective_1.0_seed{seed}', cell='sign_bijective_1.0', axis='sign_values', level=1.0, seed=seed)
    cells = plot.summ.load([results])
    out = tmp_path / 'figs'
    assert plot.damage_figure(plt, cells, ['neurodecipher', 'edit_distance'], 'A@1', out / 'damage_a1')
    assert plot.sign_figure(plt, cells, ['neurodecipher', 'edit_distance'], 'A@1', out / 'sign_a1')
    assert (out / 'damage_a1.png').exists() and (out / 'sign_a1.pdf').exists()
    mean, half = plot.mean_ci([0.5, 0.5, 0.5])
    assert mean == 0.5 and half == 0.0


def test_status_reports_code_versions_and_gpus(tmp_path, capsys):
    rows = status.read_grid(ROOT / 'slurm/pilot_axes_grid.tsv')
    for task, commit in ((9, 'aaa1111'), (10, 'bbb2222')):
        row = rows[task]
        name = f"{row['dataset']}_{row['cell']}_seed{row['seed']}"
        write_result(tmp_path / 'results', name)
        path = tmp_path / 'results' / name / 'result.json'
        result = json.loads(path.read_text())
        result.update({'code_commit': 'x' + commit, 'code_version': commit, 'gpu': 'NVIDIA A40'})
        path.write_text(json.dumps(result))
    code = status.main(['--tasks', '9-11', '--results', str(tmp_path / 'results'), '--runs', str(tmp_path / 'none')])
    out = capsys.readouterr().out
    assert code == 1 and '2 of 3 tasks finished' in out
    assert 'aaa1111 (1 runs)' in out and 'NVIDIA A40 (2 runs)' in out and 'more than one code version' in out
    assert 'sbatch --array=11 ' in out


def test_resubmitting_skips_runs_that_already_have_a_neurodecipher_result(tmp_path):
    import subprocess
    rows = status.read_grid(ROOT / 'slurm/pilot_axes_grid.tsv')
    row = rows[9]
    name = f"{row['dataset']}_{row['cell']}_seed{row['seed']}"
    write_result(tmp_path / 'runs', name)
    marker = tmp_path / 'runs' / name / 'keep.txt'
    marker.write_text('untouched')
    import os
    env = dict(os.environ, HOME=str(tmp_path), SLURM_SUBMIT_DIR=str(ROOT), SLURM_ARRAY_TASK_ID='9', SWEEP_BASE=str(tmp_path / 'runs'),
               PYTHON=sys.executable, CS7650_ENV=str(Path(sys.executable).parent.parent))
    done = subprocess.run(['bash', str(ROOT / 'slurm/pilot_axes.sbatch')], env=env, capture_output=True, text=True)
    assert done.returncode == 0 and 'already done, skipping' in done.stdout
    assert marker.read_text() == 'untouched'          # the run folder was not rebuilt
