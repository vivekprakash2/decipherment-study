"""Corruption axes applied to the lost-language side of a `Dataset`.

Every axis is a pure function `(Dataset, params, seed) -> (Dataset, stats)`. Axes are
independent and composable, so a pairwise interaction is just two axes applied in order.
The input dataset is never mutated.

Implemented here (word-type level, so they work on any `.cog` file):
  * sign_values -- relabel the lost-side inventory (axis 1)
  * damage      -- delete characters, uniform or contiguous, marked or unmarked (axis 3)
  * size        -- subsample the lost-side word types (axis 4, size half)

Not implemented here, because a word-type list cannot express them:
  * segmentation (axis 2) needs running text, and the Ugaritic data is a type list
  * relatedness (axis 4, relatedness half) needs a second known language
"""
from __future__ import annotations

import random
from dataclasses import replace
from typing import Dict, List, Tuple

from .dataset import Dataset, Item

LACUNA = '░'  # Marks a missing character when damage is "marked".
PUA_START = 0xE000  # Novel signs come from the private-use area, so they never clash with real text.


def _rng(seed: int, axis: str) -> random.Random:
    return random.Random(f'{axis}:{seed}')


# --- axis 1: sign values ----------------------------------------------------------------


def sign_values(ds: Dataset, mode: str, fraction: float, seed: int) -> Tuple[Dataset, Dict]:
    """Relabel the lost-side sign inventory.

    mode:
      bijective    -- every sign gets a fresh label. Information-preserving, so a method that
                      treats characters as opaque symbols should be unaffected (a useful control).
      many_to_one  -- `fraction` of signs are merged pairwise, so two distinct signs share one label.
                      The inventory shrinks by about fraction/2 and some words collide.
      one_to_many  -- `fraction` of signs are split into two variant labels, picked at random per
                      occurrence (allographs), so one sign has several surface forms.
    """
    if mode not in ('bijective', 'many_to_one', 'one_to_many'):
        raise ValueError(mode)
    if not 0 <= fraction <= 1:
        raise ValueError('fraction must be in [0, 1]')
    rng = _rng(seed, 'sign_values')
    inventory = sorted({c for it in ds.items for c in it.form} - {LACUNA})  # Build on `form` so axes compose.
    fresh = iter(chr(PUA_START + i) for i in range(10 * len(inventory) + 10))
    labels = list(inventory)
    rng.shuffle(labels)
    affected = labels[:round(fraction * len(inventory))]
    affected_set = set(affected)

    table: Dict[str, List[str]] = {}  # sign -> possible surface labels
    if mode == 'bijective':
        for c in inventory:
            table[c] = [next(fresh)]
    elif mode == 'many_to_one':
        merged = {}
        for a, b in zip(affected[0::2], affected[1::2]):
            merged[a] = merged[b] = next(fresh)
        for c in inventory:
            table[c] = [merged[c]] if c in merged else [next(fresh)]
    else:
        for c in inventory:
            table[c] = [next(fresh), next(fresh)] if c in affected_set else [next(fresh)]

    forms = {it.id: ''.join(rng.choice(table[c]) if c in table else c for c in it.form) for it in ds.items}
    out = Dataset(ds.lost_lang, ds.known_lang, [replace(it, form=forms[it.id]) for it in ds.items],
                  ds.known_vocab, {**ds.meta, 'sign_values': mode}, ds.excluded)
    stats = {
        'axis': 'sign_values', 'mode': mode, 'fraction': fraction, 'seed': seed,
        'inventory_before': len(inventory),
        'inventory_after': len({c for it in out.items for c in it.form} - {LACUNA}),
        'collisions': _collisions(out),
    }
    return out, stats


# --- axis 3: damage ---------------------------------------------------------------------


def _stochastic_round(x: float, rng: random.Random) -> int:
    lo = int(x)
    return lo + (1 if rng.random() < x - lo else 0)


