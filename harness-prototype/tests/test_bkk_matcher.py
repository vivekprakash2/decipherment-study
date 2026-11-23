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
