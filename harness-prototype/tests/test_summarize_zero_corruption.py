import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location('szc', Path(__file__).resolve().parents[1] / 'scripts/summarize_zero_corruption.py')
szc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(szc)


def result(a1, n=10, pool=100):
    return {'n_scored': n, 'n_pool': pool, 'A@1': a1, 'A@10': a1 + 0.1, 'MRR': a1 + 0.05, 'floor': {'A@10': 0.01}}


def write(base, version, seed, nd, ed=None, old=None):
    run = base / f'{version}_seed{seed}'
    run.mkdir(parents=True)
    (run / 'nd_eval.json').write_text(json.dumps(nd))
    if ed:
        (run / 'edit_eval.json').write_text(json.dumps(ed))
    if old:
        (run / 'nd_eval_train.json').write_text(json.dumps(old))
    (run / 'result.json').write_text('{}')


def test_summary_covers_finished_runs_and_splits(tmp_path, capsys):
    for seed, a1 in ((1, 0.5), (2, 0.7)):
        nd = {**result(a1, 2182, 39451), 'splits': {'train_cognate': result(a1 + 0.2, 221, 39451), 'unseen': result(a1 - 0.1, 1961, 39451)}}
        write(tmp_path, 'uga_noisy', seed, nd, ed=result(0.1), old=result(a1, 221, 4103))
    write(tmp_path, 'got_noiseless', 1, result(0.5, 866, 1093))
    (tmp_path / 'got_noisy_seed1').mkdir()  # started but not finished: ignored
    szc.main([str(tmp_path)])
    out = capsys.readouterr().out
    assert '| Ugaritic-Hebrew, noisy | 2 | 2182 | 39451 | 0.600 (sd 0.141)' in out
    assert '| Gothic-Old Norse, noiseless | 1 | 866 | 1093 | 0.500 |' in out
    assert '| Gothic-Old Norse, noisy | 0 |' in out and '| Ugaritic-Hebrew, noiseless | 0 |' in out
    assert '| train_cognate | 221 | 0.800 (sd 0.141)' in out and '| old protocol (training words and pool) | 221 |' in out
