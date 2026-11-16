"""Build the noisy version of the Gothic relatedness files.

    python3 scripts/build_relatedness_noisy.py --seed 0

The noiseless relatedness files (build_relatedness.py) pair the same 717 Gothic words with Old Norse, Old English and Proto-Germanic.
These files add the unpaired words that make a setting noisy, in the proportions of the small Ugaritic file (as build_lemma.py does for
the noisy Old Norse file), so that noise is not mixed up with relatedness when a noisy relatedness curve is compared with a noiseless one.

  * Pairs: the same --pairs random Gothic words of the common set (the words with a cognate in all three languages) for every language,
    each with all of its cognates in that language.
  * Gothic noise: UD Gothic-PROIEL lemmas that sit in no Proto-Germanic tree with a Gothic word. The same noise words appear in all
    three files, so the Gothic side is identical and only the known language differs.
  * Known-language noise: dictionary entries (not inflected forms or alternative spellings) of that language that sit in no tree with
    a Gothic word. For Proto-Germanic these are the reconstructed headwords without a Gothic descendant.
  * Sizes: the paired share of each side is that of the small Ugaritic file (221 of 735 lost words, 303 of 4,103 known words).
  * Spelling and the other filters are those of build_relatedness.py (lowercase, Old English macrons kept, words of at least 3 letters).

Outputs in out/: got-{non,ang,pgmc}.common.noisy.cog and got-common.noisy.manifest.json.
Reads kaikki-ProtoGermanic.jsonl, kaikki-OldNorse.jsonl, kaikki-OldEnglish.jsonl and UD Gothic-PROIEL.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import random
from pathlib import Path
from typing import Dict, List, Set

_here = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('build_relatedness', _here / 'build_relatedness.py')
br = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(br)
bl = br.bl

KNOWN_FILES = {'non': 'kaikki-OldNorse.jsonl', 'ang': 'kaikki-OldEnglish.jsonl', 'pgmc': 'kaikki-ProtoGermanic.jsonl'}


def linked_words(trees, strip_marks: bool) -> Dict[str, Set[str]]:
    """Every word that sits in a tree with a Gothic word, before any length or corpus filter, per language and for Gothic."""
    linked: Dict[str, Set[str]] = {'got': set(), 'non': set(), 'ang': set(), 'pgmc': set()}
    for headword, gothic, known in trees:
        linked['got'] |= gothic
        linked['pgmc'].add(br.normalize(headword, strip_marks))
        for code in ('non', 'ang'):
            linked[code] |= {br.normalize(w, strip_marks) for w in known[code]}
    return linked


def dictionary_words(path: Path, min_len: int, strip_marks: bool) -> Set[str]:
    """Single-word Latin-letter lemma entries of a kaikki extract, normalized as in the relatedness files."""
    words = set()
    for line in open(path, encoding='utf8'):
        entry = json.loads(line)
        word = entry['word'].lstrip('*')
        if bl.is_latin_word(word) and bl.is_norse_lemma_entry(entry):
            word = br.normalize(word, strip_marks)
            if len(word) >= min_len:
                words.add(word)
    return words


def choose(pool: Set[str], count: int, rng: random.Random, label: str) -> List[str]:
    return bl.choose_noise(sorted(pool), count, rng, label)


def build(raw: Path, out: Path, seed: int, pairs: int, min_len: int, frac_lost: float, frac_known: float, strip_marks: bool):
    out.mkdir(parents=True, exist_ok=True)
    ud_counts, _, _, _ = bl.read_ud(raw / 'UD_Gothic-PROIEL')
    trees = br.read_trees(raw / KNOWN_FILES['pgmc'])
    gold = br.build_gold(trees, set(ud_counts), min_len, strip_marks)
    common = br.common_words(gold)
    if pairs > len(common):
        raise ValueError(f'--pairs {pairs} is more than the {len(common)} common Gothic words')
    chosen = sorted(random.Random(f'noisy-pairs:{seed}').sample(common, pairs))
    linked = linked_words(trees, strip_marks)

    gothic_pool = {w for w in ud_counts if len(w) >= min_len and w not in linked['got']}
    total_got = round(pairs / frac_lost)
    noise_got = choose(gothic_pool, total_got - pairs, random.Random(f'noisy-got:{seed}'), 'Gothic')

    counts = {'common_gothic_words': len(common), 'pairs': pairs, 'gothic_noise_words': len(noise_got), 'per_language': {}}
    for code in br.LANGS:
        paired_known = sorted({w for g in chosen for w in gold[g][code]})
        pool = dictionary_words(raw / KNOWN_FILES[code], min_len, strip_marks) - linked[code] - set(paired_known)
        total_known = round(len(paired_known) / frac_known)
        noise_known = choose(pool, total_known - len(paired_known), random.Random(f'noisy-{code}:{seed}'), br.NAMES[code])
        rows = [(g, '|'.join(sorted(gold[g][code]))) for g in chosen] + [(g, '_') for g in noise_got] + [('_', w) for w in noise_known]
        random.Random(f'noisy-rows-{code}:{seed}').shuffle(rows)
        br.write_cog(out / f'got-{code}.common.noisy.cog', code, rows)
        counts['per_language'][code] = {'paired_known_words': len(paired_known), 'known_noise_words': len(noise_known),
                                        'known_noise_wanted': total_known - len(paired_known), 'rows': len(rows)}
    manifest = {
        'parameters': {'seed': seed, 'pairs': pairs, 'min_len': min_len, 'strip_marks': strip_marks,
                       'paired_fraction_lost': frac_lost, 'paired_fraction_known': frac_known},
        'counts': counts,
        'inputs_sha256': {name: bl.sha256(raw / name) for name in KNOWN_FILES.values()},
    }
    (out / 'got-common.noisy.manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    return manifest


def main(argv=None):
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', type=Path, default=here / 'raw')
    ap.add_argument('--out', type=Path, default=here / 'out')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--pairs', type=int, default=250, help='Gothic words with cognates (the noisy Old Norse file has 250)')
    ap.add_argument('--min-len', type=int, default=3)
    ap.add_argument('--frac-lost', type=float, default=br.bl.UGARITIC_PAIRED_LOST)
    ap.add_argument('--frac-known', type=float, default=br.bl.UGARITIC_PAIRED_KNOWN)
    ap.add_argument('--strip-marks', action='store_true')
    args = ap.parse_args(argv)
    manifest = build(args.raw, args.out, args.seed, args.pairs, args.min_len, args.frac_lost, args.frac_known, args.strip_marks)
    print(json.dumps(manifest['counts'], indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
