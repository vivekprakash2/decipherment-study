"""Build the Gothic relatedness files: the same Gothic words matched against Old Norse, Old English and Proto-Germanic.

    python3 scripts/build_relatedness.py --seed 0

The relatedness axis changes the known language while the lost-language words stay the same. So every file has the same
Gothic words, and only the Gothic words that have a cognate in all three known languages are used (the common set).
Cognates come from the same place as in build_lemma.py: the descendants tree of each Proto-Germanic entry. A Gothic word and
a word of another language in the same tree are cognates. For Proto-Germanic as the known language, the cognate is the
headword of the tree itself.

Choices (same as build_lemma.py unless noted):
  * Gothic words must be lemmas of UD Gothic-PROIEL, in its plain letters.
  * Known-language words keep Wiktionary's spelling, lowercased (Old English keeps its macrons and dotted consonants,
    Proto-Germanic its macrons). --strip-marks removes all combining marks on every language instead.
  * Descendants tagged borrowed, learned borrowing or calque are dropped. Non-Latin and multi-word forms are dropped.
  * Words shorter than --min-len (3) letters are dropped on both sides. Every listed form counts as a cognate.
  * Noiseless only: no unpaired words (the Gothic sweeps use the noiseless files).

Outputs in out/:
  got-non.common.pairs_only.cog, got-ang.common.pairs_only.cog, got-pgmc.common.pairs_only.cog
  got-{non,ang,pgmc}.common.single.pairs_only.cog   the same rows with ONE randomly chosen cognate per Gothic word (seeded),
      which equalizes the known vocabularies in the way Luo 2021 did (about 700 known words for each language). A hit then
      means that one cognate, not any listed one, so this is stricter than the other files.
  got-common.provenance.tsv   per Gothic word: part of speech, corpus count, number of cognates in each language
  got-common.spotcheck.tsv    random Gothic words with their cognates in all three languages, to check by hand
  got-common.manifest.json    parameters, counts, input checksums
Only kaikki-ProtoGermanic.jsonl and UD Gothic-PROIEL are read.
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import random
import unicodedata
from pathlib import Path
from typing import Dict, Iterable, List, Set, Tuple

_spec = importlib.util.spec_from_file_location('build_lemma', Path(__file__).resolve().parent / 'build_lemma.py')
bl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bl)

LANGS = ('non', 'ang', 'pgmc')  # in the order of the proposal's relatedness scale, with Proto-Germanic as the ancestor
NAMES = {'non': 'Old Norse', 'ang': 'Old English', 'pgmc': 'Proto-Germanic'}


def normalize(word: str, strip_marks: bool) -> str:
    word = unicodedata.normalize('NFC', word.lower().lstrip('*'))
    if strip_marks:
        word = ''.join(c for c in unicodedata.normalize('NFD', word) if not unicodedata.combining(c))
    return word


def read_trees(path: Path) -> List[Tuple[str, Set[str], Dict[str, Set[str]]]]:
    """For each Proto-Germanic entry with a Gothic descendant: (headword, Gothic plain forms, {'non': forms, 'ang': forms}),
    as written. Borrowed descendants and non-Latin forms are dropped."""
    trees = []
    for line in open(path, encoding='utf8'):
        entry = json.loads(line)
        gothic: Set[str] = set()
        known: Dict[str, Set[str]] = {'non': set(), 'ang': set()}
        for node in bl.walk(entry.get('descendants')):
            word = node.get('word')
            if not word:
                continue
            code = node.get('lang_code')
            if code == 'got':
                plain = bl.gothic_script_to_plain(word)
                if plain:
                    gothic.add(plain)
            elif code in known:
                tags = set(node.get('tags') or []) | set(node.get('raw_tags') or [])
                if not (tags & bl.BORROWED_TAGS) and bl.is_latin_word(word):
                    known[code].add(word)
        if gothic:
            trees.append((entry['word'], gothic, known))
    return trees


def build_gold(trees, ud_lemmas: Set[str], min_len: int, strip_marks: bool) -> Dict[str, Dict[str, Set[str]]]:
    """{Gothic word: {'non': set, 'ang': set, 'pgmc': set}} for Gothic corpus lemmas. A language is left out of a Gothic
    word's entry when its tree has no usable word of that language."""
    gold: Dict[str, Dict[str, Set[str]]] = {}
    for headword, gothic, known in trees:
        gs = {g for g in gothic if len(g) >= min_len and g in ud_lemmas}
        if not gs:
            continue
        per_lang = {code: {normalize(w, strip_marks) for w in words} for code, words in known.items()}
        pgmc_word = headword.lstrip('*')
        if bl.is_latin_word(pgmc_word):
            per_lang['pgmc'] = {normalize(pgmc_word, strip_marks)}
        for code in per_lang:
            per_lang[code] = {w for w in per_lang[code] if len(w) >= min_len}
        for g in gs:
            entry = gold.setdefault(g, {code: set() for code in LANGS})
            for code, words in per_lang.items():
                entry[code] |= words
    return gold


