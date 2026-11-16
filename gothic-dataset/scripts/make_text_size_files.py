"""Write the corpus-size training files of the Gothic size sweep: thin_by_text.py for every version, level and seed.

    python3 scripts/make_text_size_files.py --raw raw

Versions: noisy (out/got-non.lemma.noisy.cog) and noiseless (out/got-non.lemma.small_pairs_only.cog). Levels: the proposal's 50, 25, 10 and
5% of the sentences. Seeds 1 to 5. For one seed and level the noisy and noiseless files keep the same sentences, so they differ only in the
noise. Files go to out/size_text/<version>_<level>_seed<seed>.cog (the names slurm/gothic_size_grid.tsv lists) with a summary in
out/size_text/summary.tsv. Score them on out/got-non.lemma.full_noisy.cog.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import thin_by_text as tt  # noqa: E402

VERSIONS = {'noisy': 'got-non.lemma.noisy.cog', 'noiseless': 'got-non.lemma.small_pairs_only.cog'}
LEVELS = (0.5, 0.25, 0.1, 0.05)
SEEDS = (1, 2, 3, 4, 5)


def read_rows(path: Path):
    lines = path.read_text(encoding='utf8').split('\n')
    if lines[0] != 'got\tnon':
        raise ValueError(f'{path}: expected the header "got<TAB>non"')
    return [tuple(line.split('\t')) for line in lines[1:] if line]


def main(argv=None):
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', type=Path, default=here / 'raw')
    ap.add_argument('--out', type=Path, default=here / 'out')
    args = ap.parse_args(argv)
    sentences = tt.sentence_lemmas(args.raw / 'UD_Gothic-PROIEL')
    target = args.out / 'size_text'
    target.mkdir(exist_ok=True)
    summary = ['version\tkeep\tseed\tpairs_before\tpairs_kept\tgothic_noise_kept\tknown_words_left_unpaired']
    for version, name in VERSIONS.items():
        rows = read_rows(args.out / name)
        for keep in LEVELS:
            for seed in SEEDS:
                thinned, stats = tt.thin(rows, tt.kept_lemmas(sentences, keep, seed))
                (target / f'{version}_{keep}_seed{seed}.cog').write_text(
                    '\n'.join(['got\tnon'] + [f'{g}\t{n}' for g, n in thinned]) + '\n', encoding='utf8')
                summary.append(f"{version}\t{keep}\t{seed}\t{stats['pairs_before']}\t{stats['pairs_kept']}\t"
                               f"{stats['gothic_noise_kept']}\t{stats['known_words_left_unpaired']}")
    (target / 'summary.tsv').write_text('\n'.join(summary) + '\n', encoding='utf8')
    print(f'wrote {len(summary) - 1} files to {target}')


if __name__ == '__main__':
    main()
