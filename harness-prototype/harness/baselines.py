"""Trivial reference predictors, used to sanity-check the harness before a real method is plugged in.

  random -- shuffles the candidate pool. Should land on the chance floor.
  edit   -- ranks the pool by Levenshtein distance to the corrupted lost word. It treats the two
            alphabets as the same, which transliterated Ugaritic-Hebrew mostly allows. It is NOT a
            decipherment method and it cannot see through sign relabeling. It exists so damage
            curves have something to move.
"""
from __future__ import annotations

import random
from pathlib import Path
from typing import List

from .rundir import read_items, read_vocab


def levenshtein(a: str, b: str) -> int:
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
                best: List = []  # Ties break on length difference, then alphabetically, so output is deterministic.
                for w in pool:
                    d = levenshtein(it.form, w)
                    best.append((d, abs(len(w) - len(it.form)), w))
                best.sort()
                ranked = [w for _, _, w in best[:top]]
            f.write(str(it.id) + '\t' + '\t'.join(ranked) + '\n')
