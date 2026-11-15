"""Write slurm/relatedness_grid.tsv: the relatedness sweep under the train-small, score-full protocol.

    python3 scripts/make_relatedness_grid.py

Two noise versions (noisy, noiseless) x four known languages (Proto-Germanic, Old Norse, Old English, and Finnish as the unrelated control) x
seeds 1 to 5 = 40 runs. Every run trains on 250 of the 717 Gothic words with a cognate in all three languages (with noise words, or without)
and is scored on all 717 against a candidate pool of the same size for every language (gothic-dataset/out/relatedness/, see its README).
The level is the rank on the proposal's scale from the ancestor outward: Proto-Germanic 0, Old Norse 1, Old English 2, Finnish 4 (Latin, 3,
was dropped). Finnish has no gold: each seed has its own random pairing, so its files are named per seed, and the expected score is chance.
Task numbers: noisy then noiseless; within a version Proto-Germanic, Old Norse, Old English, Finnish; seed changing fastest.
"""
from pathlib import Path

COLUMNS = ['task', 'version', 'known', 'level', 'seed', 'train_file', 'full_file']
LANGUAGES = (('pgmc', 0), ('non', 1), ('ang', 2), ('fin', 4))
SEEDS = (1, 2, 3, 4, 5)
TRAIN_ROLE = {'noisy': 'noisy', 'noiseless': 'small_pairs_only'}


def rows():
    task = 0
    for version, role in TRAIN_ROLE.items():
        for known, level in LANGUAGES:
            for seed in SEEDS:
                suffix = f'.seed{seed}' if known == 'fin' else ''
                yield {'task': task, 'version': version, 'known': known, 'level': level, 'seed': seed,
                       'train_file': f'relatedness/got-{known}.rel.{role}{suffix}.cog',
                       'full_file': f'relatedness/got-{known}.rel.full_noisy{suffix}.cog'}
                task += 1


def render() -> str:
    lines = ['\t'.join(COLUMNS)] + ['\t'.join(str(r[c]) for c in COLUMNS) for r in rows()]
    return '\n'.join(lines) + '\n'


def main():
    out = Path(__file__).resolve().parents[1] / 'slurm' / 'relatedness_grid.tsv'
    text = render()
    out.write_text(text, encoding='utf8')
    print(f'wrote {out}: {len(text.splitlines()) - 1} runs (array 0-{len(text.splitlines()) - 2})')


if __name__ == '__main__':
    main()