def _damage_positions(n: int, rate: float, pattern: str, rng: random.Random) -> List[int]:
    if pattern == 'uniform':
        return [i for i in range(n) if rng.random() < rate]
    k = min(n, _stochastic_round(rate * n, rng))
    if k == 0:
        return []
    if pattern == 'contiguous':
        start = rng.randint(0, n - k)
    elif pattern == 'edge':  # Broken edge of the inscription: the span touches the start or the end.
        start = 0 if rng.random() < 0.5 else n - k
    else:
        raise ValueError(pattern)
    return list(range(start, start + k))


def damage(ds: Dataset, rate: float, pattern: str, marked: bool, seed: int) -> Tuple[Dataset, Dict]:
    """Delete about `rate` of the lost-side characters.

    pattern: uniform (each character independently), contiguous (one span per word, anywhere),
             edge (one span per word, anchored at a word edge).
    marked:  True replaces each deleted character with a lacuna marker, so the method knows a character
             is missing. False deletes silently, which also corrupts word length.

    A word with every character deleted would not exist in the corpus, so it is dropped from the
    lost side. Its gold stays in the dataset, and `evaluate` counts it as a miss by default.
    """
    if not 0 <= rate <= 1:
        raise ValueError('rate must be in [0, 1]')
    rng = _rng(seed, 'damage')
    forms, keep = {}, set()
    deleted = total = 0
    for it in ds.items:
        chars = list(it.form)
        gone = set(_damage_positions(len(chars), rate, pattern, rng))
        deleted += len(gone)
        total += len(chars)
        out = ''.join((LACUNA if marked else '') if i in gone else c for i, c in enumerate(chars))
        if len(gone) == len(chars) and not marked:
            continue  # Nothing left of the word.
        forms[it.id] = out
        keep.add(it.id)
    kept = [it for it in ds.items if it.id in keep]
    result = Dataset(ds.lost_lang, ds.known_lang, [replace(it, form=forms[it.id]) for it in kept],
                     ds.known_vocab, {**ds.meta, 'damage': pattern}, ds.excluded)
    stats = {
        'axis': 'damage', 'rate': rate, 'pattern': pattern, 'marked': marked, 'seed': seed,
        'realized_rate': deleted / total if total else 0.0,
        'words_before': len(ds.items), 'words_after': len(result.items),
        'scored_before': len(ds.scored), 'scored_after': len(result.scored),
        'collisions': _collisions(result),
    }
    return result, stats


# --- axis 4 (size half): corpus subsampling -----------------------------------------------


def size(ds: Dataset, keep_fraction: float, seed: int) -> Tuple[Dataset, Dict]:
    """Keep a uniform random `keep_fraction` of the lost-side word types."""
    if not 0 < keep_fraction <= 1:
        raise ValueError('keep_fraction must be in (0, 1]')
    rng = _rng(seed, 'size')
    n = max(1, round(keep_fraction * len(ds.items)))
    kept_ids = set(rng.sample([it.id for it in ds.items], n))
    result = Dataset(ds.lost_lang, ds.known_lang, [it for it in ds.items if it.id in kept_ids],
                     ds.known_vocab, {**ds.meta, 'size': keep_fraction},
                     ds.excluded | {it.id for it in ds.items if it.id not in kept_ids})
    stats = {
        'axis': 'size', 'keep_fraction': keep_fraction, 'seed': seed,
        'words_before': len(ds.items), 'words_after': len(result.items),
        'scored_before': len(ds.scored), 'scored_after': len(result.scored),
    }
    return result, stats


def _collisions(ds: Dataset) -> int:
    """Number of lost word types whose surface form is shared with another type."""
    seen: Dict[str, int] = {}
    for it in ds.items:
        seen[it.form] = seen.get(it.form, 0) + 1
    return sum(c for c in seen.values() if c > 1)


AXES = {'sign_values': sign_values, 'damage': damage, 'size': size}
