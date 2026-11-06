"""Build the lemma-level Gothic-Old Norse dataset in NeuroDecipher `.cog` format.

    python3 scripts/build_lemma.py --pairs 250 --seed 0

Inputs (in raw/, see scripts/fetch_raw.sh): the Proto-Germanic, Old Norse extracts from kaikki.org, and UD Gothic-PROIEL.

How the pairs are found: every Proto-Germanic entry lists its descendants as a nested tree. A Gothic word and an Old Norse
word in the same tree are cognates. Choices (decided 2026-10-23, see docs in the Notion build log):
  * Gothic words must be lemmas of UD Gothic-PROIEL, written in its plain letters (thorn, hwair, no macrons).
  * Old Norse words keep Wiktionary's normalized spelling, lowercased; runic and multi-word forms are dropped.
  * Descendants tagged borrowed, learned borrowing or calque are dropped.
  * Every listed Old Norse form counts as a cognate. Only exact duplicates are removed.
  * Words shorter than --min-len (3) letters are dropped on both sides.
  * Proper nouns are kept and flagged in the provenance file.

Outputs in out/:
  got-non.lemma.noisy.cog        pairs plus unpaired "noise" words, like the Ugaritic small file
  got-non.lemma.pairs_only.cog   every pair, no noise (the noiseless setting)
  got-non.lemma.provenance.tsv   per word: role, is_name flag, part of speech, Proto-Germanic ancestors, corpus count
  got-non.lemma.spotcheck.tsv    random pairs to check by hand
  got-non.lemma.manifest.json    parameters, counts, input checksums
  gothic_not_in_ud.tsv           paired Gothic words missing from the corpus, with the nearest corpus lemma
Noise words are drawn only from words with no known cognate in Wiktionary's trees. The Ugaritic small file was not that
careful (154 of its 514 "noise" words have a cognate in the full file).
"""
from __future__ import annotations

import argparse
import collections
import glob
import hashlib
import json
import random
import sys
import unicodedata
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

GOTHIC_LETTERS = {
    '𐌰': 'a', '𐌱': 'b', '𐌲': 'g', '𐌳': 'd', '𐌴': 'e', '𐌵': 'q', '𐌶': 'z', '𐌷': 'h', '𐌸': 'þ', '𐌹': 'i',
    '𐌺': 'k', '𐌻': 'l', '𐌼': 'm', '𐌽': 'n', '𐌾': 'j', '𐌿': 'u', '𐍀': 'p', '𐍂': 'r', '𐍃': 's', '𐍄': 't',
    '𐍅': 'w', '𐍆': 'f', '𐍇': 'x', '𐍈': 'ƕ', '𐍉': 'o',
}
PLAIN_ALPHABET = set(GOTHIC_LETTERS.values())
BORROWED_TAGS = {'borrowed', 'learned borrowing', 'calque'}
# Paired fractions of the small Ugaritic file (221 of 735 Ugaritic words, 303 of 4,103 Hebrew words).
UGARITIC_PAIRED_LOST = 221 / 735
UGARITIC_PAIRED_KNOWN = 303 / 4103


# ---------------------------------------------------------------------------------------------- word handling

def gothic_script_to_plain(word: str) -> Optional[str]:
    """Gothic script to plain Latin letters, or None if the word contains anything else."""
    word = ''.join(c for c in unicodedata.normalize('NFD', word) if not unicodedata.combining(c))
    if not word or any(c not in GOTHIC_LETTERS for c in word):
        return None
    return ''.join(GOTHIC_LETTERS[c] for c in word)


def normalize_ud_lemma(lemma: str) -> Optional[str]:
    """UD lemma to a plain word: drop reconstruction stars (leading or trailing, as in 'aigan*') and prefix hyphens,
    lowercase, drop accents and diaeresis."""
    word = lemma.replace('*', '').replace('-', '').lower()
    word = ''.join(c for c in unicodedata.normalize('NFD', word) if not unicodedata.combining(c))
    return word if word and all(c in PLAIN_ALPHABET for c in word) else None


def is_latin_word(word: str) -> bool:
    """A single word in Latin letters (accents allowed): no spaces, hyphens, digits or runes."""
    return bool(word) and word.isalpha() and not any('ᚠ' <= c <= '᛿' for c in word)


