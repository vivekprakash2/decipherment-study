"""Write slurm/gothic_size_grid.tsv: the runs of the Gothic size sweep (the proposal's size axis, both definitions).

    python3 scripts/make_gothic_size_grid.py

Two noise versions (noisy, noiseless) x two ways of thinning (the word list, `harness size axis`; the corpus text, thin_by_text.py) x the
proposal's levels (keep 50, 25, 10, 5%) x seeds 1 to 5 = 80 runs. Every run trains on a thinned small file and is scored on the full noisy
file (got-non.lemma.full_noisy.cog, 866 words), so every level is scored on the same words.
  list: the training file is the small file (noisy: got-non.lemma.noisy.cog; noiseless: got-non.lemma.small_pairs_only.cog) and the harness
        keeps a uniform random fraction of its lost-side words (`--apply size keep_fraction=<level>`).
  text: the training file is size_text/<version>_<level>_seed<seed>.cog, made by gothic-dataset/scripts/make_text_size_files.py (a fraction of
        the corpus sentences, and the words whose lemma occurs in them).
Task numbers: version, then method, then level (50, 25, 10, 5%), seed changing fastest. The seed sets the thinning and the model.
"""
from pathlib import Path

COLUMNS = ['task', 'version', 'method', 'level', 'seed', 'train_file', 'params']
VERSIONS = {'noisy': 'got-non.lemma.noisy.cog', 'noiseless': 'got-non.lemma.small_pairs_only.cog'}
METHODS = ('list', 'text')
LEVELS = (0.5, 0.25, 0.1, 0.05)
SEEDS = (1, 2, 3, 4, 5)
FULL_FILE = 'got-non.lemma.full_noisy.cog'


def rows():
    task = 0
    for version, small in VERSIONS.items():
        for method in METHODS:
            for level in LEVELS:
                for seed in SEEDS:
                    yield {'task': task, 'version': version, 'method': method, 'level': level, 'seed': seed,
                           'train_file': small if method == 'list' else f'size_text/{version}_{level}_seed{seed}.cog',
                           'params': f'keep_fraction={level}' if method == 'list' else '-'}
                    task += 1


def render() -> str:
    lines = ['\t'.join(COLUMNS)]
    lines += ['\t'.join(str(r[c]) for c in COLUMNS) for r in rows()]
    return '\n'.join(lines) + '\n'


def main():
    out = Path(__file__).resolve().parents[1] / 'slurm' / 'gothic_size_grid.tsv'
    text = render()
    out.write_text(text, encoding='utf8')
    print(f'wrote {out}: {len(text.splitlines()) - 1} runs (array 0-{len(text.splitlines()) - 2})')


if __name__ == '__main__':
    main()
