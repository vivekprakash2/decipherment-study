"""The segmentation front-end: chunks become a word list, and a gold token is scored from its chunk's ranking."""
import csv
import gzip
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from harness import evaluate, text  # noqa: E402
from harness.evaluate import chance_floor  # noqa: E402
from harness.rundir import read_items  # noqa: E402
from harness.text_wordlist import build_run, chunk_items, merged_share, read_chunk_map, score_run, token_table  # noqa: E402


def _load(name, relative='scripts'):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative / f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_dataset():
    return _load('test_text', 'tests').make_dataset()


grid = _load('make_segmentation_grid')
writer = _load('write_segmentation_result')
runs = _load('segmentation_runs')
wrj = _load('write_result_json')
table = _load('results_table')


def test_distinct_chunks_union_their_gold_and_round_trip(tmp_path):
    lines = [
        text.TextLine('A', '1', ['ab', 'cd'], [frozenset({'ab'}), frozenset({'cd'})]),
        text.TextLine('A', '2', ['ab', 'cd'], [frozenset({'ab', 'xx'}), frozenset()]),
    ]
    ds = text.TextDataset('lost', 'known', lines, ['ab', 'cd', 'xx'])
    out = build_run(ds, 0.0, 0, tmp_path / 'run')   # two copies of the chunk "abcd", one per line
    items = read_items(out)['kept']
    assert [it.form for it in items] == ['abcd']
    assert items[0].gold == frozenset({'ab', 'cd', 'xx'})
    assert read_chunk_map(out) == {0: 0, 1: 0}
    again = read_items(out)['kept']
    assert [(it.id, it.form, it.gold) for it in again] == [(it.id, it.form, it.gold) for it in items]


def test_initial_and_any_rules_and_the_scaled_floor(tmp_path):
    ds = make_dataset()
    out = build_run(ds, 0.0, 0, tmp_path / 'run')   # chunks abcdef, ghij, klmnop; five gold tokens
    assert [it.form for it in read_items(out)['kept']] == ['abcdef', 'ghij', 'klmnop']
    manifest = json.loads((out / 'manifest.json').read_text())
    assert manifest['initial_share'] == 2 / 5          # ab and kl start their chunk; the cap is not involved
    assert manifest['words_changed'] == 1.0            # no gold token is a chunk of its own once every space is gone
    assert manifest['chunks_withheld'] == 0 and manifest['axes'][0]['join_lines'] is False
    pred = out / 'nd_preds.tsv'
    pred.write_text('0\tab\tzz\tcde\n1\tij\n2\top\n')
    initial = score_run(out, pred, 'initial')
    any_rule = score_run(out, pred, 'any')
    # Chunk-initial: only ab (rank 1) and kl (absent) can score. Anywhere: ab 1, cde 3, ij 1, kl miss, op 1.
    assert initial['n_scored'] == 5 and initial['n_dropped'] == 3
    assert initial['A@1'] == 1 / 5 and initial['A@10'] == 1 / 5 and abs(initial['MRR'] - 1 / 5) < 1e-9
    assert any_rule['n_dropped'] == 0 and any_rule['A@1'] == 3 / 5 and any_rule['A@10'] == 4 / 5
    assert abs(any_rule['MRR'] - (1 + 1 / 3 + 1 + 1) / 5) < 1e-9
    raw = chance_floor(initial['n_pool'], [1, 1], initial['max_list_len'])
    assert abs(initial['floor']['A@10'] - raw['A@10'] * 2 / 5) < 1e-9
    assert abs(any_rule['floor']['A@10'] - chance_floor(7, [1, 2, 1, 1, 1], any_rule['max_list_len'])['A@10']) < 1e-9
    # The chunk-type score credits the union, so every chunk is a hit at rank 1. A token does not inherit a sibling's cognate:
    # kl is a miss even though op, in the same chunk, is rank 1.
    assert evaluate.evaluate(out, pred)['A@1'] == 1.0
    assert token_table(out)[1].split('\t')[7:9] == ['1', 'ab']   # token ab, the first gold token


