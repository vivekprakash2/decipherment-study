"""Turn running text into a word list of chunks, so a word-list method can run the segmentation axis.

    python -m harness.text_wordlist build --text uga_text.jsonl --known-vocab uga_text.known.txt \\
        --lost uga --known heb --ratio 0.5 --seed 1 --out runs/segmentation/uga_text_seg_ratio_0.5_seed1
    python -m harness.text_wordlist build ... --gold-chunks-only   # train only on chunks that contain a cognate
    python -m harness.text_wordlist score --run-dir runs/segmentation/uga_text_seg_ratio_0.5_seed1 \\
        --pred runs/segmentation/uga_text_seg_ratio_0.5_seed1/nd_preds.tsv --rule initial --json

NeuroDecipher reads a list of words and cannot read unbroken text. `build` removes a fraction of the word
boundaries (`harness.text.segment`; line breaks stay, so a tablet column or a chapter never becomes one
string) and writes one word-list item per distinct chunk string. `adapters/neurodecipher.py` then trains on
that run directory unchanged. The gold of an item is the union of the gold of every token inside every chunk
with that string, which is how the `.cog` reader already treats a word type that occurs in several rows.

`score` reports A@1, A@10 and MRR over every gold token, so the denominator does not change with the level.
A token takes the ranking of its chunk. `--rule initial` counts a token only when it starts its chunk, which
is as close as a word-list prediction can come to Luo et al. (2021)'s rule that the span starts at the word.
`--rule any` counts a token wherever it sits in the chunk. Both are scored; `initial` is the headline. A
chunk longer than `--max-chunk-chars` (0 means no cap) is withheld from the method and its tokens are misses
under both rules. The chance floor is scaled by the share of tokens that can score, as in `harness/evaluate.py`.

`words_changed` in the manifest is the share of gold tokens that no longer stand as a chunk of their own, so the
method sees them in a different form. It is the segmentation entry of the x-axis the other axes share (D44).
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .dataset import Dataset, Item
from .evaluate import KS, chance_floor, rank_of_first_hit, read_predictions
from .rundir import read_items, read_vocab, write_run
from .text import read_text_dataset, read_tokens, segment

RULES = ('initial', 'any')


def chunk_items(chunks: List[str], tokens, max_chunk_chars: int, gold_only: bool = False) -> Tuple[List[Item], List[Tuple[int, Optional[int], str, bool]]]:
    """One item per distinct chunk string, in order of first appearance. A chunk longer than `max_chunk_chars`
    (when that is positive) is withheld: it gets no item, and every gold token inside it is a miss.

    With `gold_only`, a chunk string whose tokens have no gold between them is left out of the training list the
    same way (no item). It holds no gold token, so the score and its denominator do not change. A string kept once
    with gold stays, including later copies of it that happen to carry none.

    Returns (items, rows) where each row is (chunk id, item id or None, text, withheld). The gold of an item is
    the union of the gold of the tokens in every kept chunk with that string.
    """
    by_chunk: Dict[int, list] = defaultdict(list)
    for token in tokens:
        by_chunk[token.chunk].append(token)
    gold: Dict[str, set] = {}
    order: List[str] = []
    rows = []
    for i, chunk in enumerate(chunks):
        withheld = max_chunk_chars > 0 and len(chunk) > max_chunk_chars
        if withheld:
            rows.append((i, None, chunk, True))
            continue
        if chunk not in gold:
            gold[chunk] = set()
            order.append(chunk)
        for token in by_chunk[i]:
            gold[chunk] |= set(token.gold)
        rows.append((i, None, chunk, False))
    if gold_only:
        order = [form for form in order if gold[form]]
    index = {form: n for n, form in enumerate(order)}
    items = [Item(n, form, form, frozenset(gold[form])) for n, form in enumerate(order)]
    rows = [(i, None if withheld or text not in index else index[text], text, withheld) for i, _, text, withheld in rows]
    return items, rows


def initial_share(tokens) -> float:
    """The share of gold tokens that start their chunk: the most `--rule initial` can ever score."""
    if not tokens:
        return 0.0
    return sum(token.start == 0 for token in tokens) / len(tokens)


def merged_share(chunks, tokens) -> float:
    """The share of gold tokens whose chunk is more than the token itself: the words whose form the method sees changed.
    `chunks` maps a chunk id to its text (a list or a dict)."""
    if not tokens:
        return 0.0
    return sum(chunks[token.chunk] != token.form for token in tokens) / len(tokens)


def run_words_changed(run_dir) -> Optional[float]:
    """`merged_share` from a run directory's chunks.tsv and tokens.tsv, or None if they are missing."""
    run = Path(run_dir)
    if not (run / 'chunks.tsv').exists() or not (run / 'tokens.tsv').exists():
        return None
    texts = {}
    for line in (run / 'chunks.tsv').read_text(encoding='utf8').splitlines()[1:]:
        if line:
            chunk, _item, text = line.split('\t', 2)
            texts[int(chunk)] = text
    return merged_share(texts, read_tokens(run))


