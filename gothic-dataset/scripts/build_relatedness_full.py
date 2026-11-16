"""Build the relatedness files for the train-small, score-full protocol: Proto-Germanic, Old Norse, Old English and the unrelated Finnish control.

    python3 scripts/build_relatedness_full.py --raw raw [--finnish-raw ../finnish-control/raw] [--seed 0]

The other Gothic versions train on a small file (250 pairs) and are scored on a full file (866 pairs). The relatedness axis changes the known
language and nothing else, so it gets the same roles here, on the 717 Gothic words that have a cognate in all three languages:
  * scoring file   out/relatedness/got-<lang>.rel.full_noisy.cog      717 pairs and noise words
  * training, noisy   out/relatedness/got-<lang>.rel.noisy.cog        250 of the 717 pairs and noise words (a subset of the scoring file)
  * training, noiseless  out/relatedness/got-<lang>.rel.small_pairs_only.cog   the same 250 pairs only
Choices:
  * Gold is one cognate per Gothic word (the equalized files got-<lang>.common.single.pairs_only.cog), so the known vocabularies are about
    equal. For Finnish there is no gold: each Gothic word is paired with a random Finnish word, one pairing per seed (the pairings of
    finnish-control/, seeds 1 to 5), and the expected score is chance.
  * The 250 Gothic words and the 581 Gothic noise words of the small files are those of got-<lang>.common.noisy.cog. The scoring file adds Gothic
    noise words until the paired share is that of the small Ugaritic file (221 of 735), like the full noisy Gothic-Old Norse file.
  * Candidate pools are equal across languages: the scoring file has the same number of known words for every language, and so does the
    training file. The noise is limited by the smallest pool of unpaired dictionary entries (Old Norse), which fixes both sizes. The noise words
    of the training file are a subset of those of the scoring file.
  * Noise words are dictionary entries of the language in no tree with a Gothic word (Proto-Germanic: reconstructed headwords without a Gothic
    descendant; Finnish: UD Finnish-TDT lemmas that are not Germanic loans, as in finnish-control/, beyond the 717 used as partners).
Writes also out/relatedness/relatedness.manifest.json. Reads the Wiktionary extracts, UD Gothic-PROIEL and out/got-*.common.single.pairs_only.cog (--single-dir).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import random
import sys
from pathlib import Path
from typing import Dict, List, Set

_dir = Path(__file__).resolve().parent
sys.path.insert(0, str(_dir))
import build_relatedness_noisy as brn  # noqa: E402

br, bl = brn.br, brn.bl
MISSING = '_'
LANGS = ('pgmc', 'non', 'ang', 'fin')
SMALL_PAIRS = 250


def read_single(path: Path) -> Dict[str, str]:
    lines = path.read_text(encoding='utf8').split('\n')
    return {g: k for g, k in (line.split('\t') for line in lines[1:] if line)}


def finnish_words(raw: Path, n: int, min_len: int, loan_script: Path):
    """The n Finnish partner words and the rest of the usable Finnish lemmas, with the loan filter and order of finnish-control/."""
    spec = importlib.util.spec_from_file_location('build_control', loan_script)
    control = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(control)
    counts = control.read_lemmas(raw / 'UD_Finnish-TDT')
    loans = control.read_loans(raw / 'loans')
    kept = [w for w, _ in counts.most_common() if len(w) >= min_len and w.isalpha() and w not in loans]
    return kept[:n], kept[n:]


def write(path: Path, header: str, rows):
    path.write_text('\n'.join([header] + [f'{g}\t{k}' for g, k in rows]) + '\n', encoding='utf8')


def build(raw: Path, out: Path, single_dir: Path, finnish_raw: Path, seed: int, min_len: int, frac_lost: float, seeds_fin: List[int]):
    out.mkdir(parents=True, exist_ok=True)
    gdir = single_dir
    ud_counts, _, _, _ = bl.read_ud(raw / 'UD_Gothic-PROIEL')
    trees = br.read_trees(raw / brn.KNOWN_FILES['pgmc'])
    linked = brn.linked_words(trees, False)

    single = {c: read_single(gdir / f'got-{c}.common.single.pairs_only.cog') for c in ('pgmc', 'non', 'ang')}
    gothic_order = list(single['pgmc'])                       # the order finnish-control/ pairs in
    common = sorted(gothic_order)
    if not all(set(single[c]) == set(common) for c in single):
        raise ValueError('the three single-cognate files do not hold the same Gothic words')
    chosen = sorted(random.Random(f'noisy-pairs:{seed}').sample(common, SMALL_PAIRS))   # the 250 words of got-<lang>.common.noisy.cog

    # Gothic noise: the small file's words are those of the noisy relatedness files; the scoring file adds more.
    pool_got = sorted(w for w in ud_counts if len(w) >= min_len and w not in linked['got'])
    total_small = round(SMALL_PAIRS / frac_lost)
    noise_small = brn.choose(set(pool_got), total_small - SMALL_PAIRS, random.Random(f'noisy-got:{seed}'), 'Gothic')
    total_full = round(len(common) / frac_lost)
    extra = random.Random(f'rel-full-got:{seed}').sample(sorted(set(pool_got) - set(noise_small)), total_full - len(common) - len(noise_small))
    noise_full = noise_small + extra

    pairs: Dict[str, Dict[str, str]] = {c: dict(single[c]) for c in single}
    pools: Dict[str, List[str]] = {}
    for c in ('pgmc', 'non', 'ang'):
        paired = set(pairs[c].values())
        pools[c] = sorted(brn.dictionary_words(raw / brn.KNOWN_FILES[c], min_len, False) - linked[c] - paired)
    fin_partners, fin_rest = (None, None)
    if finnish_raw is not None and (finnish_raw / 'UD_Finnish-TDT').exists():
        fin_partners, fin_rest = finnish_words(finnish_raw, len(common), min_len, _dir.parents[1] / 'finnish-control' / 'scripts' / 'build_control.py')
        pools['fin'] = sorted(set(fin_rest))
    else:
        print('warning: no Finnish raw data; the Finnish files are not built', file=sys.stderr)

    # Equal candidate pools. paired_full: distinct partner words of the 717; paired_small: those of the 250 (for Finnish this differs by seed,
    # but it is exactly 250 for every pairing, the largest it can be).
    paired_full = {c: len(set(pairs[c].values())) for c in pairs}
    paired_small = {c: len({pairs[c][g] for g in chosen}) for c in pairs}
    if 'fin' in pools:
        paired_full['fin'], paired_small['fin'] = len(common), SMALL_PAIRS
    langs = [c for c in LANGS if c in pools]
    pool_full = min(paired_full[c] + len(pools[c]) for c in langs)
    pool_small = pool_full - max(paired_full[c] - paired_small[c] for c in langs)
    sizes = {c: (pool_full - paired_full[c], pool_small - paired_small[c]) for c in langs}   # (noise in scoring file, noise in training file)

    counts = {'common_gothic_words': len(common), 'small_pairs': SMALL_PAIRS, 'gothic_noise_small': len(noise_small),
              'gothic_noise_full': len(noise_full), 'known_pool_full': pool_full, 'known_pool_small': pool_small, 'per_language': {}}
    for c in langs:
        noise_f, noise_t = sizes[c]
        known_noise = random.Random(f'rel-known-{c}:{seed}').sample(pools[c], noise_f)    # a seeded order; the training file takes a prefix
        files = [(c, None, pairs.get(c))] if c != 'fin' else [(c, s, None) for s in seeds_fin]
        for code, fin_seed, mapping in files:
            if code == 'fin':
                shuffled = list(fin_partners)
                random.Random(f'finnish-control:{fin_seed}').shuffle(shuffled)
                mapping = dict(zip(gothic_order, shuffled))
            tag = f'got-{code}.rel'
            suffix = '' if fin_seed is None else f'.seed{fin_seed}'
            header = f'got\t{code}'
            shuffle = random.Random(f'rel-rows-{code}-{fin_seed}:{seed}')
            full_rows = [(g, mapping[g]) for g in common] + [(g, MISSING) for g in noise_full] + [(MISSING, w) for w in known_noise]
            small_rows = [(g, mapping[g]) for g in chosen] + [(g, MISSING) for g in noise_small] + [(MISSING, w) for w in known_noise[:noise_t]]
            shuffle.shuffle(full_rows)
            shuffle.shuffle(small_rows)
            write(out / f'{tag}.full_noisy{suffix}.cog', header, full_rows)
            write(out / f'{tag}.noisy{suffix}.cog', header, small_rows)
            write(out / f'{tag}.small_pairs_only{suffix}.cog', header, [(g, mapping[g]) for g in chosen])
        counts['per_language'][c] = {'paired_known_full': paired_full[c], 'paired_known_small': paired_small[c], 'known_noise_full': noise_f,
                                     'known_noise_small': noise_t, 'unpaired_pool_available': len(pools[c])}
    (out / 'relatedness.manifest.json').write_text(json.dumps({
        'parameters': {'seed': seed, 'min_len': min_len, 'paired_fraction_lost': frac_lost, 'finnish_seeds': seeds_fin},
        'counts': counts}, indent=2) + '\n', encoding='utf8')
    return counts


def main(argv=None):
    here = _dir.parent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', type=Path, default=here / 'raw')
    ap.add_argument('--finnish-raw', type=Path, default=here.parent / 'finnish-control' / 'raw')
    ap.add_argument('--out', type=Path, default=here / 'out' / 'relatedness')
    ap.add_argument('--single-dir', type=Path, default=here / 'out', help='where got-<lang>.common.single.pairs_only.cog are')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--min-len', type=int, default=3)
    ap.add_argument('--frac-lost', type=float, default=bl.UGARITIC_PAIRED_LOST)
    ap.add_argument('--finnish-seeds', type=int, nargs='+', default=[1, 2, 3, 4, 5])
    args = ap.parse_args(argv)
    print(json.dumps(build(args.raw, args.out, args.single_dir, args.finnish_raw, args.seed, args.min_len, args.frac_lost, args.finnish_seeds), indent=2))


if __name__ == '__main__':
    main()
