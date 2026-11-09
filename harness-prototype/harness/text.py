"""Running-text datasets and the segmentation axis.

The word-list axes work on word types. Segmentation needs running text: lines of words whose boundaries can be removed. A text
dataset is a list of lines, grouped (for a tablet, a column of one), each line a list of words, and each word with the known-language
words that are its gold cognates (an empty set when it has none). Only words with gold are scored, but all words stay in the text, so
the method sees realistic running text around them.

Segmentation corrupts the boundaries and nothing else. For every boundary between two consecutive words, a fraction `ratio` of the
boundaries is kept, which is the "whitespace ratio" of Luo et al. (2021): ratio 1 leaves the text fully segmented (the zero-corruption
case), ratio 0 removes every space. Lines are a second kind of division. With `join_lines` false, a line break always stays and chunks
never span lines. With it true, a line break is kept with the same probability as a space, so at ratio 0 a whole group (a tablet
column) becomes one unbroken chunk, which is the second step of the proposal's "remove spaces, then all line and punctuation divisions".

A corrupted text is a list of chunks (strings with no boundary inside) and, for every scored word, its chunk, its start and end offset.
Gold never changes. Run directory:

    chunks.tsv        chunk id and its text
    tokens.tsv        scored words: token id, chunk id, start, end (end exclusive), the original word, gold known words (| separated)
    known_vocab.txt   candidate pool, one known word per line
    manifest.json     parameters, seed and realized statistics
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

UNREADABLE = '#'  # Stands for a sign that could not be read. It is never part of a gold word.


@dataclass
class TextLine:
    group: str          # Lines of one group are consecutive text, for example one column of a tablet.
    ref: str            # A label for the line, kept for traceability.
    words: List[str]
    gold: List[frozenset]  # One set per word, the known words that are cognate with it.


@dataclass
class TextDataset:
    lost_lang: str
    known_lang: str
    lines: List[TextLine]
    known_vocab: List[str]
    meta: Dict = field(default_factory=dict)


@dataclass
class Token:
    id: int
    chunk: int
    start: int
    end: int
    form: str
    gold: frozenset


def read_text_dataset(jsonl, known_vocab_path, lost_lang: str = 'lost', known_lang: str = 'known') -> TextDataset:
    lines = []
    for row in Path(jsonl).read_text(encoding='utf8').splitlines():
        if not row:
            continue
        r = json.loads(row)
        if len(r['words']) != len(r['gold']):
            raise ValueError(f"line {r.get('ref')}: {len(r['words'])} words but {len(r['gold'])} gold lists")
        lines.append(TextLine(r['group'], r.get('ref', ''), r['words'], [frozenset(g) for g in r['gold']]))
    vocab = sorted({w for w in Path(known_vocab_path).read_text(encoding='utf8').split('\n') if w})
    return TextDataset(lost_lang, known_lang, lines, vocab, {'source': str(jsonl)})


def segment(ds: TextDataset, ratio: float, join_lines: bool, seed: int) -> Tuple[List[str], List[Token], Dict]:
    """Remove a fraction (1 - ratio) of the boundaries. Returns (chunks, scored tokens, stats)."""
    if not 0 <= ratio <= 1:
        raise ValueError('ratio must be in [0, 1]')
    rng = random.Random(f'segmentation:{seed}')
    chunks: List[str] = []
    tokens: List[Token] = []
    current: List[str] = []
    length = 0
    pending: List[Tuple[int, int, str, frozenset]] = []  # (start, end, form, gold) of the scored words in the open chunk

    def close():
        nonlocal current, length, pending
        if current:
            chunk_id = len(chunks)
            chunks.append(''.join(current))
            for start, end, form, gold in pending:
                tokens.append(Token(len(tokens), chunk_id, start, end, form, gold))
        current, length, pending = [], 0, []

    boundaries = kept = 0
    previous_group = None
    for line in ds.lines:
        new_group = line.group != previous_group
        for i, (word, gold) in enumerate(zip(line.words, line.gold)):
            if new_group and i == 0:
                close()  # A new group never continues the chunk of the last one.
            elif current:
                if i == 0 and not join_lines:
                    close()  # A line break always stays unless lines are joined; it is not counted as a boundary.
                else:
                    boundaries += 1
                    if rng.random() < ratio:  # The boundary is kept, so the chunk ends here.
                        kept += 1
                        close()
            current.append(word)
            if gold:
                pending.append((length, length + len(word), word, gold))
            length += len(word)
        previous_group = line.group
    close()

    stats = {
        'axis': 'segmentation', 'ratio': ratio, 'join_lines': join_lines, 'seed': seed,
        'boundaries': boundaries, 'boundaries_kept': kept, 'realized_ratio': kept / boundaries if boundaries else 1.0,
        'chunks': len(chunks), 'mean_chunk_chars': sum(map(len, chunks)) / len(chunks) if chunks else 0.0,
        'scored_tokens': len(tokens), 'words': sum(len(line.words) for line in ds.lines),
    }
    return chunks, tokens, stats


def write_text_run(ds: TextDataset, chunks: List[str], tokens: List[Token], stats: Dict, out_dir) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / 'chunks.tsv').write_text(''.join(f'{i}\t{c}\n' for i, c in enumerate(chunks)), encoding='utf8')
    with (out / 'tokens.tsv').open('w', encoding='utf8') as f:
        f.write('id\tchunk\tstart\tend\tform\tgold\n')
        for t in tokens:
            f.write(f'{t.id}\t{t.chunk}\t{t.start}\t{t.end}\t{t.form}\t{"|".join(sorted(t.gold))}\n')
    (out / 'known_vocab.txt').write_text('\n'.join(ds.known_vocab) + '\n', encoding='utf8')
    manifest = {'source': ds.meta.get('source'), 'lost_lang': ds.lost_lang, 'known_lang': ds.known_lang, 'axes': [stats],
                'chunks': len(chunks), 'scored_tokens': len(tokens)}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    return out


def read_chunks(run_dir) -> List[str]:
    chunks = {}
    for line in (Path(run_dir) / 'chunks.tsv').read_text(encoding='utf8').splitlines():
        if line:
            i, _, text = line.partition('\t')
            chunks[int(i)] = text
    return [chunks[i] for i in range(len(chunks))]


def read_tokens(run_dir) -> List[Token]:
    rows = (Path(run_dir) / 'tokens.tsv').read_text(encoding='utf8').splitlines()[1:]
    out = []
    for row in rows:
        if row:
            i, chunk, start, end, form, gold = row.split('\t')
            out.append(Token(int(i), int(chunk), int(start), int(end), form, frozenset(g for g in gold.split('|') if g)))
    return out
