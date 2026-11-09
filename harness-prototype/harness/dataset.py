"""Cognate dataset in the NeuroDecipher `.cog` format, plus the corrupted view of it.

A `.cog` file is a TSV with one language per column and one cognate set per row.
`_` marks a missing cell and `|` separates several words in one cell.

Corruption only ever touches the lost-language side, and it never changes which
known words are gold for an item. Every lost word therefore gets a stable item id
(its row-independent position in `Dataset.items`), and evaluation is keyed on that id
rather than on the surface string. This keeps scoring exact even when corruption makes
two different lost words collide into the same string.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Set

MISSING = '_'


@dataclass
class Item:
    """One lost-language word type."""
    id: int
    original: str
    form: str  # What the method sees. Equals `original` until corrupted.
    gold: frozenset  # Known-language words that are cognate with `original`.


@dataclass
class Dataset:
    lost_lang: str
    known_lang: str
    items: List[Item]
    known_vocab: List[str]  # Candidate pool for ranking, sorted and deduplicated.
    meta: Dict = field(default_factory=dict)
    # Ids removed by subsampling. They are simply not in the evaluation set, unlike words that damage
    # erased, which stay in the denominator as misses.
    excluded: frozenset = frozenset()

    @property
    def scored(self) -> List[Item]:
        """Items that have at least one gold cognate. Only these are scored."""
        return [it for it in self.items if it.gold]


def read_cog(path, lost_lang: str, known_lang: str) -> Dataset:
    path = Path(path)
    with path.open(encoding='utf8') as fin:
        header = fin.readline().rstrip('\n').split('\t')
        if lost_lang not in header or known_lang not in header:
            raise ValueError(f'{path} has columns {header}, expected {lost_lang!r} and {known_lang!r}.')
        li, ki = header.index(lost_lang), header.index(known_lang)
        lost_order: List[str] = []
        gold: Dict[str, Set[str]] = {}
        known: Set[str] = set()
        for line in fin:
            cells = line.rstrip('\n').split('\t')
            lost_cell = cells[li] if li < len(cells) else MISSING
            known_cell = cells[ki] if ki < len(cells) else MISSING
            known_words = set() if known_cell == MISSING else set(known_cell.split('|'))
            known |= known_words
            if lost_cell == MISSING:
                continue
            for w in lost_cell.split('|'):
                if w not in gold:
                    lost_order.append(w)
                    gold[w] = set()
                gold[w] |= known_words  # A word type can appear in several rows. Union them.
    items = [Item(i, w, w, frozenset(gold[w])) for i, w in enumerate(lost_order)]
    return Dataset(lost_lang, known_lang, items, sorted(known), meta={'source': str(path)})
