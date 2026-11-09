"""Write and read a corrupted dataset as a self-contained "run directory".

    corrupted.cog   Same format as the input. The lost column holds corrupted forms, and the gold
                    known words stay in the same row, so existing NeuroDecipher code can read it.
                    Lost words dropped by corruption have `_` on the lost side.
    items.tsv       id, original, corrupted form, and the gold known words (| separated).
    known_vocab.txt Candidate pool, one word per line.
    manifest.json   Every axis applied, its parameters and seed, and realized statistics.

`evaluate` needs only `items.tsv`, `known_vocab.txt` and a predictions file.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from .dataset import Dataset, Item, MISSING


def write_run(ds: Dataset, original: Dataset, stats: List[Dict], out_dir) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    kept_ids = {it.id for it in ds.items}
    by_id = {it.id: it for it in ds.items}
    with (out / 'items.tsv').open('w', encoding='utf8') as f:
        f.write('id\toriginal\tform\tgold\n')
        for it in ds.items:
            f.write(f'{it.id}\t{it.original}\t{it.form}\t{"|".join(sorted(it.gold))}\n')

    # Gold for items that damage erased. Evaluation counts them as misses unless told otherwise.
    # Items removed by subsampling (`ds.excluded`) are left out of the evaluation set entirely.
    with (out / 'dropped.tsv').open('w', encoding='utf8') as f:
        f.write('id\toriginal\tgold\n')
        for it in original.items:
            if it.id not in kept_ids and it.id not in ds.excluded and it.gold:
                f.write(f'{it.id}\t{it.original}\t{"|".join(sorted(it.gold))}\n')

    with (out / 'corrupted.cog').open('w', encoding='utf8') as f:
        f.write(f'{ds.lost_lang}\t{ds.known_lang}\n')
        used = set()
        for it in original.items:
            known = '|'.join(sorted(it.gold)) if it.gold else MISSING
            used |= it.gold
            lost = by_id[it.id].form if it.id in kept_ids else MISSING
            if lost == MISSING and known == MISSING:
                continue
            f.write(f'{lost}\t{known}\n')
        for w in ds.known_vocab:  # Known-only words keep the pool intact.
            if w not in used:
                f.write(f'{MISSING}\t{w}\n')

    (out / 'known_vocab.txt').write_text('\n'.join(ds.known_vocab) + '\n', encoding='utf8')
    manifest = {'source': ds.meta.get('source'), 'lost_lang': ds.lost_lang, 'known_lang': ds.known_lang,
                'axes': stats, 'items_kept': len(ds.items), 'items_scored': len(ds.scored)}
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    return out


def read_items(run_dir) -> Dict[str, List[Item]]:
    """Return {'kept': [...], 'dropped': [...]} with gold sets filled in."""
    run = Path(run_dir)
    kept, dropped = [], []
    with (run / 'items.tsv').open(encoding='utf8') as f:
        next(f)
        for line in f:
            i, orig, form, gold = line.rstrip('\n').split('\t')
            kept.append(Item(int(i), orig, form, frozenset(g for g in gold.split('|') if g)))
    with (run / 'dropped.tsv').open(encoding='utf8') as f:
        next(f)
        for line in f:
            i, orig, gold = line.rstrip('\n').split('\t')
            dropped.append(Item(int(i), orig, '', frozenset(g for g in gold.split('|') if g)))
    return {'kept': kept, 'dropped': dropped}


def read_vocab(run_dir) -> List[str]:
    return [w for w in (Path(run_dir) / 'known_vocab.txt').read_text(encoding='utf8').split('\n') if w]
