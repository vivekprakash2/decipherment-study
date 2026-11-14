"""Score ranked cognate predictions: Accuracy@1, Accuracy@10, MRR, and the chance floor.

Predictions file: TSV, one lost item per line, ranked candidates after the key.

    <key> \\t cand1 \\t cand2 \\t ...

`--key id` (default) keys on the item id from `items.tsv`. `--key form` keys on the corrupted
surface string, which is what a method that only sees strings can produce. If several items share
a string, they all receive that string's ranking.

Scoring conventions (decided here, revisit them for the final report):
  * Only items with at least one gold cognate are scored. Lost words with no cognate in the known
    language are in the corpus but cannot be a hit or a miss.
  * Items removed by corruption still count in the denominator (`--denominator all`, default), so
    different severities stay comparable. `--denominator surviving` drops them.
  * A hit means any gold cognate appears, matching how the published P@10 is computed.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional

from .dataset import Item
from .fullfile import SPLITS, read_splits
from .rundir import read_items, read_vocab

KS = (1, 10)


def read_predictions(path, items: List[Item], key: str = 'id') -> Dict[int, List[str]]:
    raw: Dict[str, List[str]] = {}
    with Path(path).open(encoding='utf8') as f:
        for line in f:
            cells = line.rstrip('\n').split('\t')
            if cells and cells[0] != '':
                raw[cells[0]] = [c for c in cells[1:] if c]
    if key == 'id':
        return {it.id: raw.get(str(it.id), []) for it in items}
    return {it.id: raw.get(it.form, []) for it in items}


def rank_of_first_hit(ranked: List[str], gold) -> Optional[int]:
    seen = set()
    rank = 0
    for cand in ranked:
        if cand in seen:
            continue  # A repeated candidate does not take a second rank.
        seen.add(cand)
        rank += 1
        if cand in gold:
            return rank
    return None


def chance_floor(n_pool: int, golds: List[int], max_rank: int) -> Dict[str, float]:
    """Expected metrics of a uniformly random ranking of the pool, averaged over items.

    `golds` holds the number of gold cognates in the pool for each scored item. The MRR floor is
    truncated at `max_rank`, to match predictions that list only the top few candidates.
    """
    if not golds:  # Every scored item was erased.
        return {f'A@{k}': 0.0 for k in KS} | {'MRR': 0.0}
    cache: Dict[int, Dict[str, float]] = {}
    for g in set(golds):
        g = min(g, n_pool)
        res = {}
        no_gold_prefix = 1.0  # P(no gold among the first r-1 positions).
        mrr = 0.0
        hit_at = {}
        for r in range(1, min(max_rank, n_pool) + 1):
            p_first = no_gold_prefix * g / (n_pool - r + 1)
            mrr += p_first / r
            no_gold_prefix *= (n_pool - g - (r - 1)) / (n_pool - (r - 1)) if n_pool - (r - 1) > 0 else 0
            hit_at[r] = 1 - no_gold_prefix
        for k in KS:
            res[f'A@{k}'] = hit_at.get(min(k, max_rank), 1.0)
        res['MRR'] = mrr
        cache[g] = res
    keys = [f'A@{k}' for k in KS] + ['MRR']
    return {k: sum(cache[min(g, n_pool)][k] for g in golds) / len(golds) for k in keys}


def evaluate(run_dir, pred_path, key: str = 'id', denominator: str = 'all', split: Optional[str] = None) -> Dict:
    items = read_items(run_dir)
    pool = read_vocab(run_dir)
    kept = [it for it in items['kept'] if it.gold]
    dropped = items['dropped']
    if split is not None:  # Only the words of one split of a full-file scoring run (harness/fullfile.py).
        ids = {i for i, s in read_splits(run_dir).items() if s == split}
        kept = [it for it in kept if it.id in ids]
        dropped = [it for it in dropped if it.id in ids]
    preds = read_predictions(pred_path, kept, key)

    hits = {k: 0 for k in KS}
    rr = 0.0
    max_len = max([len(p) for p in preds.values()] + [max(KS)])
    for it in kept:
        r = rank_of_first_hit(preds[it.id], it.gold)
        if r is None:
            continue
        for k in KS:
            hits[k] += r <= k
        rr += 1.0 / r

    n_scored = len(kept) + (len(dropped) if denominator == 'all' else 0)
    n_floor = [len(it.gold & set(pool)) or 1 for it in kept]
    floor = chance_floor(len(pool), n_floor, max_len)
    scale = len(kept) / n_scored if n_scored else 0.0  # Dropped items are misses, so the floor shrinks too.
    result = {
        'n_scored': n_scored, 'n_dropped': len(dropped), 'n_pool': len(pool),
        'max_list_len': max_len, 'denominator': denominator,
        **{f'A@{k}': (hits[k] / n_scored if n_scored else 0.0) for k in KS},
        'MRR': rr / n_scored if n_scored else 0.0,
        'floor': {k: v * scale for k, v in floor.items()},
    }
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run-dir', required=True)
    ap.add_argument('--pred', required=True)
    ap.add_argument('--key', choices=['id', 'form'], default='id')
    ap.add_argument('--denominator', choices=['all', 'surviving'], default='all')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--by-split', action='store_true',
                    help='also score each split in split.tsv (train_cognate, train_other, unseen) of a full-file scoring run directory')
    args = ap.parse_args(argv)
    res = evaluate(args.run_dir, args.pred, args.key, args.denominator)
    if args.by_split:
        res['splits'] = {s: evaluate(args.run_dir, args.pred, args.key, args.denominator, split=s) for s in SPLITS}
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        for name, r in [('all', res)] + list(res.get('splits', {}).items()):
            print(f"{name}: scored={r['n_scored']} (dropped by corruption: {r['n_dropped']}) pool={r['n_pool']}")
            for k in ('A@1', 'A@10', 'MRR'):
                print(f"  {k:5s} {r[k]:.4f}   chance floor {r['floor'][k]:.5f}")


if __name__ == '__main__':
    main()
