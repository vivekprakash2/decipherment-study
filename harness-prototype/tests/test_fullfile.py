import json

import pytest

from harness import cli, corruption as C, fullfile
from harness.dataset import read_cog
from harness.evaluate import evaluate
from harness.rundir import read_items, read_vocab

# The full file has six lost words with a cognate, one without, and a pool of nine known words.
FULL = """lost\tknown
abcd\tabcx
efgh\tefgx|zzzz
ijkl\tijkx
mnop\tmnox
qrst\tqrsx
uvwy\tuvwx
nopq\t_
_\tfiller1
_\tfiller2
"""

# The small file pairs two of those words (with a subset of the gold), lists one cognate word as unpaired, and one unpaired word.
SMALL = """lost\tknown
abcd\tabcx
efgh\tefgx
ijkl\t_
nopq\t_
_\tijkx
_\tfiller1
"""


@pytest.fixture
def datasets(tmp_path):
    (tmp_path / 'full.cog').write_text(FULL, encoding='utf8')
    (tmp_path / 'small.cog').write_text(SMALL, encoding='utf8')
    return (read_cog(tmp_path / 'small.cog', 'lost', 'known'), read_cog(tmp_path / 'full.cog', 'lost', 'known'),
            tmp_path)


def test_splits_label_each_scored_word(datasets):
    small, full, _ = datasets
    run = fullfile.build(small, full, [], seed=0)
    by_word = {it.original: run.splits[it.id] for it in full.items if it.gold}
    assert by_word == {'abcd': 'train_cognate', 'efgh': 'train_cognate', 'ijkl': 'train_other',
                       'mnop': 'unseen', 'qrst': 'unseen', 'uvwy': 'unseen'}
    assert len(run.train.items) == 4 and len(run.evaluation.items) == 7


def test_train_and_evaluation_share_one_corrupted_form_per_word(datasets):
    small, full, _ = datasets
    run = fullfile.build(small, full, [('damage', dict(rate=0.4, pattern='uniform', marked=True))], seed=3)
    eval_form = {it.original: it.form for it in run.evaluation.items}
    assert any(it.form != it.original for it in run.evaluation.items)
    for it in run.train.items:
        assert it.form == eval_form[it.original]
    # The training file keeps the small file's pairing, not the full file's.
    assert {it.original: it.gold for it in run.train.items}['efgh'] == {'efgx'}


def test_damage_that_erases_a_word_removes_it_from_both(datasets):
    small, full, _ = datasets
    run = fullfile.build(small, full, [('damage', dict(rate=1.0, pattern='uniform', marked=False))], seed=0)
    assert run.train.items == [] and run.evaluation.items == []


def test_size_thins_training_only(datasets):
    small, full, _ = datasets
    run = fullfile.build(small, full, [('size', dict(keep_fraction=0.5))], seed=1)
    assert len(run.train.items) == 2
    assert len(run.evaluation.items) == len(full.items) and run.evaluation.excluded == frozenset()
    trained = {it.original for it in run.train.items}
    for it in full.items:
        if it.gold:
            expected = 'unseen' if it.original not in trained else (
                'train_cognate' if it.original in {'abcd', 'efgh'} else 'train_other')
            assert run.splits[it.id] == expected


def test_sign_values_use_one_mapping_for_training_and_scoring(datasets):
    small, full, _ = datasets
    run = fullfile.build(small, full, [('sign_values', dict(mode='many_to_one', fraction=0.5))], seed=2)
    eval_form = {it.original: it.form for it in run.evaluation.items}
    assert all(it.form == eval_form[it.original] for it in run.train.items)
    assert run.stats[0]['applied_to'] == 'full file'


def test_small_file_must_be_inside_the_full_file(datasets, tmp_path):
    small, full, _ = datasets
    (tmp_path / 'bad.cog').write_text('lost\tknown\nabcd\tsomething_else\n', encoding='utf8')
    bad = read_cog(tmp_path / 'bad.cog', 'lost', 'known')
    with pytest.raises(ValueError):
        fullfile.build(bad, full, [], seed=0)


def test_cli_writes_training_and_scoring_run_directories(datasets):
    _, _, tmp = datasets
    out = tmp / 'run'
    cli.main(['corrupt', '--cog', str(tmp / 'small.cog'), '--score-cog', str(tmp / 'full.cog'), '--lost', 'lost',
              '--known', 'known', '--apply', 'damage', 'rate=0.2,pattern=contiguous,marked=true', '--seed', '1',
              '--out', str(out)])
    assert len(read_items(out)['kept']) <= 4 and len(read_vocab(out)) == 4  # Training pool: the small file's known words.
    assert len(read_vocab(out / 'eval')) == 9  # Scoring pool: the full file's.
    manifest = json.loads((out / 'manifest.json').read_text())
    assert manifest['score_run_dir'] == 'eval' and manifest['score_splits']['unseen'] == 3
    assert set(fullfile.read_splits(out / 'eval').values()) <= set(fullfile.SPLITS)


def test_evaluate_by_split(datasets):
    _, _, tmp = datasets
    out = tmp / 'run'
    cli.main(['corrupt', '--cog', str(tmp / 'small.cog'), '--score-cog', str(tmp / 'full.cog'), '--lost', 'lost',
              '--known', 'known', '--out', str(out)])
    items = read_items(out / 'eval')['kept']
    # A perfect predictor for the training words and a wrong one for everything else.
    with (tmp / 'preds.tsv').open('w') as f:
        for it in items:
            if it.original in ('abcd', 'efgh', 'ijkl'):
                f.write(f'{it.id}\t' + sorted(it.gold)[0] + '\n')
            else:
                f.write(f'{it.id}\tfiller1\n')
    everything = evaluate(out / 'eval', tmp / 'preds.tsv')
    assert everything['n_scored'] == 6 and everything['A@1'] == pytest.approx(3 / 6)
    by = {s: evaluate(out / 'eval', tmp / 'preds.tsv', split=s) for s in fullfile.SPLITS}
    assert by['train_cognate']['A@1'] == 1.0 and by['train_other']['A@1'] == 1.0 and by['unseen']['A@1'] == 0.0
    assert [by[s]['n_scored'] for s in fullfile.SPLITS] == [2, 1, 3]
