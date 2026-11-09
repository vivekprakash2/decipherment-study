"""A reference method for unbroken text: nearest known word for every span.

NeuroDecipher reads word lists and cannot take unbroken chunks, so the segmentation pipeline needs a method that can. This one has no
training and no knowledge of boundaries. For every start position of every chunk and every span length from `min_len` to `max_len`, it
finds the known words nearest to the span by edit distance and proposes them with the span. Like the edit-distance reference for word
lists, it is a stand-in that shows what the pipeline measures, not one of the project's methods.

Score of a candidate: minus the edit distance divided by the longer of span and word, plus a small bonus per letter of span, so that
at equal distance the longer match wins. Uses `rapidfuzz` when installed (much faster), else a slow pure Python distance.
"""
from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

from .baselines import levenshtein
from .text import read_chunks

try:  # Optional, for speed. The harness core stays standard library only.
    from rapidfuzz import process as _process
    from rapidfuzz.distance import Levenshtein as _Lev
except ImportError:  # pragma: no cover
    _process = _Lev = None

LENGTH_BONUS = 0.01


def nearest(span: str, pool: List[str], top: int) -> List[Tuple[int, str]]:
    """The `top` known words nearest to `span`, as (distance, word), nearest first, ties in alphabetical order."""
    if _process is not None:
        found = _process.extract(span, pool, scorer=_Lev.distance, limit=top * 3)
        ranked = sorted((int(d), w) for w, d, _ in found)
        return ranked[:top]
    close = [w for w in pool if abs(len(w) - len(span)) <= 2]
    return sorted((levenshtein(span, w), w) for w in close)[:top]


def run(run_dir, pred_out, min_len: int = 2, max_len: int = 8, top: int = 10) -> int:
    chunks = read_chunks(run_dir)
    pool = sorted({w for w in Path(run_dir, 'known_vocab.txt').read_text(encoding='utf8').split('\n') if w})
    cache: Dict[str, List[Tuple[int, str]]] = {}
    written = 0
    with Path(pred_out).open('w', encoding='utf8') as f:
        for cid, text in enumerate(chunks):
            for start in range(len(text)):
                candidates = []
                for end in range(start + min_len, min(len(text), start + max_len) + 1):
                    span = text[start:end]
                    if span not in cache:
                        cache[span] = nearest(span, pool, top)
                    for dist, word in cache[span]:
                        score = -dist / max(len(span), len(word)) + LENGTH_BONUS * len(span)
                        candidates.append((score, end, word))
                candidates.sort(key=lambda c: (-c[0], c[1], c[2]))
                for score, end, word in candidates[:top]:
                    f.write(f'{cid}\t{start}\t{end}\t{word}\t{score:.4f}\n')
                    written += 1
    return written