def build_run(ds, ratio: float, seed: int, out_dir, max_chunk_chars: int = 0, gold_only: bool = False) -> Path:
    """Write a word-list run directory for one segmentation level, plus `chunks.tsv` and `tokens.tsv`.

    `gold_only` trains on chunk types that contain a gold token (the noiseless setting). The default keeps every
    chunk type, which is the run already queued.
    """
    chunks, tokens, seg_stats = segment(ds, ratio, False, seed)
    items, rows = chunk_items(chunks, tokens, max_chunk_chars, gold_only)
    withheld = sum(is_withheld for *_, is_withheld in rows)
    no_gold = sum(item is None and not is_withheld for _, item, _, is_withheld in rows)
    stats = {
        'axis': 'segmentation', 'ratio': ratio, 'join_lines': False, 'seed': seed,
        'max_chunk_chars': max_chunk_chars, 'gold_chunks_only': gold_only,
        'boundaries': seg_stats['boundaries'], 'boundaries_kept': seg_stats['boundaries_kept'],
        'realized_ratio': seg_stats['realized_ratio'], 'chunks': seg_stats['chunks'],
        'chunks_withheld': withheld, 'chunks_no_gold': no_gold, 'items': len(items),
        'mean_chunk_chars': seg_stats['mean_chunk_chars'], 'scored_tokens': len(tokens),
        'initial_share': initial_share(tokens), 'words_changed': merged_share(chunks, tokens),
    }
    wordlist = Dataset(ds.lost_lang, ds.known_lang, items, list(ds.known_vocab), meta=dict(ds.meta))
    out = write_run(wordlist, wordlist, [stats], out_dir)
    with (out / 'chunks.tsv').open('w', encoding='utf8') as f:
        f.write('chunk\titem\ttext\n')
        for chunk_id, item_id, text, _withheld in rows:
            f.write(f'{chunk_id}\t{"" if item_id is None else item_id}\t{text}\n')
    with (out / 'tokens.tsv').open('w', encoding='utf8') as f:
        f.write('id\tchunk\tstart\tend\tform\tgold\n')
        for token in tokens:
            f.write(f'{token.id}\t{token.chunk}\t{token.start}\t{token.end}\t{token.form}\t{"|".join(sorted(token.gold))}\n')
    manifest = json.loads((out / 'manifest.json').read_text(encoding='utf8'))
    for key in ('initial_share', 'words_changed', 'realized_ratio', 'chunks', 'mean_chunk_chars', 'max_chunk_chars',
                'chunks_withheld', 'chunks_no_gold', 'gold_chunks_only', 'items'):
        manifest[key] = stats[key]
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    return out


def read_chunk_map(run_dir) -> Dict[int, Optional[int]]:
    """chunk id -> item id, or None when the chunk was withheld."""
    out: Dict[int, Optional[int]] = {}
    for line in (Path(run_dir) / 'chunks.tsv').read_text(encoding='utf8').splitlines()[1:]:
        if not line:
            continue
        chunk, item, _text = line.split('\t', 2)
        out[int(chunk)] = None if item == '' else int(item)
    return out


def score_run(run_dir, pred_path, rule: str) -> dict:
    """Score one ranking over every gold token. `rule` is `initial` (the token starts its chunk) or `any`."""
    if rule not in RULES:
        raise ValueError(f'rule must be one of {RULES}')
    run = Path(run_dir)
    tokens = read_tokens(run)
    chunk_of = read_chunk_map(run)
    items = read_items(run)['kept']
    pool = read_vocab(run)
    preds = read_predictions(pred_path, items, key='id')
    pool_set = set(pool)

    hits = {k: 0 for k in KS}
    rr = 0.0
    eligible = []
    max_len = max([len(p) for p in preds.values()] + [max(KS)])
    for token in tokens:
        item = chunk_of.get(token.chunk)
        if item is None or (rule == 'initial' and token.start != 0):
            continue
        eligible.append(token)
        rank = rank_of_first_hit(preds.get(item, []), token.gold)
        if rank is None:
            continue
        for k in KS:
            hits[k] += rank <= k
        rr += 1.0 / rank
    n = len(tokens)
    scale = len(eligible) / n if n else 0.0
    floor = chance_floor(len(pool), [len(token.gold & pool_set) or 1 for token in eligible], max_len)
    return {
        'n_scored': n, 'n_dropped': n - len(eligible), 'n_pool': len(pool),
        'max_list_len': max_len, 'denominator': 'all', 'rule': rule,
        **{f'A@{k}': (hits[k] / n if n else 0.0) for k in KS},
        'MRR': rr / n if n else 0.0,
        'floor': {k: v * scale for k, v in floor.items()},
    }


