import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


grid = load('make_d27_grid', 'scripts/make_d27_grid.py')
writer = load('write_result_json', 'scripts/write_result_json.py')
summ = load('summarize_sweep', 'scripts/summarize_sweep.py')


def test_checked_in_grid_is_what_the_generator_writes():
    assert (ROOT / 'slurm/d27_sweep_grid.tsv').read_text(encoding='utf8') == grid.render()


def test_blocks_and_cells():
    rows = list(grid.rows())
    assert len(rows) == 700 and [r['task'] for r in rows] == list(range(700))
    by_version = {v: [r for r in rows if r['version'] == v] for v in grid.VERSIONS}
    assert {v: (r[0]['task'], r[-1]['task']) for v, r in by_version.items()} == {
        'uga_noisy': (0, 184), 'uga_noiseless': (185, 369), 'got_noisy': (370, 534), 'got_noiseless': (535, 699)}
    for version, vrows in by_version.items():
        axes = {a: len([r for r in vrows if r['axis'] == a]) for a in ('sign_values', 'damage', 'size')}
        assert axes == {'sign_values': 35, 'damage': 130, 'size': 20 if version.startswith('uga') else 0}
        assert len({(r['cell'], r['seed']) for r in vrows}) == len(vrows)
    first = rows[0]
    assert (first['cell'], first['axis'], first['seed'], first['train_file'], first['full_file']) == (
        'sign_bijective_1.0', 'sign_values', 1, 'uga-heb.small.no_spe.cog', 'uga-heb.no_spe.cog')
    assert {r['full_file'] for r in by_version['got_noisy'] + by_version['got_noiseless']} == {'got-non.lemma.full_noisy.cog'}
    assert by_version['got_noiseless'][0]['train_file'] == 'got-non.lemma.small_pairs_only.cog'


def test_cells_are_those_of_the_11_11_sweep():
    pilot = load('make_pilot_grid', 'scripts/make_pilot_grid.py')
    sweep = {(c['cell'], c['params']) for c in pilot.extra_seed_cells()}
    d27 = {(r['cell'], r['params']) for r in grid.rows() if r['version'] == 'got_noisy'}
    assert d27 == sweep and len(sweep) == 33


def fake_run(run, a1, unseen):
    run.mkdir(parents=True)
    (run / 'manifest.json').write_text(json.dumps({'axes': [], 'items_scored': 221}))
    ev = {'n_scored': 2182, 'n_dropped': 0, 'n_pool': 39451, 'A@1': a1, 'A@10': a1 + 0.1, 'MRR': a1 + 0.05, 'floor': {'A@10': 0.0003},
          'splits': {'unseen': {'A@1': unseen}, 'train_cognate': {'A@1': a1 + 0.2}}}
    (run / 'nd_eval.json').write_text(json.dumps(ev))
    (run / 'nd_eval_train.json').write_text(json.dumps({**ev, 'A@1': a1 + 0.1}))


def test_result_json_has_the_summarizer_format_and_the_extras(tmp_path):
    for seed, a1 in ((1, 0.4), (2, 0.6)):
        for cell, axis, level in (('clean', 'clean', 0.0), ('uniform_marked_0.1', 'damage', 0.1)):
            run = tmp_path / f'uga_noisy_{cell}_seed{seed}'
            fake_run(run, a1 - level, a1 - level - 0.05)
            writer.main([str(run), 'uga_noisy', cell, axis, 'rate=0.1', str(level), str(seed), '60'])
    result = json.loads((tmp_path / 'uga_noisy_uniform_marked_0.1_seed1' / 'result.json').read_text())
    nd = result['methods']['neurodecipher']
    assert result['dataset'] == 'uga_noisy' and result['training_pairs'] == 221
    assert abs(nd['A@1_unseen'] - 0.25) < 1e-9 and abs(nd['old_protocol_A@1'] - 0.4) < 1e-9 and 'A@1_train_cognate' in nd
    text = summ.summarize([str(tmp_path)])
    assert '### uga_noisy: damage' in text and '| clean | neurodecipher | 2 |' in text and '| uniform_marked_0.1 | neurodecipher | 2 |' in text
