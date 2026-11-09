"""Check whether the Copenhagen Ugaritic Corpus (CUC) can be matched to the Ugaritic words of the Snyder et al. (2010) cognate file.

    python3 -I scripts/match_cuc.py [--cog path/to/uga-heb.no_spe.cog] [--small path/to/uga-heb.small.no_spe.cog]

Needs pyarrow. Reads raw/cuc.parquet (one row per tablet line, scholarly Latin transliteration, '.' for the word divider, spaces
between words the editors separate). The cognate file uses an ASCII transliteration with 30 symbols. Letters that are the same in
both are mapped to themselves, a few are fixed (aleph variants, ayin, shin, heth, sade). The remaining seven symbols are assigned by
trying every permutation and keeping the one that matches the most corpus word types, so the mapping is derived from the data.

Writes out/match_report.md and out/cuc_words_matched.tsv.
"""
import argparse
import collections
import itertools
from pathlib import Path

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parents[1]
FIXED = {c: c for c in 'mltbnrykdphwqgszaiu'}
FIXED.update({'ʿ': '<', 'š': '$', 'ḥ': 'H', 'ṣ': 'S'})
UNKNOWN_CUC = ['ṯ', 'ḫ', 'ġ', 'ṭ', 'ẓ', 'ḏ', 'ś']
UNKNOWN_SNYDER = ['T', 'v', 'x', '&', '@', 'Z', '*']


def read_cog(path):
    rows = []
    for line in Path(path).read_text(encoding='utf8').split('\n')[1:]:
        if line:
            uga, heb = line.split('\t')
            rows.append((uga, heb))
    all_words = {w for u, _ in rows if u != '_' for w in u.split('|')}
    cognate_words = {w for u, h in rows if u != '_' and h != '_' for w in u.split('|')}
    return all_words, cognate_words


def corpus_words(parquet):
    """Yield (tablet, line ref, [raw word, ...]) after dropping editorial marks (brackets, ellipsis, question marks, hyphens)."""
    for row in pq.read_table(parquet).to_pylist():
        text = row['text'].replace('[', '').replace(']', '').replace('…', ' ').replace('?', '').replace('-', ' ')
        yield row['tablet'], row['ref'], text.replace('.', ' ').split()


def convert(word, mapping):
    out = []
    for ch in word:
        if ch not in mapping:
            return None  # unreadable sign (x), digits, or a letter we do not map
        out.append(mapping[ch])
    return ''.join(out)


def default_cog(name):
    """The Luo et al. Ugaritic-Hebrew file, in the team repo layout (harness-prototype/) or next to a standalone harness checkout."""
    for repo in ('harness-prototype', 'cs7650-decipher'):
        path = HERE.parent / repo / 'data' / 'raw' / 'ugaritic_hebrew' / name
        if path.exists():
            return str(path)
    return str(HERE.parent / 'harness-prototype' / 'data' / 'raw' / 'ugaritic_hebrew' / name)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--cog', default=default_cog('uga-heb.no_spe.cog'))
    ap.add_argument('--small', default=default_cog('uga-heb.small.no_spe.cog'))
    ap.add_argument('--parquet', default=str(HERE / 'raw' / 'cuc.parquet'))
    ap.add_argument('--out', default=str(HERE / 'out'))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(exist_ok=True)

    vocab_all, vocab_cog = read_cog(args.cog)
    _, small_cog = read_cog(args.small)
    lines = list(corpus_words(args.parquet))
    raw_types = collections.Counter(w for _, _, ws in lines for w in ws)

    best = None
    scores = []
    for perm in itertools.permutations(UNKNOWN_SNYDER):
        mapping = {**FIXED, **dict(zip(UNKNOWN_CUC, perm))}
        matched = 0
        for w, n in raw_types.items():
            conv = convert(w, mapping)
            if conv is not None and conv in vocab_all:
                matched += 1
        scores.append((matched, perm))
    scores.sort(reverse=True)
    best_score, best_perm = scores[0]
    mapping = {**FIXED, **dict(zip(UNKNOWN_CUC, best_perm))}

    tokens = convertible = in_all = in_cog = 0
    types_conv, types_all, types_cog = set(), set(), set()
    cog_hits = collections.Counter()
    tablets_with_cog = collections.Counter()
    with open(out / 'cuc_words_matched.tsv', 'w', encoding='utf8') as f:
        f.write('tablet\tref\tposition\traw\tascii\tin_cognate_file\thas_hebrew_cognate\n')
        for tablet, ref, words in lines:
            for i, w in enumerate(words):
                tokens += 1
                conv = convert(w, mapping)
                if conv is None:
                    continue
                convertible += 1
                types_conv.add(conv)
                a, c = conv in vocab_all, conv in vocab_cog
                in_all += a
                in_cog += c
                if a:
                    types_all.add(conv)
                if c:
                    types_cog.add(conv)
                    cog_hits[conv] += 1
                    tablets_with_cog[tablet] += 1
                f.write(f'{tablet}\t{ref}\t{i}\t{w}\t{conv}\t{a}\t{c}\n')

    second = scores[1][0]
    lines_md = [
        '# Copenhagen Ugaritic Corpus against the Snyder et al. cognate file',
        '',
        f'- Corpus: {len(lines)} lines, {len({t for t, _, _ in lines})} tablets, {tokens} word tokens, {len(raw_types)} raw word types.',
        f'- Cognate file `uga-heb.no_spe.cog`: {len(vocab_all)} Ugaritic word types, of which {len(vocab_cog)} have a Hebrew cognate (gold).',
        f'- Symbol mapping: the seven open symbols were assigned by trying all {len(scores)} permutations. Best matches {best_score} corpus types, '
        f'next best {second}. Chosen: ' + ', '.join(f'{c}->{s}' for c, s in zip(UNKNOWN_CUC, best_perm)) + '.',
        f'- Tokens convertible to the 30-symbol alphabet (no unreadable signs): {convertible} ({convertible / tokens:.1%}).',
        f'- Tokens whose form is a word of the cognate file: {in_all} ({in_all / convertible:.1%} of convertible); '
        f'with a Hebrew cognate (usable gold): {in_cog} ({in_cog / convertible:.1%}).',
        f'- Distinct corpus types found in the cognate file: {len(types_all)}; with a Hebrew cognate: {len(types_cog)}.',
        f'- Cognate-file words with a Hebrew cognate that occur in the corpus: {len(types_cog)} of {len(vocab_cog)} ({len(types_cog) / len(vocab_cog):.1%}); '
        f'of the {len(small_cog)} gold words of the small file: {len(types_cog & small_cog)}.',
        f'- Tablets with at least one gold token: {len(tablets_with_cog)}.',
        '',
        'Most frequent gold tokens: ' + ', '.join(f'{w} ({n})' for w, n in cog_hits.most_common(15)) + '.',
    ]
    (out / 'match_report.md').write_text('\n'.join(lines_md) + '\n', encoding='utf8')
    print('\n'.join(lines_md))
    print('\ntop mappings:', [(m, p) for m, p in scores[:3]])


if __name__ == '__main__':
    main()
