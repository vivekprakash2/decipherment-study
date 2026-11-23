#!/usr/bin/env python3
"""Make slurm/bkk_grid.tsv: the runs of the BK&K MATCHER baseline (adapters/bkk_matcher.py), one per noiseless NeuroDecipher run.

    python3 scripts/make_bkk_grid.py            # writes slurm/bkk_grid.tsv and prints the counts

Every row is the twin of a NeuroDecipher run: the same training and scoring files, the same corruption axis and parameters, the same seed, so
`harness.cli corrupt` makes byte-identical run directories and the two methods are scored on the same words. The result lands in
results/bkk/<the NeuroDecipher sweep>/<the NeuroDecipher run name>/, so the two are joined by path.

Only Ugaritic noiseless (190 runs). Measured 2026-11-23 at zero corruption, trained on the small file and scored on the full file:
  - Ugaritic noiseless: 200 restarts found the good optimum on all three seeds (A@1 0.619, 0.626, 0.599; training matching 93-98%).
  - Ugaritic noisy: 200 restarts reached objective 19.2 (A@1 0.001), while descent started from the identity alphabet reaches 6.9 with 92% of
    its matches correct. The optimum exists; random restarts do not find it, and a noisy run costs about 26 minutes at 200 restarts.
  - Gothic noiseless: 2,000 restarts reached objective 59.8 at best (A@1 0.037; NeuroDecipher 0.329), while descent from the identity alphabet
    reaches 49.6 with 56% of its matches correct. No restart came below 55, so a larger budget is unlikely to help.
The Gothic and noisy rows can be brought back by adding their versions to RESTARTS; the corresponding code paths are kept.

RESTARTS is fixed per version across a sweep (D10).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UGA, GOT = 'data/raw/ugaritic_hebrew', 'data/raw/gothic'
RESTARTS = {'uga_noiseless': 200}   # 'got_noiseless': failed at 2,000 restarts (see above)
COLUMNS = ('task', 'sweep', 'name', 'version', 'cell', 'axis', 'params', 'level', 'seed', 'train', 'full', 'lost', 'known', 'apply', 'restarts')


def read_grid(name):
    lines = (ROOT / 'slurm' / name).read_text(encoding='utf8').splitlines()
    header = lines[0].split('\t')
    return [dict(zip(header, line.split('\t'))) for line in lines[1:] if line]


def rows():
    out = []
    # Zero corruption (slurm/zero_corruption.sbatch): no axis, the clean left end of every curve.
    for version, train, full, lost, known in (('uga_noiseless', f'{UGA}/uga-heb.small.pairs_only.cog', f'{UGA}/uga-heb.no_spe.cog', 'uga-no_spe', 'heb-no_spe'),
                                              ('got_noiseless', f'{GOT}/got-non.lemma.small_pairs_only.cog', f'{GOT}/got-non.lemma.full_noisy.cog', 'got', 'non')):
        for seed in range(1, 6):
            out.append(dict(sweep='zero_corruption', name=f'{version}_seed{seed}', version=version, cell='clean', axis='clean', params='none',
                            level='0', seed=str(seed), train=train, full=full, lost=lost, known=known, apply='-'))
    # The D27 sweep (slurm/d27_sweep.sbatch): sign values, damage, size.
    for r in read_grid('d27_sweep_grid.tsv'):
        if r['version'] not in RESTARTS:
            continue
        d = UGA if r['data_dir'] == 'ugaritic' else GOT
        out.append(dict(sweep='d27_sweep', name=f"{r['version']}_{r['cell']}_seed{r['seed']}", version=r['version'], cell=r['cell'], axis=r['axis'],
                        params=r['params'], level=r['level'], seed=r['seed'], train=f"{d}/{r['train_file']}", full=f"{d}/{r['full_file']}",
                        lost=r['lost'], known=r['known'], apply=r['axis']))
    # The Gothic size sweep (slurm/gothic_size.sbatch): `list` thins with the size axis, `text` files are already thinned.
    for r in read_grid('gothic_size_grid.tsv'):
        if r['version'] != 'noiseless':
            continue
        out.append(dict(sweep='gothic_size', name=f"noiseless_{r['method']}_{r['level']}_seed{r['seed']}", version='got_noiseless',
                        cell=f"size_{r['method']}_{r['level']}", axis='size', params=r['params'], level=r['level'], seed=r['seed'],
                        train=f"{GOT}/{r['train_file']}", full=f'{GOT}/got-non.lemma.full_noisy.cog', lost='got', known='non',
                        apply='size' if r['method'] == 'list' else '-'))
    # Relatedness and the Finnish control (slurm/relatedness.sbatch): the known language is the variable.
    for r in read_grid('relatedness_grid.tsv'):
        if r['version'] != 'noiseless':
            continue
        out.append(dict(sweep='relatedness', name=f"rel_noiseless_known_{r['known']}_seed{r['seed']}", version='got_noiseless',
                        cell=f"known_{r['known']}", axis='relatedness', params=f"known={r['known']}", level=r['level'], seed=r['seed'],
                        train=f"{GOT}/{r['train_file']}", full=f"{GOT}/{r['full_file']}", lost='got', known=r['known'], apply='-'))
    out = [r for r in out if r['version'] in RESTARTS]
    for task, r in enumerate(out):
        r['task'] = str(task)
        r['restarts'] = str(RESTARTS[r['version']])
        if r['apply'] == '-':
            r['params'] = r['params'] or 'none'
    return out


def main():
    grid = rows()
    text = '\t'.join(COLUMNS) + '\n' + ''.join('\t'.join(r[c] for c in COLUMNS) + '\n' for r in grid)
    (ROOT / 'slurm' / 'bkk_grid.tsv').write_text(text, encoding='utf8')
    counts = {}
    for r in grid:
        counts[(r['sweep'], r['version'])] = counts.get((r['sweep'], r['version']), 0) + 1
    print(f'wrote slurm/bkk_grid.tsv: {len(grid)} runs')
    for (sweep, version), n in counts.items():
        print(f'  {sweep:<16} {version:<14} {n:>4}  ({RESTARTS[version]} restarts)')


if __name__ == '__main__':
    main()