def walk(nodes: Optional[list]) -> Iterable[dict]:
    for node in nodes or []:
        yield node
        yield from walk(node.get('descendants'))


def levenshtein(a: str, b: str) -> int:
    if len(a) < len(b):
        a, b = b, a
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


# ---------------------------------------------------------------------------------------------- reading inputs

def read_ud(ud_dir: Path) -> Tuple[Dict[str, int], Dict[str, str], int, int]:
    """Return ({lemma: token count}, {lemma: majority UPOS}, tokens, lemmas rejected for odd characters)."""
    counts: Dict[str, int] = collections.Counter()
    pos: Dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    tokens = rejected = 0
    seen_rejected: Set[str] = set()
    for path in sorted(glob.glob(str(ud_dir / '*.conllu'))):
        for line in open(path, encoding='utf8'):
            if line.startswith('#') or not line.strip():
                continue
            cols = line.rstrip('\n').split('\t')
            if '-' in cols[0] or '.' in cols[0]:
                continue  # multiword token ranges and empty nodes
            tokens += 1
            lemma = normalize_ud_lemma(cols[2])
            if lemma is None:
                if cols[2] not in seen_rejected:
                    seen_rejected.add(cols[2])
                    rejected += 1
                continue
            counts[lemma] += 1
            pos[lemma][cols[3]] += 1
    return dict(counts), {l: c.most_common(1)[0][0] for l, c in pos.items()}, tokens, rejected


def read_pg_sets(path: Path) -> List[Tuple[str, Set[str], Set[str]]]:
    """For each Proto-Germanic entry with both a Gothic and an Old Norse descendant: (word, gothic plain forms, Old Norse forms
    as written). Borrowed descendants and non-Latin Old Norse forms are dropped."""
    sets = []
    for line in open(path, encoding='utf8'):
        entry = json.loads(line)
        gothic: Set[str] = set()
        norse: Set[str] = set()
        for node in walk(entry.get('descendants')):
            word = node.get('word')
            if not word:
                continue
            code = node.get('lang_code')
            if code == 'got':
                plain = gothic_script_to_plain(word)
                if plain:
                    gothic.add(plain)
            elif code == 'non':
                tags = set(node.get('tags') or []) | set(node.get('raw_tags') or [])
                if not (tags & BORROWED_TAGS) and is_latin_word(word):
                    norse.add(word)
        if gothic and norse:
            sets.append((entry['word'], gothic, norse))
    return sets


NON_LEMMA_POS = {'character', 'letter', 'symbol', 'punct', 'phrase', 'prefix', 'suffix', 'infix', 'affix'}


def is_norse_lemma_entry(entry: dict) -> bool:
    """True for a dictionary entry, false for an inflected form or alternative spelling of another word (every sense is a
    form_of or alt_of), or for letters, symbols and affixes."""
    senses = entry.get('senses') or []
    if senses and all(('form_of' in s or 'alt_of' in s) for s in senses):
        return False
    return entry.get('pos') not in NON_LEMMA_POS


def read_norse_entries(path: Path) -> Dict[str, Set[str]]:
    """{lowercased Old Norse word: set of parts of speech} for every single-word Latin-letter lemma entry. Inflected forms
    are left out so that noise words look like the dictionary forms in the pairs."""
    pos: Dict[str, Set[str]] = collections.defaultdict(set)
    for line in open(path, encoding='utf8'):
        entry = json.loads(line)
        if is_latin_word(entry['word']) and is_norse_lemma_entry(entry):
            pos[entry['word'].lower()].add(entry['pos'])
    return dict(pos)


# ---------------------------------------------------------------------------------------------- building

def build_gold(sets, ud_lemmas: Set[str], min_len: int):
    """Return (gold, name_flag): gold maps a Gothic word to {'non': set, 'pg': set}; name_flag maps an Old Norse word to
    whether any listed spelling was capitalized."""
    gold: Dict[str, dict] = {}
    name_flag: Dict[str, bool] = {}
    for pg_word, gothic, norse in sets:
        gs = {g for g in gothic if len(g) >= min_len and g in ud_lemmas}
        ns: Dict[str, bool] = {}
        for word in norse:
            low = word.lower()
            if len(low) >= min_len:
                ns[low] = ns.get(low, False) or word[0].isupper()
        if gs and ns:
            for low, cap in ns.items():
                name_flag[low] = name_flag.get(low, False) or cap
            for g in gs:
                entry = gold.setdefault(g, {'non': set(), 'pg': set()})
                entry['non'] |= set(ns)
                entry['pg'].add(pg_word)
    return gold, name_flag