def token_table(run_dir) -> Optional[List[str]]:
    """One line per gold token: where it sits, and the rank each method gave its own gold inside the chunk's ranking."""
    run = Path(run_dir)
    if not (run / 'tokens.tsv').exists():
        return None
    tokens = read_tokens(run)
    chunk_of = read_chunk_map(run)

    def preds(name):
        path = run / name
        out = {}
        if path.exists():
            for line in path.read_text(encoding='utf8').splitlines():
                cells = line.split('\t')
                if cells and cells[0] != '':
                    out[cells[0]] = [c for c in cells[1:] if c]
        return out

    nd, edit = preds('nd_preds.tsv'), preds('edit_preds.tsv')
    lines = ['id\tchunk\tstart\tform\tgold\tinitial\twithheld\tnd_rank\tnd_top1\tedit_rank\tedit_top1']
    for token in tokens:
        item = chunk_of.get(token.chunk)
        cells = [str(token.id), str(token.chunk), str(token.start), token.form, '|'.join(sorted(token.gold)),
                 '1' if token.start == 0 else '0', '0' if item is not None else '1']
        for ranked in ((nd.get(str(item), []) if item is not None else []), (edit.get(str(item), []) if item is not None else [])):
            rank = rank_of_first_hit(ranked, token.gold)
            cells += ['' if rank is None else str(rank), ranked[0] if ranked else '']
        lines.append('\t'.join(cells))
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='cmd', required=True)

    b = sub.add_parser('build', help='segmentation level -> a word-list run directory of chunks')
    b.add_argument('--text', required=True, help='JSONL of lines: group, ref, words, gold')
    b.add_argument('--known-vocab', required=True, help='one known-language word per line')
    b.add_argument('--lost', default='lost')
    b.add_argument('--known', default='known')
    b.add_argument('--ratio', type=float, required=True, help='fraction of word boundaries kept (1 = fully segmented, 0 = no spaces)')
    b.add_argument('--seed', type=int, default=0)
    b.add_argument('--max-chunk-chars', type=int, default=0, help='withhold chunks longer than this (0 = no cap); their tokens count as misses')
    b.add_argument('--gold-chunks-only', action='store_true',
                   help='train only on chunk types that contain a gold token; the score is unchanged')
    b.add_argument('--out', required=True)

    s = sub.add_parser('score', help='score a word-list ranking over the gold tokens of a segmentation run')
    s.add_argument('--run-dir', required=True)
    s.add_argument('--pred', required=True)
    s.add_argument('--rule', choices=RULES, required=True)
    s.add_argument('--json', action='store_true')
    args = ap.parse_args(argv)

    if args.cmd == 'build':
        ds = read_text_dataset(args.text, args.known_vocab, args.lost, args.known)
        out = build_run(ds, args.ratio, args.seed, args.out, args.max_chunk_chars, args.gold_chunks_only)
        manifest = json.loads((out / 'manifest.json').read_text(encoding='utf8'))
        print(f"wrote {out}  chunks={manifest['chunks']} items={manifest['items']} scored_tokens={manifest['axes'][0]['scored_tokens']} "
              f"realized_ratio={manifest['realized_ratio']:.3f} mean_chunk_chars={manifest['mean_chunk_chars']:.1f} "
              f"initial_share={manifest['initial_share']:.3f} withheld={manifest['chunks_withheld']}")
        return
    res = score_run(args.run_dir, args.pred, args.rule)
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(f"rule={res['rule']} scored={res['n_scored']} (no ranking under this rule: {res['n_dropped']}) pool={res['n_pool']}")
        for k in ('A@1', 'A@10', 'MRR'):
            print(f"  {k:5s} {res[k]:.4f}   chance floor {res['floor'][k]:.5f}")


if __name__ == '__main__':
    main()
