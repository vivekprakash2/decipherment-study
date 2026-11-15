"""Thin a Gothic-Old Norse training file by corpus size: keep a fraction of the corpus sentences and only the words that occur in them.

    python3 scripts/thin_by_text.py --train out/got-non.lemma.noisy.cog --keep 0.25 --seed 1 --out thinned.cog [--raw raw]

This is the proposal's version of the size axis (subsample the treebank to 50/25/10/5%), next to the harness's word-list version
(`--apply size keep_fraction=...`, which drops word types uniformly at random). A random `--keep` fraction of the sentences of UD
Gothic-PROIEL is kept; a Gothic word of the training file stays if its lemma occurs in one of them, so frequent words survive and rare
words vanish. Words of the training file are lemmas, so a word occurs when some token has it as its lemma.
The Old Norse vocabulary stays complete, as in the word-list version: when a pair loses its Gothic word, its Old Norse words stay in the
file as unpaired known words. Gothic words without a partner (noise) are thinned in the same way. Only the training file is thinned;
the scoring file stays the full file (`corrupt --cog <this file> --score-cog out/got-non.lemma.full_noisy.cog`), so every level is scored
on the same 866 words.

Prints how many pairs and noise words survive. The output is a .cog file that is a subset of its input.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_lemma as bl  # noqa: E402
import build_text as bt  # noqa: E402

MISSING = '_'


def sentence_lemmas(ud_dir: Path) -> List[Set[str]]:
    """The set of plain lemmas of every sentence, in corpus order."""
    sentences = []
    for _, _, tokens in bt.read_sentences(ud_dir):
        lemmas = {bl.normalize_ud_lemma(lemma) for _, lemma, _ in tokens}
        lemmas.discard(None)
        sentences.append(lemmas)
    return sentences


def kept_lemmas(sentences: List[Set[str]], keep: float, seed: int) -> Set[str]:
    if not 0 < keep <= 1:
        raise ValueError('--keep must be in (0, 1]')
    rng = random.Random(f'text-size:{seed}')
    chosen = rng.sample(range(len(sentences)), max(1, round(keep * len(sentences))))
    return set().union(*(sentences[i] for i in chosen))


def thin(rows: List[Tuple[str, str]], seen: Set[str]) -> Tuple[List[Tuple[str, str]], Dict]:
    kept, dropped_known = [], []
    stats = {'pairs_before': 0, 'pairs_kept': 0, 'gothic_noise_before': 0, 'gothic_noise_kept': 0}
    for g, n in rows:
        if g == MISSING:
            kept.append((g, n))
        elif n == MISSING:
            stats['gothic_noise_before'] += 1
            if g in seen:
                stats['gothic_noise_kept'] += 1
                kept.append((g, n))
        else:
            stats['pairs_before'] += 1
            if g in seen:
                stats['pairs_kept'] += 1
                kept.append((g, n))
            else:
                dropped_known.append(n)
    present = {w for g, n in kept if n != MISSING for w in n.split('|')}
    added = []
    for n in dropped_known:
        for w in n.split('|'):
            if w not in present:
                present.add(w)
                added.append((MISSING, w))
    stats['known_words_left_unpaired'] = len(added)
    return kept + added, stats


def main(argv=None):
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--train', type=Path, required=True)
    ap.add_argument('--keep', type=float, required=True, help='fraction of the corpus sentences to keep')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--out', type=Path, required=True)
    ap.add_argument('--raw', type=Path, default=here / 'raw')
    args = ap.parse_args(argv)
    lines = args.train.read_text(encoding='utf8').split('\n')
    if lines[0] != 'got\tnon':
        raise SystemExit(f'{args.train}: expected the header "got<TAB>non"')
    rows = [tuple(line.split('\t')) for line in lines[1:] if line]
    seen = kept_lemmas(sentence_lemmas(args.raw / 'UD_Gothic-PROIEL'), args.keep, args.seed)
    thinned, stats = thin(rows, seen)
    args.out.write_text('\n'.join(['got\tnon'] + [f'{g}\t{n}' for g, n in thinned]) + '\n', encoding='utf8')
    print(json.dumps({'keep': args.keep, 'seed': args.seed, **stats}))


if __name__ == '__main__':
    main()
