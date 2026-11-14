"""Measure how many Gothic words would have a Latin cognate, i.e. what adding Latin to the relatedness ladder would cost.

    python3 scripts/measure_latin.py --raw raw

Latin cognates come from the Proto-Indo-European extract (kaikki-ProtoIndoEuropean.jsonl). A Gothic word is linked to a Latin word when
a PIE entry lists both a Proto-Germanic descendant that is a headword of the Gothic word's Proto-Germanic tree and the Latin word (or
lists the Gothic word itself). Latin descendants tagged borrowed, learned borrowing or calque are dropped. Nothing is written to the
relatedness files; this only reports counts and a few examples to out/latin_shrink.md.
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import unicodedata
from pathlib import Path

_dir = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location('build_relatedness', _dir / 'build_relatedness.py')
br = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(br)
bl = br.bl


def strip(word: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', word.lower().lstrip('*')) if not unicodedata.combining(c))


def read_pie(path: Path):
    """({Proto-Germanic headword: Latin words of the PIE entries that list it}, {Gothic word: Latin words of the entries that list it}, borrowed dropped)."""
    pg_latin = collections.defaultdict(set)
    got_latin = collections.defaultdict(set)
    borrowed = 0
    for line in open(path, encoding='utf8'):
        entry = json.loads(line)
        latin, germanic, gothic = set(), set(), set()
        for node in bl.walk(entry.get('descendants')):
            word, code = node.get('word'), node.get('lang_code')
            if not word:
                continue
            tags = set(node.get('tags') or []) | set(node.get('raw_tags') or [])
            if code == 'la':
                if tags & bl.BORROWED_TAGS:
                    borrowed += 1
                elif bl.is_latin_word(word.lstrip('*')):
                    latin.add(strip(word))
            elif code == 'gem-pro':
                germanic.add(strip(word))
            elif code == 'got':
                plain = bl.gothic_script_to_plain(word)
                if plain:
                    gothic.add(plain)
        for h in germanic:
            pg_latin[h] |= latin
        for g in gothic:
            got_latin[g] |= latin
    return pg_latin, got_latin, borrowed


def main(argv=None):
    here = _dir.parent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', type=Path, default=here / 'raw')
    ap.add_argument('--out', type=Path, default=here / 'out')
    ap.add_argument('--min-len', type=int, default=3)
    args = ap.parse_args(argv)

    ud_counts, _, _, _ = bl.read_ud(args.raw / 'UD_Gothic-PROIEL')
    trees = br.read_trees(args.raw / 'kaikki-ProtoGermanic.jsonl')
    gold = br.build_gold(trees, set(ud_counts), args.min_len, False)
    common = br.common_words(gold)
    pg_latin, got_latin, borrowed = read_pie(args.raw / 'kaikki-ProtoIndoEuropean.jsonl')
    heads = collections.defaultdict(set)
    for headword, gothic, _ in trees:
        for g in gothic:
            heads[g].add(strip(headword))

    def latin(g):
        words = set(got_latin.get(g, ()))
        for h in heads.get(g, ()):
            words |= pg_latin.get(h, set())
        return {w for w in words if len(w) >= args.min_len}

    with_latin = [g for g in common if latin(g)]
    sizes = [len(latin(g)) for g in with_latin]
    lines = [
        '# What adding Latin would cost', '',
        f'- Gothic corpus lemmas with an Old Norse cognate: {sum(1 for g in gold if gold[g]["non"])}; with a cognate in Old Norse, Old English and Proto-Germanic (the common set): {len(common)}.',
        f'- Common words that also have a Latin cognate: **{len(with_latin)}** ({len(with_latin) / len(common):.0%}). Adding Latin to the common set shrinks it from {len(common)} to {len(with_latin)}.',
        f'- Gothic words with a Latin cognate, whatever else they have: {sum(1 for g in gold if latin(g))} of {len(gold)}.',
        f'- Latin cognates per Gothic word (of the {len(with_latin)}): mean {sum(sizes) / len(sizes):.1f}, median {sorted(sizes)[len(sizes) // 2]}, maximum {max(sizes)}.',
        f'- Latin descendants dropped as borrowed: {borrowed}.',
        '', 'The Latin sets are root-level: the Proto-Indo-European entry lists the Latin words that come from the same root, so a Gothic word '
        'gets every Latin derivative of its root. Examples (not a precision measurement):', '',
        '| Gothic | Latin | Old Norse |', '|---|---|---|',
    ]
    for g in with_latin[:15]:
        lines.append(f'| {g} | {", ".join(sorted(latin(g))[:5])} | {", ".join(sorted(gold[g]["non"])[:2])} |')
    report = '\n'.join(lines) + '\n'
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / 'latin_shrink.md').write_text(report, encoding='utf8')
    print(report)


if __name__ == '__main__':
    main()
