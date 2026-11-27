"""One table of every committed run, for analysis and figures: one row per run and method (NeuroDecipher, edit distance).

    python3 scripts/results_table.py                              # writes runs/tables/all_runs.csv (not committed; rebuild it any time)
    python3 scripts/results_table.py --out my.csv --sweep d27_sweep --sweep zero_corruption

Reads results/<sweep>/<run>/result.json and the evaluation files next to it (scripts/collect_results.py says which). Columns:

    sweep, run, version, language, noise, known, axis, cell, params, level, seed, method,
    n_scored, n_dropped, n_pool, A@1, A@10, MRR, floor_A@10,
    A@1_<split>, A@10_<split>, MRR_<split>, n_<split>   for the splits train_cognate, train_other and unseen (full-file runs)
    old_A@1, old_A@10, old_MRR                          NeuroDecipher scored the old way (the training words and pool)
    any_A@1, any_A@10, any_MRR, type_A@1, type_A@10      segmentation only: token score wherever the token sits, and the chunk-type score.
                                                        The headline A@1 is the chunk-initial token score. Empty for the other sweeps
    initial_share                                       segmentation only: share of gold tokens that start their chunk (the most the headline can score)
    words_changed                                       share of scored words whose form the corruption changed (erased words count
                                                        as changed): one x-axis shared by sign values and damage, whose own levels
                                                        count different things (D44). For segmentation, the share of gold tokens
                                                        that no longer stand as a chunk of their own
    training_pairs                                      training words with a cognate after corruption: the shared x-axis of size
    seconds, gpu, code_version, code_commit

The zero-corruption runs are the clean row (level 0) of every curve: filter on version and method, and take axis == "clean" together with the axis
you plot. results/fullscore holds the clean-cell check of 2026-11-15, the same setting as zero_corruption uga_noisy, so leave it out of curves.
Per-word results are in results/<sweep>/<run>/words.tsv.gz, for example pandas.read_csv(path, sep='\\t').
"""
import argparse
import csv
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SWEEPS = ('zero_corruption', 'd27_sweep', 'gothic_size', 'relatedness', 'fullscore', 'segmentation')
SPLITS = ('train_cognate', 'train_other', 'unseen')
KNOWN = {'ugaritic': 'hebrew', 'gothic': 'old_norse'}
ANY_FILE = {'neurodecipher': 'nd_eval_any.json', 'edit_distance': 'edit_eval_any.json'}
TYPE_FILE = {'neurodecipher': 'nd_eval_types.json', 'edit_distance': 'edit_eval_types.json'}
COLUMNS = (['sweep', 'run', 'version', 'language', 'noise', 'known', 'axis', 'cell', 'params', 'level', 'seed', 'method',
            'n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR', 'floor_A@10']
           + [f'{m}_{s}' for s in SPLITS for m in ('A@1', 'A@10', 'MRR', 'n')]
           + ['old_A@1', 'old_A@10', 'old_MRR', 'any_A@1', 'any_A@10', 'any_MRR', 'type_A@1', 'type_A@10', 'initial_share',
              'words_changed', 'training_pairs', 'seconds', 'gpu', 'code_version', 'code_commit'])


def load(path):
    try:
        return json.loads(path.read_text(encoding='utf8'))
    except (OSError, ValueError):
        return None


def words_changed(run):
    """The share of scored words whose form differs from the original (an erased word counts as changed), from words.tsv.gz."""
    path = run / 'words.tsv.gz'
    if not path.exists():
        return None
    with gzip.open(path, 'rt', encoding='utf8') as f:
        words = list(csv.DictReader(f, delimiter='\t'))
    if not words or 'kept' not in words[0]:
        return None   # the segmentation table is one row per token, not the word-list corruption table
    return sum(w['kept'] == '0' or w['form'] != w['original'] for w in words) / len(words)


def rows_of(sweep, run):
    result = load(run / 'result.json')
    if not result:
        return []
    version = result.get('dataset', '')
    language = 'ugaritic' if version.startswith('uga') else 'gothic'
    if result.get('axis') == 'segmentation':
        # text_gold trains only on chunk types that contain a cognate; text trains on every chunk type.
        noise = 'text_gold' if version.endswith('_gold') else 'text'
        changed = result.get('words_changed')
    else:
        noise = 'noiseless' if 'noiseless' in version else 'pairs866' if 'pairs866' in version else 'noisy'
        changed = words_changed(run)
    params = result.get('params', '')
    known = params.split('=', 1)[1] if params.startswith('known=') else KNOWN[language]
    base = {'sweep': sweep, 'run': run.name, 'version': version, 'language': language, 'noise': noise, 'known': known,
            'axis': result.get('axis'), 'cell': result.get('cell'), 'params': params, 'level': result.get('level'), 'seed': result.get('seed'),
            'initial_share': result.get('initial_share', ''),
            'words_changed': changed, 'training_pairs': result.get('training_pairs'),
            'seconds': result.get('seconds'), 'gpu': result.get('gpu'), 'code_version': result.get('code_version', ''),
            'code_commit': result.get('code_commit', '')}
    out = []
    for method, name in (('neurodecipher', 'nd_eval.json'), ('edit_distance', 'edit_eval.json')):
        ev = load(run / name)
        if ev is None:
            continue
        row = dict(base, method=method, **{k: ev.get(k) for k in ('n_scored', 'n_dropped', 'n_pool', 'A@1', 'A@10', 'MRR')})
        row['floor_A@10'] = ev.get('floor', {}).get('A@10')
        for split, s in ev.get('splits', {}).items():
            for k in ('A@1', 'A@10', 'MRR'):
                row[f'{k}_{split}'] = s.get(k)
            row[f'n_{split}'] = s.get('n_scored')
        old = load(run / 'nd_eval_train.json') if method == 'neurodecipher' else None
        if old:
            row.update({'old_A@1': old.get('A@1'), 'old_A@10': old.get('A@10'), 'old_MRR': old.get('MRR')})
        other = load(run / ANY_FILE[method])
        if other:
            row.update({'any_A@1': other.get('A@1'), 'any_A@10': other.get('A@10'), 'any_MRR': other.get('MRR')})
        types = load(run / TYPE_FILE[method])
        if types:
            row.update({'type_A@1': types.get('A@1'), 'type_A@10': types.get('A@10')})
        out.append(row)
    return out


def table(results, sweeps):
    rows = []
    for sweep in sweeps:
        for path in sorted((Path(results) / sweep).glob('*/result.json')):
            rows += rows_of(sweep, path.parent)
    return rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--results', default=str(ROOT / 'results'))
    ap.add_argument('--sweep', action='append', choices=SWEEPS, help='only these sweeps (default: all)')
    ap.add_argument('--out', default=str(ROOT / 'runs/tables/all_runs.csv'))
    args = ap.parse_args(argv)
    rows = table(args.results, args.sweep or SWEEPS)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open('w', newline='', encoding='utf8') as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    runs = {(r['sweep'], r['run']) for r in rows}
    print(f'{len(rows)} rows ({len(runs)} runs) written to {out}')
    for sweep in args.sweep or SWEEPS:
        n = len({r for s, r in runs if s == sweep})
        if n:
            print(f'  {sweep}: {n} runs')
    return 0


if __name__ == '__main__':
    sys.exit(main())
