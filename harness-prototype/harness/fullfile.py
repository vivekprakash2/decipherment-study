"""Train on a small file, score on the full file.

This is the protocol of Luo et al. (2019), Section 5: the model is trained on a random 10% subset of the
Ugaritic-Hebrew data and scored on the full data. The released code scores the training file instead, and the
sweeps so far did the same. Here the full file is the evaluation set for every axis.

How a run is built (`corrupt --score-cog FULL`):
  * The axes (sign values, damage) corrupt the FULL file once, so one word has one corrupted form wherever it
    appears. The size axis is the exception: it thins the training file only, because the scoring set must not
    change with the amount of training data.
  * The training file keeps the words and the pairing of the small file, written in their corrupted forms.
  * The evaluation set is the corrupted full file in its own run directory (`<run>/eval`), with the full
    candidate pool. `evaluate --run-dir <run>/eval` scores predictions on it.
  * `<run>/eval/split.tsv` says, for every scored word, whether training used it with its cognate
    (`train_cognate`, the 221 words of the old protocol), saw it without a partner (`train_other`), or never saw it
    (`unseen`). The model is unsupervised, so none of them leaks a label, but the groups are not equally easy and
    are reported separately.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Dict, List, Tuple

from . import corruption as C
from .dataset import Dataset

SPLITS = ('train_cognate', 'train_other', 'unseen')


@dataclass
class FullFileRun:
    train: Dataset  # Corrupted training dataset (words of the small file).
    train_original: Dataset  # The small file before corruption, for write_run.
    evaluation: Dataset  # Corrupted full file.
    evaluation_original: Dataset
    stats: List[Dict]
    splits: Dict[int, str]  # Evaluation item id -> one of SPLITS.


def check_subset(small: Dataset, full: Dataset):
    """The small file must be contained in the full one, with the same cognates for every word it pairs."""
    full_gold = {it.original: it.gold for it in full.items}
    missing = [it.original for it in small.items if it.original not in full_gold]
    if missing:
        raise ValueError(f'{len(missing)} lost words of the training file are not in the full file, e.g. {missing[:3]}')
    pool = set(full.known_vocab)
    stray = [w for w in small.known_vocab if w not in pool]
    if stray:
        raise ValueError(f'{len(stray)} known words of the training file are not in the full file, e.g. {stray[:3]}')
    for it in small.items:
        if not it.gold <= full_gold[it.original]:
            raise ValueError(f'cognates of {it.original!r} in the training file are not all in the full file')


def build(small: Dataset, full: Dataset, axes: List[Tuple[str, Dict]], seed: int) -> FullFileRun:
    check_subset(small, full)
    stats: List[Dict] = []
    evaluation = full
    for name, params in axes:
        if name == 'size':
            continue
        evaluation, st = C.AXES[name](evaluation, seed=seed, **params)
        stats.append({**st, 'applied_to': 'full file'})

    form = {it.original: it.form for it in evaluation.items}  # A word erased by damage has no entry.
    kept = [replace(it, form=form[it.original]) for it in small.items if it.original in form]
    train = Dataset(small.lost_lang, small.known_lang, kept, small.known_vocab,
                    {**small.meta, 'score_source': full.meta.get('source')}, frozenset())
    for name, params in axes:
        if name == 'size':
            train, st = C.size(train, seed=seed, **params)
            stats.append({**st, 'applied_to': 'training file'})

    seen = {it.original for it in train.items}
    seen_with_cognate = {it.original for it in train.items if it.gold}
    splits = {it.id: ('train_cognate' if it.original in seen_with_cognate else 'train_other' if it.original in seen
                      else 'unseen') for it in full.items if it.gold}
    return FullFileRun(train, small, evaluation, full, stats, splits)


def write_splits(splits: Dict[int, str], run_dir) -> Path:
    path = Path(run_dir) / 'split.tsv'
    with path.open('w', encoding='utf8') as f:
        f.write('id\tsplit\n')
        for i in sorted(splits):
            f.write(f'{i}\t{splits[i]}\n')
    return path


def read_splits(run_dir) -> Dict[int, str]:
    with (Path(run_dir) / 'split.tsv').open(encoding='utf8') as f:
        next(f)
        return {int(i): s for i, s in (line.rstrip('\n').split('\t') for line in f)}


def note_in_manifest(run_dir, run: FullFileRun):
    """Record in the training run's manifest where the evaluation set is and how big each split is."""
    path = Path(run_dir) / 'manifest.json'
    manifest = json.loads(path.read_text(encoding='utf8'))
    counts = {s: sum(v == s for v in run.splits.values()) for s in SPLITS}
    manifest['score_run_dir'] = 'eval'
    manifest['score_items_scored'] = len(run.evaluation.scored)
    manifest['score_pool'] = len(run.evaluation.known_vocab)
    manifest['score_splits'] = counts
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