def test_gold_chunks_only_drops_strings_with_no_gold_and_the_score_stays(tmp_path):
    ds = make_dataset()
    every = build_run(ds, 1.0, 0, tmp_path / 'every')
    gold = build_run(ds, 1.0, 0, tmp_path / 'gold', gold_only=True)
    assert [it.form for it in read_items(every)['kept']] == ['ab', 'cde', 'f', 'gh', 'ij', 'kl', 'mn', 'op']
    assert [it.form for it in read_items(gold)['kept']] == ['ab', 'cde', 'ij', 'kl', 'op']
    manifest = json.loads((gold / 'manifest.json').read_text())
    assert manifest['gold_chunks_only'] is True and manifest['chunks_no_gold'] == 3 and manifest['items'] == 5
    assert manifest['initial_share'] == json.loads((every / 'manifest.json').read_text())['initial_share'] == 1.0
    assert manifest['words_changed'] == 0.0            # fully segmented: every gold token is its own chunk
    # f, gh and mn have no gold, so leaving them out of the training list does not change a token's score.
    for run in (every, gold):
        lines = [f'{it.id}\t{it.form}' for it in read_items(run)['kept']]
        (run / 'nd_preds.tsv').write_text('\n'.join(lines) + '\n')
    assert score_run(gold, gold / 'nd_preds.tsv', 'initial')['A@1'] == score_run(every, every / 'nd_preds.tsv', 'initial')['A@1'] == 1.0
    assert read_chunk_map(gold)[2] is None   # the chunk "f" is not an item


def test_words_changed_counts_gold_tokens_merged_with_a_neighbour():
    tokens = [text.Token(0, 0, 0, 2, 'ab', frozenset({'ab'})), text.Token(1, 1, 0, 2, 'cd', frozenset({'cd'})),
              text.Token(2, 1, 2, 4, 'ef', frozenset({'ef'}))]
    assert merged_share(['ab', 'cdef'], tokens) == 2 / 3   # cd and ef now sit in "cdef"; ab still stands alone
    assert merged_share({0: 'ab', 1: 'cdef'}, tokens) == 2 / 3
    assert merged_share([], []) == 0.0


def test_long_chunks_are_withheld_and_their_tokens_are_misses(tmp_path):
    out = build_run(make_dataset(), 0.0, 0, tmp_path / 'run', max_chunk_chars=5)   # only ghij (4 letters) is kept
    assert [it.form for it in read_items(out)['kept']] == ['ghij']
    assert json.loads((out / 'manifest.json').read_text())['chunks_withheld'] == 2
    assert json.loads((out / 'manifest.json').read_text())['initial_share'] == 2 / 5
    pred = tmp_path / 'pred.tsv'
    pred.write_text('0\tij\n')
    any_rule = score_run(out, pred, 'any')
    initial = score_run(out, pred, 'initial')
    assert any_rule['A@1'] == 1 / 5 and any_rule['n_dropped'] == 4    # ij sits inside the one kept chunk
    assert initial['A@1'] == 0.0 and initial['n_dropped'] == 5        # ij does not start it, and the chunk-initial tokens were withheld
    assert chunk_items(['ab', 'abcdef'], [], 5)[1] == [(0, 0, 'ab', False), (1, None, 'abcdef', True)]


def test_grid_keeps_the_submitted_rows_and_adds_the_gold_chunk_versions():
    assert (ROOT / 'slurm' / 'segmentation_grid.tsv').read_text(encoding='utf8') == grid.render()
    rows = grid.rows()
    names = [f"{r['version']}_{r['cell']}_seed{r['seed']}" for r in rows]
    assert len(names) == len(set(names)) == 80
    assert [int(r['task']) for r in rows] == list(range(80))
    assert rows[0]['version'] == 'uga_text' and rows[0]['cell'] == 'seg_ratio_1.0' and rows[0]['seed'] == '1'
    assert rows[20]['version'] == 'uga_text' and rows[20]['ratio'] == '0.0' and rows[20]['seed'] == '1'
    # Tasks 0-29 are the rows already submitted: all of Ugaritic, then Gothic only at full segmentation.
    assert [r['version'] for r in rows[:25]] == ['uga_text'] * 25
    assert [(r['version'], r['ratio'], r['seed']) for r in rows[25:30]] == [
        ('got_text_lemma', '1.0', seed) for seed in ('1', '2', '3', '4', '5')]
    assert rows[30]['version'] == 'uga_text_gold' and rows[30]['task'] == '30' and rows[54]['ratio'] == '0.0'
    assert rows[55]['version'] == 'got_text_lemma_gold' and rows[79]['ratio'] == '0.0' and rows[79]['seed'] == '5'
    assert not any(r['version'] == 'got_text_lemma' and r['ratio'] != '1.0' for r in rows)
    assert {r['seed'] for r in rows} == {'1', '2', '3', '4', '5'}
    assert len(runs.select(rows, 3, None)) == 48
    assert {r['seed'] for r in runs.select(rows, 3, None)} == {'1', '2', '3'}
    assert len(runs.select(rows, 5, None)) == 80
    assert [r['task'] for r in runs.select(rows, 5, '20,45')] == ['20', '45']


