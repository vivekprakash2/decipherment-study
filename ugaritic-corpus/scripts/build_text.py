"""Build the Ugaritic running-text dataset for the segmentation axis from the Copenhagen Ugaritic Corpus and the cognate file.

    python3 -I scripts/build_text.py [--min-len 2]

Needs pyarrow. Every line of the corpus becomes one record: its group (tablet and column), its words converted to the 30-symbol ASCII
transliteration of the cognate file (using the mapping derived by match_cuc.py), and for each word its gold cognates. A word has gold
if its converted form is a word of the cognate file that has Hebrew cognates and is at least --min-len letters long (one-letter
"words" are often fragments of damaged text, so they stay in the text but are not scored). Unreadable signs become '#'.
The known pool is every Hebrew word that is a gold cognate of some Ugaritic word of the cognate file (noiseless, like the Gothic files).

Writes out/uga_text.jsonl, out/uga_text.known.txt and out/text_report.md. The format is read by harness/text.py.
"""
import argparse
import collections
import json
from pathlib import Path

import pyarrow.parquet as pq

HERE = Path(__file__).resolve().parents[1]
FIXED = {c: c for c in 'mltbnrykdphwqgszaiu'}
FIXED.update({'ʿ': '<', 'š': '$', 'ḥ': 'H', 'ṣ': 'S'})
MAPPING = {**FIXED, 'ṯ': 'v', 'ḫ': 'x', 'ġ': '@', 'ṭ': 'T', 'ẓ': 'Z', 'ḏ': '*', 'ś': '&'}  # the best of the 5,040 permutations, see match_cuc.py
UNREADABLE = '#'


def default_cog(name):
    """The Luo et al. Ugaritic-Hebrew file, in the team repo layout (harness-prototype/) or next to a standalone harness checkout."""
    for repo in ('harness-prototype', 'cs7650-decipher'):
        path = HERE.parent / repo / 'data' / 'raw' / 'ugaritic_hebrew' / name
        if path.exists():
            return str(path)
    return str(HERE.parent / 'harness-prototype' / 'data' / 'raw' / 'ugaritic_hebrew' / name)


def gold_map(cog_path):
    gold = collections.defaultdict(set)
    for line in Path(cog_path).read_text(encoding='utf8').split('\n')[1:]:
        if line:
            uga, heb = line.split('\t')
            if uga != '_' and heb != '_':
                for u in uga.split('|'):
                    gold[u] |= set(heb.split('|'))
    return gold


def convert(word):
    return ''.join(MAPPING.get(ch, UNREADABLE) for ch in word)


def words_of(text):
    text = text.replace('[', '').replace(']', '').replace('…', ' ').replace('?', '').replace('-', ' ')
    return text.replace('.', ' ').split()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--min-len', type=int, default=2)
    ap.add_argument('--cog', default=default_cog('uga-heb.no_spe.cog'))
    ap.add_argument('--parquet', default=str(HERE / 'raw' / 'cuc.parquet'))
    ap.add_argument('--out', default=str(HERE / 'out'))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(exist_ok=True)

    gold = gold_map(args.cog)
    known = sorted({h for hs in gold.values() for h in hs})
    records, words, scored, unreadable = [], 0, 0, 0
    scored_types = set()
    for row in pq.read_table(args.parquet).to_pylist():
        ws = [convert(w) for w in words_of(row['text'])]
        if not ws:
            continue
        golds = []
        for w in ws:
            g = sorted(gold.get(w, ())) if (len(w) >= args.min_len and UNREADABLE not in w) else []
            golds.append(g)
            scored += bool(g)
            if g:
                scored_types.add(w)
            unreadable += UNREADABLE in w
        words += len(ws)
        records.append({'group': f"{row['tablet']} {row['column']}", 'ref': row['ref'], 'words': ws, 'gold': golds})

    (out / 'uga_text.jsonl').write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in records) + '\n', encoding='utf8')
    (out / 'uga_text.known.txt').write_text('\n'.join(known) + '\n', encoding='utf8')
    groups = {r['group'] for r in records}
    report = [
        '# Ugaritic running-text dataset (segmentation axis)', '',
        f'- Lines: {len(records)}, groups (tablet columns): {len(groups)}, words: {words} ({unreadable} with an unreadable sign).',
        f'- Scored words (gold, at least {args.min_len} letters): {scored} tokens, {len(scored_types)} word types.',
        f'- Known pool: {len(known)} Hebrew words (every gold cognate of a word of the cognate file).',
        f'- Mean words per line: {words / len(records):.2f}; mean letters per word: '
        f'{sum(len(w) for r in records for w in r["words"]) / words:.2f}.',
    ]
    (out / 'text_report.md').write_text('\n'.join(report) + '\n', encoding='utf8')
    print('\n'.join(report))


if __name__ == '__main__':
    main()
