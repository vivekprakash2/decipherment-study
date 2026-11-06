"""Build the stem-level Gothic-Old Norse dataset from the lemma-level files.

    python3 scripts/build_lemma.py --pairs 250 --seed 0     # first
    python3 scripts/build_stem.py --seed 0

Every word of the lemma-level noisy and pairs-only files is replaced by its stem (scripts/stemmers.py), so the two versions
use exactly the same words and can be compared directly. What changes:
  * Words with the same stem merge into one row, and their cognate stems are joined with |.
  * A noise word whose stem equals the stem of a paired word is dropped. It would otherwise be a second copy of that word.
  * Repeated noise stems are kept once.
Outputs in out/: got-non.stem.noisy.cog, got-non.stem.pairs_only.cog, got-non.stem.provenance.tsv (each stem with the
lemmas it came from), got-non.stem.manifest.json.
"""
from __future__ import annotations

import argparse
import collections
import json
import random
import sys
from pathlib import Path
from typing import Callable, Dict, List, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
from stemmers import GOTHIC_ENDINGS, NORSE_ENDINGS, gothic_stem, norse_stem  # noqa: E402

MISSING = '_'


def read_cog(path: Path):
    """Return (paired rows [(gothic, [old norse])], gothic-only words, old-norse-only words)."""
    lines = path.read_text(encoding='utf8').split('\n')
    assert lines[0] == 'got\tnon', f'unexpected header in {path}: {lines[0]!r}'
    paired, got_only, non_only = [], [], []
    for line in lines[1:]:
        if not line:
            continue
        g, n = line.split('\t')
        if g != MISSING and n != MISSING:
            paired.append((g, n.split('|')))
        elif g != MISSING:
            got_only.append(g)
        else:
            non_only.append(n)
    return paired, got_only, non_only


def read_provenance(path: Path) -> Dict[Tuple[str, str], Tuple[str, bool, str]]:
    info = {}
    for line in path.read_text(encoding='utf8').split('\n')[1:]:
        if line:
            lang, word, role, is_name, pos = line.split('\t')[:5]
            info[(lang, word)] = (role, is_name == 'True', pos)
    return info


def stem_rows(paired, got_only, non_only, rng: random.Random):
    """Map lemma rows to stem rows. Returns (rows, sources, stats) where sources maps (lang, stem) to the set of lemmas."""
    sources: Dict[Tuple[str, str], Set[str]] = collections.defaultdict(set)
    merged: Dict[str, Set[str]] = collections.defaultdict(set)
    for g, ns in paired:
        gs = gothic_stem(g)
        sources[('got', gs)].add(g)
        for n in ns:
            sources[('non', norse_stem(n))].add(n)
            merged[gs].add(norse_stem(n))
    paired_got, paired_non = set(merged), {n for v in merged.values() for n in v}

    def noise(words: List[str], stemmer: Callable[[str], str], lang: str, taken: Set[str]):
        kept: List[str] = []
        seen: Set[str] = set()
        collided = repeated = 0
        for w in words:
            s = stemmer(w)
            sources[(lang, s)].add(w)
            if s in taken:
                collided += 1
            elif s in seen:
                repeated += 1
            else:
                seen.add(s)
                kept.append(s)
        return kept, collided, repeated

    got_noise, got_collided, got_repeated = noise(got_only, gothic_stem, 'got', paired_got)
    non_noise, non_collided, non_repeated = noise(non_only, norse_stem, 'non', paired_non)
    rows = [(g, '|'.join(sorted(ns))) for g, ns in sorted(merged.items())]
    rows += [(g, MISSING) for g in got_noise] + [(MISSING, n) for n in non_noise]
    rng.shuffle(rows)
    stats = {
        'paired_lemma_rows': len(paired), 'paired_stem_rows': len(merged),
        'gothic_lemmas': len(paired) + len(got_only), 'gothic_stems': len(merged) + len(got_noise),
        'gothic_noise_dropped_collision': got_collided, 'gothic_noise_dropped_repeat': got_repeated,
        'old_norse_paired_stems': len(paired_non), 'old_norse_stems': len(paired_non) + len(non_noise),
        'old_norse_noise_dropped_collision': non_collided, 'old_norse_noise_dropped_repeat': non_repeated,
        'gothic_unchanged_by_stemming': sum(1 for g in paired_got if g in {p for p, _ in paired}),
    }
    return rows, sources, stats


def write_cog(path: Path, rows):
    with open(path, 'w', encoding='utf8') as f:
        f.write('got\tnon\n')
        for g, n in rows:
            f.write(f'{g}\t{n}\n')


def build(out: Path, seed: int):
    prov = read_provenance(out / 'got-non.lemma.provenance.tsv')
    manifest = {'seed': seed, 'gothic_endings': list(GOTHIC_ENDINGS), 'norse_endings': list(NORSE_ENDINGS), 'files': {}}
    for kind in ('noisy', 'pairs_only'):
        paired, got_only, non_only = read_cog(out / f'got-non.lemma.{kind}.cog')
        rows, sources, stats = stem_rows(paired, got_only, non_only, random.Random(seed))
        write_cog(out / f'got-non.stem.{kind}.cog', rows)
        manifest['files'][kind] = stats
        if kind == 'noisy':
            paired_stems = {g for g, n in rows if g != MISSING and n != MISSING}
            paired_non_stems = {x for g, n in rows if g != MISSING and n != MISSING for x in n.split('|')}
            with open(out / 'got-non.stem.provenance.tsv', 'w', encoding='utf8') as f:
                f.write('lang\tstem\trole\tis_name\tlemmas\n')
                for (lang, stem), lemmas in sorted(sources.items()):
                    in_file = (stem in paired_stems or stem in {g for g, _ in rows}) if lang == 'got' else \
                        (stem in paired_non_stems or stem in {n for _, n in rows})
                    if not in_file:
                        continue
                    role = 'paired' if (stem in paired_stems if lang == 'got' else stem in paired_non_stems) else 'noise'
                    is_name = any(prov.get((lang, w), ('', False, ''))[1] for w in lemmas)
                    f.write(f'{lang}\t{stem}\t{role}\t{is_name}\t{",".join(sorted(lemmas))}\n')
    (out / 'got-non.stem.manifest.json').write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    return manifest


def main(argv=None):
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', type=Path, default=here / 'out')
    ap.add_argument('--seed', type=int, default=0)
    args = ap.parse_args(argv)
    print(json.dumps(build(args.out, args.seed)['files'], indent=2))


if __name__ == '__main__':
    main()