def test_result_writer_publishes_both_rules_and_does_not_overwrite(tmp_path):
    run = build_run(make_dataset(), 0.0, 0, tmp_path / 'run')
    pred = run / 'nd_preds.tsv'
    pred.write_text('0\tab\tzz\tcde\n1\tij\n2\top\n')
    (run / 'edit_preds.tsv').write_text('0\tab\n1\tij\n2\tkl\n')
    for rule, name in (('initial', 'nd_eval.json'), ('any', 'nd_eval_any.json')):
        (run / name).write_text(json.dumps(score_run(run, pred, rule)))
    (run / 'nd_eval_types.json').write_text(json.dumps(evaluate.evaluate(run, pred)))
    (run / 'edit_eval.json').write_text(json.dumps(score_run(run, run / 'edit_preds.tsv', 'initial')))
    (run / 'edit_eval_any.json').write_text(json.dumps(score_run(run, run / 'edit_preds.tsv', 'any')))
    (run / 'edit_eval_types.json').write_text(json.dumps(evaluate.evaluate(run, run / 'edit_preds.tsv')))
    dest = tmp_path / 'results' / 'uga_text_seg_ratio_0.0_seed1'
    code = writer.main([str(run), str(dest), 'uga_text', 'seg_ratio_0.0', 'ratio=0.0', '0.0', '1', '12'])
    result = json.loads((dest / 'result.json').read_text())
    assert code == 0 and result['axis'] == 'segmentation' and result['level'] == 0.0 and result['initial_share'] == 2 / 5
    assert result['gold_chunks_only'] is False and result['items'] == 3 and result['words_changed'] == 1.0
    assert result['methods']['neurodecipher']['A@1'] == 1 / 5
    assert result['methods']['neurodecipher']['any_A@1'] == 3 / 5
    assert result['methods']['neurodecipher']['type_A@1'] == 1.0
    assert result['methods']['edit_distance']['distance'] == 'levenshtein'
    assert (dest / 'words.tsv.gz').exists() and (dest / 'result.json').stat().st_mtime >= (dest / 'nd_eval.json').stat().st_mtime
    assert writer.main([str(run), str(dest), 'uga_text', 'seg_ratio_0.0', 'ratio=0.0', '0.0', '1', '99']) == 1
    assert json.loads((dest / 'result.json').read_text())['seconds'] == 12
    words = list(csv.DictReader(gzip.open(dest / 'words.tsv.gz', 'rt', encoding='utf8'), delimiter='\t'))
    assert words[0]['form'] == 'ab' and words[0]['nd_rank'] == '1' and words[3]['withheld'] == '0'
    rows = table.rows_of('segmentation', dest)
    assert [(r['method'], r['language'], r['noise'], r['A@1'], r['any_A@1'], r['type_A@1'], r['initial_share'], r['words_changed'])
            for r in rows] == [
        ('neurodecipher', 'ugaritic', 'text', 1 / 5, 3 / 5, 1.0, 2 / 5, 1.0),
        ('edit_distance', 'ugaritic', 'text', 2 / 5, 3 / 5, 1.0, 2 / 5, 1.0)]
    result['dataset'] = 'uga_text_gold'
    (dest / 'result.json').write_text(json.dumps(result))
    assert table.rows_of('segmentation', dest)[0]['noise'] == 'text_gold'


