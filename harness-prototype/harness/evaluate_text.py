"""Score predictions on running text, following the rule of Luo et al. (2021).

Predictions file: TSV, one candidate per line.

    <chunk id> \\t <start> \\t <end> \\t <known word> [\\t <score>]

A method reads unbroken text and proposes spans (start, end, end exclusive) of a chunk, each with a known-language word. It is never
told where the words are. Without a score, the order of the lines is the ranking (earlier is better); with one, higher is better.

A scored word (a gold token) is looked up by its chunk and start. Its candidates are those predictions that start there, best
first. A candidate is correct if its known word is a gold cognate of the word and its span is a prefix of the word's span:
it starts at the word's first letter and ends no later than the word does (and is at least one letter long). The rank of the first
correct candidate gives A@1, A@10 and MRR over all gold tokens, so a word with no candidate counts as a miss.

The chance floor is that of a random ranking of the known pool for each word (the same formula as for word lists). It ignores the
span condition, so it is an upper bound on what a random method would reach.
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

from .evaluate import KS, chance_floor, rank_of_first_hit  # noqa: F401  (rank_of_first_hit shows how word-list ranks work)
from .text import read_tokens


def read_span_predictions(path) -> Dict[Tuple[int, int], List[Tuple[float, int, int, str]]]:
    by_start: Dict[Tuple[int, int], List] = defaultdict(list)
    for order, line in enumerate(Path(path).read_text(encoding='utf8').splitlines()):
        cells = line.split('\t')
        if len(cells) < 4 or not cells[0].strip().isdigit():
            continue
        chunk, start, end, word = int(cells[0]), int(cells[1]), int(cells[2]), cells[3]
        score = float(cells[4]) if len(cells) > 4 and cells[4] else -float(order)
        by_start[(chunk, start)].append((score, order, end, word))
    for key in by_start:
        by_start[key].sort(key=lambda c: (-c[0], c[1]))
    return by_start


def evaluate_text(run_dir, pred_path) -> Dict:
    tokens = read_tokens(run_dir)
    pool = [w for w in Path(run_dir, 'known_vocab.txt').read_text(encoding='utf8').split('\n') if w]
    preds = read_span_predictions(pred_path)

    hits = {k: 0 for k in KS}
    rr = 0.0
    max_len = max([len(c) for c in preds.values()] + [max(KS)])
    for t in tokens:
        seen = set()
        rank = 0
        for _, _, end, word in preds.get((t.chunk, t.start), []):
            if (end, word) in seen:
                continue
            seen.add((end, word))
            rank += 1
            if word in t.gold and t.start + 1 <= end <= t.end:
                for k in KS:
                    hits[k] += rank <= k
                rr += 1.0 / rank
                break
    n = len(tokens)
    floor = chance_floor(len(pool), [len(t.gold & set(pool)) or 1 for t in tokens], max_len)
    return {
        'n_scored': n, 'n_dropped': 0, 'n_pool': len(pool), 'max_list_len': max_len,
        **{f'A@{k}': (hits[k] / n if n else 0.0) for k in KS},
        'MRR': rr / n if n else 0.0,
        'floor': floor,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run-dir', required=True)
    ap.add_argument('--pred', required=True)
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)
    res = evaluate_text(args.run_dir, args.pred)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"scored={res['n_scored']} pool={res['n_pool']}")
        for k in ('A@1', 'A@10', 'MRR'):
            print(f"{k:5s} {res[k]:.4f}   chance floor {res['floor'][k]:.5f}")


if __name__ == '__main__':
    main()