def common_words(gold: Dict[str, Dict[str, Set[str]]]) -> List[str]:
    """Gothic words with at least one cognate in every language."""
    return sorted(g for g, entry in gold.items() if all(entry[code] for code in LANGS))


def write_cog(path: Path, known: str, rows: Iterable[Tuple[str, str]]):
    with open(path, 'w', encoding='utf8') as f:
        f.write(f'got\t{known}\n')
        for lost, cognates in rows:
            f.write(f'{lost}\t{cognates}\n')


def build(raw: Path, out: Path, seed: int, min_len: int, strip_marks: bool, spotcheck: int):
    out.mkdir(parents=True, exist_ok=True)
    ud_counts, ud_pos, ud_tokens, _ = bl.read_ud(raw / 'UD_Gothic-PROIEL')
    trees = read_trees(raw / 'kaikki-ProtoGermanic.jsonl')
    gold = build_gold(trees, set(ud_counts), min_len, strip_marks)
    common = common_words(gold)

    order = list(common)
    random.Random(seed).shuffle(order)
    for code in LANGS:
        write_cog(out / f'got-{code}.common.pairs_only.cog', code,
                  ((g, '|'.join(sorted(gold[g][code]))) for g in order))

    single_pool = {}
    for code in LANGS:
        rng = random.Random(f'single:{code}:{seed}')
        rows = [(g, rng.choice(sorted(gold[g][code]))) for g in order]
        single_pool[code] = len({w for _, w in rows})
        write_cog(out / f'got-{code}.common.single.pairs_only.cog', code, rows)

    with open(out / 'got-common.provenance.tsv', 'w', encoding='utf8') as f:
        f.write('gothic\tpos\tcorpus_tokens\tn_non\tn_ang\tn_pgmc\n')
        for g in sorted(common):
            f.write(f'{g}\t{ud_pos.get(g, "")}\t{ud_counts.get(g, 0)}\t' + '\t'.join(str(len(gold[g][c])) for c in LANGS) + '\n')

    with open(out / 'got-common.spotcheck.tsv', 'w', encoding='utf8') as f:
        f.write('gothic\told_norse\told_english\tproto_germanic\tcorpus_tokens\tcorrect (y/n)\n')
        for g in sorted(random.Random(seed + 1).sample(common, min(spotcheck, len(common)))):
            f.write(f'{g}\t' + '\t'.join('|'.join(sorted(gold[g][c])) for c in LANGS) + f'\t{ud_counts.get(g, 0)}\t\n')

    counts = {
        'ud_tokens': ud_tokens, 'ud_lemmas': len(ud_counts), 'trees_with_corpus_gothic': sum(
            1 for _, gothic, _ in trees if any(g in ud_counts and len(g) >= min_len for g in gothic)),
        'gothic_words_with_any_cognate': len(gold),
        'common_gothic_words': len(common),
        'per_language': {},
    }
    for code in LANGS:
        words = {w for g in common for w in gold[g][code]}
        symbols = {c for w in words for c in w}
        per_word = [len(gold[g][code]) for g in common]
        counts['per_language'][code] = {
            'all_pairs_for_this_language': sum(1 for g in gold if gold[g][code]),
            'known_words_in_common_file': len(words),
            'known_symbols': len(symbols),
            'mean_cognates_per_gothic_word': round(sum(per_word) / len(per_word), 3),
            'gothic_words_with_several_cognates': sum(1 for n in per_word if n > 1),
            'known_words_in_single_file': single_pool[code],
        }
    manifest = {
        'parameters': {'seed': seed, 'min_len': min_len, 'strip_marks': strip_marks},
        'counts': counts,
        'inputs_sha256': {'kaikki-ProtoGermanic.jsonl': bl.sha256(raw / 'kaikki-ProtoGermanic.jsonl')},
    }
    (out / 'got-common.manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    return manifest


def main(argv=None):
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', type=Path, default=here / 'raw')
    ap.add_argument('--out', type=Path, default=here / 'out')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--min-len', type=int, default=3)
    ap.add_argument('--strip-marks', action='store_true', help='remove macrons, dots and other combining marks on every language')
    ap.add_argument('--spotcheck', type=int, default=50)
    args = ap.parse_args(argv)
    print(json.dumps(build(args.raw, args.out, args.seed, args.min_len, args.strip_marks, args.spotcheck)['counts'],
                     indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
