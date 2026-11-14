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


try:  # The C implementation is about 50 times faster, and a full-file pool has about 40,000 words.
    from editdistance import eval as _fast_levenshtein
except ImportError:
    _fast_levenshtein = None


def levenshtein(a: str, b: str) -> int:
    if _fast_levenshtein is not None:
        return _fast_levenshtein(a, b)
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


def run(run_dir, method: str, pred_out, seed: int = 0, top: int = 10):
    items = read_items(run_dir)['kept']
    pool = read_vocab(run_dir)
    rng = random.Random(seed)
    with Path(pred_out).open('w', encoding='utf8') as f:
        for it in items:
            if not it.gold:
                continue  # Only scored items need a ranking.
            if method == 'random':
                ranked = rng.sample(pool, min(top, len(pool)))
            else:
                # Ties break on length difference, then alphabetically, so output is deterministic.
                ranked = [w for _, _, w in heapq.nsmallest(top, ((levenshtein(it.form, w), abs(len(w) - len(it.form)), w) for w in pool))]
            f.write(str(it.id) + '\t' + '\t'.join(ranked) + '\n')