def test_backfill_adds_words_changed_to_older_results_from_their_run_folders(tmp_path):
    results, runs = tmp_path / 'results', tmp_path / 'runs'
    build_run(make_dataset(), 0.0, 0, runs / 'old_ratio_0.0')
    build_run(make_dataset(), 1.0, 0, runs / 'old_ratio_1.0')
    for name, extra in (('old_ratio_0.0', {}), ('old_ratio_1.0', {}), ('new', {'words_changed': 0.25}), ('orphan', {})):
        (results / name).mkdir(parents=True)
        (results / name / 'result.json').write_text(json.dumps({'axis': 'segmentation', 'seed': 1, **extra}))
    assert writer.main(['backfill', '--results', str(results), '--runs', str(runs)]) == 1   # orphan has no run folder
    read = {name: json.loads((results / name / 'result.json').read_text()) for name in ('old_ratio_0.0', 'old_ratio_1.0', 'new', 'orphan')}
    assert read['old_ratio_0.0'] == {'axis': 'segmentation', 'seed': 1, 'words_changed': 1.0}
    assert read['old_ratio_1.0']['words_changed'] == 0.0
    assert read['new']['words_changed'] == 0.25 and 'words_changed' not in read['orphan']


def test_figures_keep_each_text_on_its_own_panel(tmp_path):
    pytest = __import__('pytest')
    pytest.importorskip('matplotlib')
    plot = _load('plot_sweep')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    header = 'dataset\taxis\tcell\trate\tseed\tmethod\tn_scored\tn_dropped\tn_pool\tA@1\tA@10\tMRR\tfloor_A@10\tseconds'
    rows = [header]
    for dataset, a1 in (('ugaritic_text', '0.6'), ('gothic_text_lemma', '0.4')):
        rows.append(f'{dataset}\tsegmentation\tseg_ratio_1.0\t1.0\t1\tedit_span\t10\t0\t5\t{a1}\t0.8\t0.7\t0.01\t1')
    tsv = tmp_path / 'runs.tsv'
    tsv.write_text('\n'.join(rows) + '\n', encoding='utf8')
    assert plot.segmentation_figure(plt, plot.summ.load([tsv]), tmp_path / 'segmentation')
    for dataset, level in (('uga_text', 1.0), ('got_text_lemma', 0.5)):
        folder = tmp_path / 'results' / f'{dataset}_x_seed1'
        folder.mkdir(parents=True)
        (folder / 'result.json').write_text(json.dumps({
            'dataset': dataset, 'cell': f'seg_ratio_{level}', 'axis': 'segmentation', 'level': level, 'seed': 1,
            'initial_share': level, 'methods': {
                'neurodecipher': {'A@1': 0.2, 'A@10': 0.4, 'MRR': 0.3, 'floor_A@10': 0.01, 'any_A@1': 0.3},
                'edit_distance': {'A@1': 0.5, 'A@10': 0.6, 'MRR': 0.55, 'floor_A@10': 0.01, 'any_A@1': 0.55}}}))
    assert plot.segmentation_nd_figure(plt, plot.summ.load([tmp_path / 'results']), tmp_path / 'segmentation_nd')
    assert (tmp_path / 'segmentation.png').exists() and (tmp_path / 'segmentation_nd.pdf').exists()


def test_runner_dry_run_passes_the_account_the_constraint_and_the_time(capsys, monkeypatch):
    # Task 30 has a result on main now; treat it as missing so there is something to submit.
    monkeypatch.setattr(runs, 'finished', lambda row: False)
    code = runs.main(['submit', '--dry-run', '--max-seed', '1', '--tasks', '30',
                      '--account', 'coc', '--constraint', 'gpu-a40|gpu-a100', '--time', '03:00:00'])
    out = capsys.readouterr().out
    assert code == 0
    assert '--account=coc' in out and '--constraint=gpu-a40|gpu-a100' in out and '--time=03:00:00' in out
    assert 'slurm/segmentation.sbatch' in out


def test_segmentation_files_do_not_change_the_team_code_version():
    # The word-list sweeps hash harness/ and slurm/. These files are excluded, so that hash stays the one recorded for the team split.
    assert wrj.code_version() == 'a562d3c2'
