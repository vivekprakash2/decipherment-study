"""Build the Gothic running-text dataset for the segmentation axis from UD Gothic-PROIEL and a Gothic-Old Norse cognate file.

    python3 scripts/build_text.py --raw raw [--pairs out/got-non.lemma.pairs_only.cog] [--score all|lemma] [--min-len 3]

Every sentence of the corpus becomes one record: its group (the chapter it belongs to), its words in the plain letters of the cognate files
(lowercase, no diacritics), and for each word its gold cognates. A word has gold if its lemma is a Gothic word of the cognate file, so an
inflected form is scored against the Old Norse cognates of its lemma. That is a harder task than the lemma-level pilots, and the
`--score lemma` option restricts scoring to tokens whose written form is the lemma itself. Words shorter than --min-len are kept in the
text but not scored. Punctuation tokens are dropped.
The known pool is every Old Norse word of the cognate file (noiseless, like the Ugaritic text dataset).

Writes out/got_text.jsonl, out/got_text.known.txt, out/got_text.manifest.json and out/text_report.md (`--name got_text.lemma` writes
the same four files under another name, for the lemma-only variant). The format is read by
harness/text.py in the harness repo, the same as ugaritic-corpus/out/uga_text.jsonl.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
import unicodedata
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_lemma as bl  # noqa: E402

HERE = Path(__file__).resolve().parents[1]
MISSING = '_'
UD_FILES = ('got_proiel-ud-train.conllu', 'got_proiel-ud-dev.conllu', 'got_proiel-ud-test.conllu')


def plain_form(form: str) -> str:
    """A corpus word in the plain letters of the cognate files: lowercase, accents dropped, anything else removed."""
    form = form.lower()
    form = ''.join(c for c in unicodedata.normalize('NFD', form) if not unicodedata.combining(c))
    return ''.join(c for c in form if c in bl.PLAIN_ALPHABET)


def read_pairs(path: Path) -> Dict[str, Set[str]]:
    """{Gothic word: Old Norse cognates} from a two-column .cog file (rows with a missing side are ignored)."""
    lines = path.read_text(encoding='utf8').split('\n')
    if lines[0] != 'got\tnon':
        raise ValueError(f'{path}: expected the header "got<TAB>non", found {lines[0]!r}')
    gold: Dict[str, Set[str]] = collections.defaultdict(set)
    for line in lines[1:]:
        if line:
            got, non = line.split('\t')
            if got != MISSING and non != MISSING:
                gold[got] |= set(non.split('|'))
    return dict(gold)


def read_sentences(ud_dir: Path) -> Iterable[Tuple[str, str, List[Tuple[str, str, str]]]]:
    """Yield (chapter, sentence id, [(form, lemma, upos)]) in corpus order. Multiword token ranges and empty nodes are skipped."""
    for name in UD_FILES:
        source, sent_id, tokens = '', '', []
        for line in list((ud_dir / name).read_text(encoding='utf8').split('\n')) + ['']:
            if line.startswith('# source = '):
                source = line[len('# source = '):].replace('The Gothic Bible, ', '')
            elif line.startswith('# sent_id = '):
                sent_id = line[len('# sent_id = '):]
            elif line.startswith('#'):
                continue
            elif not line.strip():
                if tokens:
                    yield source, sent_id, tokens
                tokens = []
            else:
                cols = line.split('\t')
                if '-' in cols[0] or '.' in cols[0]:
                    continue
                tokens.append((cols[1], cols[2], cols[3]))


def build_records(ud_dir: Path, gold: Dict[str, Set[str]], min_len: int, score: str):
    records, counts = [], collections.Counter()
    scored_types: Set[str] = set()
    scored_lemmas: Set[str] = set()
    for source, sent_id, tokens in read_sentences(ud_dir):
        words, golds = [], []
        for form, lemma, upos in tokens:
            counts['tokens_in_corpus'] += 1
            if upos == 'PUNCT':
                counts['punctuation_dropped'] += 1
                continue
            word = plain_form(form)
            if not word:
                counts['empty_after_cleaning_dropped'] += 1
                continue
            lemma_plain = bl.normalize_ud_lemma(lemma)
            cognates = sorted(gold.get(lemma_plain, ())) if lemma_plain else []
            if len(word) < min_len or (score == 'lemma' and word != lemma_plain):
                cognates = []
            words.append(word)
            golds.append(cognates)
            counts['words'] += 1
            if cognates:
                counts['scored_tokens'] += 1
                counts['scored_tokens_form_is_lemma'] += word == lemma_plain
                scored_types.add(word)
                scored_lemmas.add(lemma_plain)
        if words:
            records.append({'group': source, 'ref': sent_id, 'words': words, 'gold': golds})
    counts['scored_types'] = len(scored_types)
    counts['scored_lemmas'] = len(scored_lemmas)
    return records, dict(counts)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def report_lines(records: List[dict], counts: Dict, known: List[str], args) -> List[str]:
    words = counts['words']
    scored = counts.get('scored_tokens', 0)
    lemma_share = counts.get('scored_tokens_form_is_lemma', 0) / scored if scored else 0.0
    groups = {r['group'] for r in records}
    return [
        '# Gothic running-text dataset (segmentation axis)', '',
        f'- Source: UD Gothic-PROIEL (Wulfila New Testament), {counts["tokens_in_corpus"]} tokens; '
        f'{counts.get("punctuation_dropped", 0)} punctuation tokens dropped.',
        f'- Lines (sentences): {len(records)}, groups (chapters): {len(groups)}, words: {words}.',
        f'- Scoring rule: `{args.score}`, minimum {args.min_len} letters. Gold comes from the lemma of each token.',
        f'- Scored words: {scored} tokens ({scored / words:.1%} of the words), {counts["scored_types"]} word types, '
        f'{counts["scored_lemmas"]} lemmas.',
        f'- Scored tokens written exactly as their lemma: {lemma_share:.1%}; the rest are inflected forms.',
        f'- Known pool: {len(known)} Old Norse words (every cognate of a Gothic word of {Path(args.pairs).name}).',
        f'- Mean words per line: {words / len(records):.2f}; mean letters per word: '
        f'{sum(len(w) for r in records for w in r["words"]) / words:.2f}.',
    ]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', default=str(HERE / 'raw'), help='directory that holds UD_Gothic-PROIEL (scripts/fetch_raw.sh fills it)')
    ap.add_argument('--pairs', default=str(HERE / 'out' / 'got-non.lemma.pairs_only.cog'))
    ap.add_argument('--out', default=str(HERE / 'out'))
    ap.add_argument('--min-len', type=int, default=3)
    ap.add_argument('--score', choices=('all', 'lemma'), default='all')
    ap.add_argument('--name', default='got_text', help='base name of the output files')
    args = ap.parse_args()

    ud_dir = Path(args.raw) / 'UD_Gothic-PROIEL'
    gold = read_pairs(Path(args.pairs))
    known = sorted({n for cognates in gold.values() for n in cognates})
    records, counts = build_records(ud_dir, gold, args.min_len, args.score)

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f'{args.name}.jsonl').write_text('\n'.join(json.dumps(r, ensure_ascii=False) for r in records) + '\n', encoding='utf8')
    (out / f'{args.name}.known.txt').write_text('\n'.join(known) + '\n', encoding='utf8')
    manifest = {
        'score': args.score, 'min_len': args.min_len, 'pairs_file': Path(args.pairs).name, 'counts': counts,
        'known_pool': len(known), 'sha256': {Path(args.pairs).name: sha256(Path(args.pairs)),
                                             **{n: sha256(ud_dir / n) for n in UD_FILES}},
    }
    (out / f'{args.name}.manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    report = report_lines(records, counts, known, args)
    (out / ('text_report.md' if args.name == 'got_text' else f'{args.name}.report.md')).write_text('\n'.join(report) + '\n', encoding='utf8')
    print('\n'.join(report))


if __name__ == '__main__':
    main()
