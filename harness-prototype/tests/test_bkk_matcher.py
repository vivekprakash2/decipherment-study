import importlib.util
import random
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip('scipy')
ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('bkk_matcher', ROOT / 'adapters' / 'bkk_matcher.py')
bkk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bkk)


def plain(a, b, x, sa, ta):
    """Edit distance with unit insert/delete, and substitution free when x maps the two characters."""
    D = [[i + j if i * j == 0 else 0 for j in range(len(b) + 1)] for i in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            free = x[sa.index(a[i - 1]), ta.index(b[j - 1])]
            D[i][j] = min(D[i - 1][j] + 1, D[i][j - 1] + 1, D[i - 1][j - 1] + (0 if free else 1))
    return D[-1][-1]


def test_vectorised_edit_distance_agrees_with_the_plain_program():
    rng = random.Random(0)
    sa, ta = list('abcd░'), list('xyz')
    src_words = [''.join(rng.choice(sa) for _ in range(rng.randint(0, 7))) for _ in range(40)]
    tgt_words = [''.join(rng.choice(ta) for _ in range(rng.randint(1, 9))) for _ in range(30)]
    x = (np.random.default_rng(0).random((len(sa), len(ta))) < 0.3).astype(np.int8)
    src, sl = bkk.encode(src_words, sa)
    tgt, tl = bkk.encode(tgt_words, ta)
    got = bkk.edit_counts(src, sl, tgt, tl, x, budget=200)   # a small budget forces several chunks
    want = [[plain(a, b, x, sa, ta) for b in tgt_words] for a in src_words]
    assert got.tolist() == want


def test_alphabet_update_keeps_the_restricted_many_to_many_constraints():
    c = np.random.default_rng(1).random((7, 4))
    x = bkk.alphabet_update(c, 7)
    assert x.sum() == 7 and (x.sum(1) <= 2).all() and (x.sum(0) <= 2).all()
    # It is the optimum: here every column takes its two best rows, unless a row would be used three times (it cannot: rows <= 2).
    assert set(map(tuple, np.argwhere(bkk.alphabet_update(np.eye(3) * 5 + 0.1, 3)))) == {(0, 0), (1, 1), (2, 2)}


def test_an_alphabet_more_than_twice_the_other_raises_only_the_smaller_ones_cap():
    # One-to-many relabelling at 75% (2026-11-23): 50 Ugaritic signs against 23 Hebrew letters, so 50 mappings at 2 each cannot fit.
    assert bkk.caps(30, 23, 30) == (2, 2) and bkk.caps(10, 23, 23) == (3, 2) and bkk.caps(50, 23, 50) == (2, 3)
    x = bkk.alphabet_update(np.random.default_rng(2).random((50, 23)), 50)
    assert x.sum() == 50 and x.sum(1).max() <= 2 and x.sum(0).max() <= 3


def test_greedy_link_takes_the_cheapest_free_pairs():
    cost = np.array([[0.1, 0.2, 0.9], [0.15, 0.8, 0.3]])
    assert bkk.greedy_link(cost, 2) == [(0, 0), (1, 2)]


def test_matcher_deciphers_a_substitution_cipher():
    rng = random.Random(3)
    plain_alpha, cipher_alpha = 'abcdefgh', 'QRSTUVWX'
    key = dict(zip(plain_alpha, cipher_alpha))
    words = sorted({''.join(rng.choice(plain_alpha) for _ in range(rng.randint(3, 6))) for _ in range(60)})
    lost = sorted(''.join(key[c] for c in w) for w in words)
    best = bkk.matcher(lost, words, len(words), restarts=5, seed=1, matching='hungarian', log=lambda m: None)
    partner = {lost[u]: words[v] for u, v in best['pairs']}
    inverse = {v: k for k, v in key.items()}
    correct = sum(partner[w] == ''.join(inverse[c] for c in w) for w in lost)
    assert correct / len(lost) > 0.9
    ranked = bkk.rank(lost[:5], words, best['x'], best['src_alpha'], best['tgt_alpha'], top=3)
    assert sum(r[0] == ''.join(inverse[c] for c in w) for w, r in zip(lost[:5], ranked)) >= 4


def _load_script(name):
    s = importlib.util.spec_from_file_location(name, ROOT / 'scripts' / f'{name}.py')
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def test_the_grid_is_the_twin_of_the_ugaritic_noiseless_neurodecipher_runs():
    grid = _load_script('make_bkk_grid').rows()
    assert len(grid) == 190 and {r['version'] for r in grid} == {'uga_noiseless'} and {r['restarts'] for r in grid} == {'200'}
    nd = [l.split('\t') for l in (ROOT / 'slurm' / 'd27_sweep_grid.tsv').read_text(encoding='utf8').splitlines()[1:] if l]
    nd_names = {f'{c[1]}_{c[2]}_seed{c[6]}' for c in nd if c[1] == 'uga_noiseless'}
    assert {r['name'] for r in grid if r['sweep'] == 'd27_sweep'} == nd_names
    assert [r['task'] for r in grid] == [str(i) for i in range(190)]
    assert (ROOT / 'slurm' / 'bkk_grid.tsv').read_text(encoding='utf8').count('\n') == 191   # the committed grid is up to date


def test_result_json_carries_the_scores_and_the_restart_objectives(tmp_path):
    import json
    run = tmp_path / 'run'
    run.mkdir()
    (run / 'manifest.json').write_text(json.dumps({'axes': [], 'items_scored': 221}))
    ev = {'n_scored': 3, 'n_dropped': 0, 'n_pool': 9, 'A@1': 0.5, 'A@10': 0.7, 'MRR': 0.6, 'floor': {'A@10': 0.1},
          'splits': {'unseen': {'A@1': 0.4}}}
    (run / 'bkk_eval.json').write_text(json.dumps(ev))
    (run / 'bkk_eval_train.json').write_text(json.dumps({**ev, 'A@1': 0.9}))
    (run / 'bkk_info.json').write_text(json.dumps({'restarts': 2, 'best_restart': 1, 'objective': 1.5, 'train_matching_accuracy': 0.8, 'tau': 1.0,
                                                   'num_pairs': 221, 'alphabet_matching': ['a>b'],
                                                   'history': [{'objective': 2.0}, {'objective': 1.5}]}))
    wbr = _load_script('write_bkk_result')
    r = wbr.build(run, 'zero_corruption', 'uga_noiseless_seed1', 'uga_noiseless', 'clean', 'clean', 'none', '0', '1', 60)
    m = r['methods']['bkk_matcher']
    assert m['A@1'] == 0.5 and m['A@1_unseen'] == 0.4 and m['old_protocol_A@1'] == 0.9 and m['objectives'] == [1.5, 2.0]
    assert r['level'] == 0.0 and r['seed'] == 1


def test_results_table_puts_bkk_beside_its_neurodecipher_twin(tmp_path):
    import gzip
    import json
    rt = _load_script('results_table')
    nd, bk = tmp_path / 'd27_sweep' / 'uga_noiseless_size_0.5_seed1', tmp_path / 'bkk' / 'd27_sweep' / 'uga_noiseless_size_0.5_seed1'
    nd.mkdir(parents=True)
    bk.mkdir(parents=True)
    base = {'dataset': 'uga_noiseless', 'cell': 'size_0.5', 'axis': 'size', 'params': 'keep_fraction=0.5', 'level': 0.5, 'seed': 1}
    ev = {'n_scored': 2, 'n_dropped': 0, 'n_pool': 9, 'A@1': 0.5, 'A@10': 1.0, 'MRR': 0.75, 'floor': {'A@10': 0.1}}
    (nd / 'result.json').write_text(json.dumps(base))
    (nd / 'nd_eval.json').write_text(json.dumps(ev))
    with gzip.open(nd / 'words.tsv.gz', 'wt', encoding='utf8') as f:
        f.write('kept\tform\toriginal\n1\tab\tab\n0\t\tcd\n')
    (bk / 'result.json').write_text(json.dumps({**base, 'bkk_version': '988f37a1', 'methods': {'bkk_matcher': {'train_matching_accuracy': 0.8}}}))
    (bk / 'bkk_eval.json').write_text(json.dumps({**ev, 'A@1': 0.25}))
    (bk / 'bkk_eval_train.json').write_text(json.dumps({**ev, 'A@1': 0.9}))
    rows = {r['method']: r for r in rt.table(tmp_path, ['d27_sweep'])}
    assert set(rows) == {'neurodecipher', 'bkk_matcher'}
    b = rows['bkk_matcher']
    assert (b['sweep'], b['run'], b['A@1'], b['old_A@1']) == ('d27_sweep', 'uga_noiseless_size_0.5_seed1', 0.25, 0.9)
    assert b['words_changed'] == 0.5 and b['bkk_version'] == '988f37a1' and b['train_matching_accuracy'] == 0.8
    assert rows['neurodecipher'].get('train_matching_accuracy') is None
