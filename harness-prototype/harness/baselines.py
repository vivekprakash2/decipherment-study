"""Trivial reference predictors, used to sanity-check the harness before a real method is plugged in.

  random -- shuffles the candidate pool. Should land on the chance floor.
  edit   -- ranks the pool by Levenshtein distance to the corrupted lost word. It treats the two
            alphabets as the same, which transliterated Ugaritic-Hebrew mostly allows. It is NOT a
            decipherment method and it cannot see through sign relabeling. It exists so damage
            curves have something to move.
"""
from __future__ import annotations

import heapq
import random
from pathlib import Path

from .rundir import read_items, read_vocab


try:  # rapidfuzz's C++ Levenshtein ranks a full-file pool (about 40,000 words) in seconds; the plain loop below takes hours.
    # Not the `editdistance` package that NeuroDecipher bundles: Luo's copy (0.5.2) counts a substitution as 2, so it is not Levenshtein.
    import numpy as np
    from rapidfuzz.distance import Levenshtein as _Levenshtein
    from rapidfuzz.process import cdist as _cdist
except ImportError:
    _Levenshtein = _cdist = None

SLOW_POOL = 5000  # without rapidfuzz, refuse pools larger than this instead of running for hours


def levenshtein(a: str, b: str) -> int:
    if _Levenshtein is not None:
        return _Levenshtein.distance(a, b)
    return levenshtein_py(a, b)


def levenshtein_py(a: str, b: str) -> int:
    if a == b:
        return 0
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def rank_by_edit(form: str, pool, top: int = 10, lengths=None):
    """The `top` pool words closest to `form` by Levenshtein distance. Ties break on length difference, then alphabetically, so output is
    deterministic."""
    if _cdist is None or not pool:
        return [w for _, _, w in heapq.nsmallest(top, ((levenshtein(form, w), abs(len(w) - len(form)), w) for w in pool))]
    if lengths is None:
        lengths = np.array([len(w) for w in pool])
    key = _cdist([form], pool, scorer=_Levenshtein.distance, dtype=np.int64)[0] * 100000 + np.abs(lengths - len(form))
    cut = np.partition(key, top - 1)[top - 1] if len(key) > top else key.max()
    return [w for _, w in sorted((key[i], pool[i]) for i in np.flatnonzero(key <= cut))[:top]]


def run(run_dir, method: str, pred_out, seed: int = 0, top: int = 10):
    items = read_items(run_dir)['kept']
    pool = read_vocab(run_dir)
    rng = random.Random(seed)
    lengths = None
    if method != 'random':
        if _cdist is None and len(pool) > SLOW_POOL:
            raise RuntimeError(f'the edit baseline needs rapidfuzz for a pool of {len(pool)} words: pip install -r envs/requirements.txt')
        lengths = np.array([len(w) for w in pool]) if _cdist is not None else None
    with Path(pred_out).open('w', encoding='utf8') as f:
        for it in items:
            if not it.gold:
                continue  # Only scored items need a ranking.
            if method == 'random':
                ranked = rng.sample(pool, min(top, len(pool)))
            else:
                ranked = rank_by_edit(it.form, pool, top, lengths)
            f.write(str(it.id) + '\t' + '\t'.join(ranked) + '\n')