def linked_words(sets) -> Tuple[Set[str], Set[str]]:
    """Every Gothic and Old Norse word that sits in any tree with the other language, before length and corpus filters.
    Noise words must not be among them."""
    got, non = set(), set()
    for _, gothic, norse in sets:
        got |= gothic
        non |= {w.lower() for w in norse}
    return got, non


def choose_noise(pool: List[str], count: int, rng: random.Random, label: str) -> List[str]:
    pool = sorted(pool)
    if count > len(pool):
        print(f'warning: wanted {count} {label} noise words but only {len(pool)} exist; using all', file=sys.stderr)
        count = len(pool)
    return rng.sample(pool, count)


def write_cog(path: Path, rows: List[Tuple[str, str]]):
    with open(path, 'w', encoding='utf8') as f:
        f.write('got\tnon\n')
        for lost, known in rows:
            f.write(f'{lost}\t{known}\n')


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def build(raw: Path, out: Path, pairs: int, seed: int, min_len: int, frac_lost: float, frac_known: float, spotcheck: int):
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)

    ud_counts, ud_pos, ud_tokens, ud_rejected = read_ud(raw / 'UD_Gothic-PROIEL')
    sets = read_pg_sets(raw / 'kaikki-ProtoGermanic.jsonl')
    norse_pos = read_norse_entries(raw / 'kaikki-OldNorse.jsonl')
    ud_set = set(ud_counts)
    gold, name_flag = build_gold(sets, ud_set, min_len)
    linked_got, linked_non = linked_words(sets)
    print(f'UD: {ud_tokens} tokens, {len(ud_set)} lemmas ({ud_rejected} rejected for odd characters)')
    print(f'Proto-Germanic trees with both languages: {len(sets)}; Gothic words with an Old Norse cognate in the corpus: {len(gold)}')

    # Paired Gothic words that Wiktionary lists but the corpus lacks, with the nearest corpus lemma (spelling mismatch check).
    all_paired_got = {g for _, gothic, _ in sets for g in gothic if len(g) >= min_len}
    missing = sorted(all_paired_got - ud_set)
    lemmas_by_len = collections.defaultdict(list)
    for lemma in ud_set:
        lemmas_by_len[len(lemma)].append(lemma)
    with open(out / 'gothic_not_in_ud.tsv', 'w', encoding='utf8') as f:
        f.write('gothic_word\tnearest_ud_lemma\tedit_distance\n')
        for word in missing:
            best = min(((levenshtein(word, c), c) for n in range(len(word) - 1, len(word) + 2) for c in lemmas_by_len.get(n, ())),
                       default=(99, ''))
            f.write(f'{word}\t{best[1]}\t{best[0]}\n')

    def name_of(low: str) -> bool:
        return name_flag.get(low, False) or 'name' in norse_pos.get(low, set())

    def pair_rows(chosen: List[str]):
        return [(g, '|'.join(sorted(gold[g]['non']))) for g in chosen]

    # Pairs-only (noiseless) file: every pair.
    all_chosen = sorted(gold)
    rows_pairs = pair_rows(all_chosen)
    rng_rows = random.Random(seed)
    rng_rows.shuffle(rows_pairs)
    write_cog(out / 'got-non.lemma.pairs_only.cog', rows_pairs)

    # Noisy file: a fixed random sample of pairs plus unpaired words in Ugaritic-like proportions.
    chosen = sorted(rng.sample(all_chosen, pairs)) if pairs < len(all_chosen) else all_chosen
    paired_non = sorted({n for g in chosen for n in gold[g]['non']})
    total_got = round(len(chosen) / frac_lost)
    total_non = round(len(paired_non) / frac_known)
    got_pool = [l for l in ud_set if len(l) >= min_len and l not in linked_got]
    non_pool = [w for w in norse_pos if len(w) >= min_len and w not in linked_non]
    noise_got = choose_noise(got_pool, total_got - len(chosen), rng, 'Gothic')
    noise_non = choose_noise(non_pool, total_non - len(paired_non), rng, 'Old Norse')
    rows = pair_rows(chosen) + [(w, '_') for w in noise_got] + [('_', w) for w in noise_non]
    rng.shuffle(rows)
    write_cog(out / 'got-non.lemma.noisy.cog', rows)

    with open(out / 'got-non.lemma.provenance.tsv', 'w', encoding='utf8') as f:
        f.write('lang\tword\trole\tis_name\tpos\tpg_ancestors\tcorpus_tokens\n')
        for g in sorted(set(chosen) | set(noise_got)):
            role = 'paired' if g in gold and g in chosen else 'noise'
            ancestors = ','.join(sorted(gold[g]['pg'])) if role == 'paired' else ''
            f.write(f'got\t{g}\t{role}\t{ud_pos.get(g) == "PROPN"}\t{ud_pos.get(g, "")}\t{ancestors}\t{ud_counts.get(g, 0)}\n')
        paired_set = set(paired_non)
        pg_of = collections.defaultdict(set)
        for g in chosen:
            for n in gold[g]['non']:
                pg_of[n] |= gold[g]['pg']
        for n in sorted(paired_set | set(noise_non)):
            role = 'paired' if n in paired_set else 'noise'
            f.write(f'non\t{n}\t{role}\t{name_of(n)}\t{"/".join(sorted(norse_pos.get(n, [])))}\t'
                    f'{",".join(sorted(pg_of.get(n, [])))}\t\n')

    with open(out / 'got-non.lemma.spotcheck.tsv', 'w', encoding='utf8') as f:
        f.write('gothic\told_norse_cognates\tproto_germanic\tcorpus_tokens\tcorrect (y/n)\n')
        for g in sorted(random.Random(seed + 1).sample(all_chosen, min(spotcheck, len(all_chosen)))):
            f.write(f'{g}\t{"|".join(sorted(gold[g]["non"]))}\t{",".join(sorted(gold[g]["pg"]))}\t{ud_counts.get(g, 0)}\t\n')

    manifest = {
        'parameters': {'pairs': pairs, 'seed': seed, 'min_len': min_len, 'paired_fraction_lost': frac_lost,
                       'paired_fraction_known': frac_known},
        'counts': {
            'ud_tokens': ud_tokens, 'ud_lemmas': len(ud_set), 'ud_lemmas_rejected': ud_rejected,
            'trees_with_both_languages': len(sets), 'pairs_available': len(gold),
            'gothic_paired_missing_from_ud': len(missing),
            'noisy_pairs': len(chosen), 'noisy_gothic_words': len(chosen) + len(noise_got),
            'noisy_old_norse_words': len(paired_non) + len(noise_non), 'noisy_old_norse_paired': len(paired_non),
            'gothic_noise_pool': len(got_pool), 'old_norse_noise_pool': len(non_pool),
            'names_among_paired_old_norse': sum(1 for n in paired_non if name_of(n)),
        },
        'inputs_sha256': {name: sha256(raw / name) for name in ('kaikki-ProtoGermanic.jsonl', 'kaikki-OldNorse.jsonl')},
    }
    (out / 'got-non.lemma.manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    return manifest


def main(argv=None):
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', type=Path, default=here / 'raw')
    ap.add_argument('--out', type=Path, default=here / 'out')
    ap.add_argument('--pairs', type=int, default=250, help='pairs in the noisy file')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--min-len', type=int, default=3)
    ap.add_argument('--paired-fraction-lost', type=float, default=UGARITIC_PAIRED_LOST)
    ap.add_argument('--paired-fraction-known', type=float, default=UGARITIC_PAIRED_KNOWN)
    ap.add_argument('--spotcheck', type=int, default=50)
    args = ap.parse_args(argv)
    manifest = build(args.raw, args.out, args.pairs, args.seed, args.min_len, args.paired_fraction_lost,
                     args.paired_fraction_known, args.spotcheck)
    print(json.dumps(manifest['counts'], indent=2))


if __name__ == '__main__':
    main()
