"""Build the unrelated-language control for the relatedness axis: Finnish words with a pseudo-gold pairing to the Gothic words.

    python3 -I scripts/build_control.py [--gothic ../gothic-dataset/out/got-pgmc.common.single.pairs_only.cog] [--n 717]

Finnish is the proposal's unrelated control for Gothic. It has no cognates, so there is no gold. The control shows what a method does
when there is nothing to find: each Gothic word is paired with a random Finnish word, and the file is scored like any other. The
expected accuracy is then the chance floor, so a method that scores clearly above it is finding structure that does not exist.

Finnish words: lemmas of nouns, verbs and adjectives of UD Finnish-TDT (CC BY-SA 4.0), at least 3 letters, alphabetic, most frequent
first, excluding every lemma listed in the Wiktionary categories of Finnish terms derived from Proto-Germanic, Old Norse, other Germanic
languages or Swedish (raw/loans/), so that no word is a loan from a Germanic language. The Gothic words are those of the relatedness files.
One file per draw (seed 1, 2, 3), each with a different random pairing and the same 717 Finnish words.

Writes out/got-fin.control.seed{1,2,3}.cog, out/finnish_words.txt, out/control_manifest.json.
"""
import argparse
import collections
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
KEEP_POS = {'NOUN', 'VERB', 'ADJ'}


def read_lemmas(ud_dir):
    counts = collections.Counter()
    for path in sorted(Path(ud_dir).glob('*.conllu')):
        for line in open(path, encoding='utf8'):
            if line.startswith('#') or not line.strip():
                continue
            cols = line.rstrip('\n').split('\t')
            if '-' in cols[0] or '.' in cols[0]:
                continue
            if cols[3] in KEEP_POS:
                counts[cols[2].lower()] += 1
    return counts


def read_loans(loan_dir):
    loans = set()
    for path in sorted(Path(loan_dir).glob('*.txt')):
        loans |= {t.strip().lower() for t in open(path, encoding='utf8') if t.strip()}
    return loans


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--gothic', default=str(HERE.parent / 'gothic-dataset' / 'out' / 'got-pgmc.common.single.pairs_only.cog'))
    ap.add_argument('--ud', default=str(HERE / 'raw' / 'UD_Finnish-TDT'))
    ap.add_argument('--loans', default=str(HERE / 'raw' / 'loans'))
    ap.add_argument('--out', default=str(HERE / 'out'))
    ap.add_argument('--seeds', type=int, nargs='+', default=[1, 2, 3])
    ap.add_argument('--min-len', type=int, default=3)
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(exist_ok=True)

    gothic = [l.split('\t')[0] for l in Path(args.gothic).read_text(encoding='utf8').split('\n')[1:] if l]
    counts = read_lemmas(args.ud)
    loans = read_loans(args.loans)
    candidates = [(w, n) for w, n in counts.most_common() if len(w) >= args.min_len and w.isalpha()]
    kept = [w for w, _ in candidates if w not in loans]
    excluded = len(candidates) - len(kept)
    if len(kept) < len(gothic):
        raise SystemExit(f'only {len(kept)} Finnish lemmas for {len(gothic)} Gothic words')
    finnish = kept[:len(gothic)]
    (out / 'finnish_words.txt').write_text('\n'.join(finnish) + '\n', encoding='utf8')
    for seed in args.seeds:
        shuffled = list(finnish)
        random.Random(f'finnish-control:{seed}').shuffle(shuffled)
        with open(out / f'got-fin.control.seed{seed}.cog', 'w', encoding='utf8') as f:
            f.write('got\tfin\n')
            for g, fi in zip(gothic, shuffled):
                f.write(f'{g}\t{fi}\n')
    manifest = {
        'gothic_words': len(gothic), 'finnish_words': len(finnish), 'seeds': args.seeds, 'min_len': args.min_len,
        'candidate_lemmas_before_loan_filter': len(candidates), 'removed_as_germanic_loans': excluded, 'loan_list_size': len(loans),
        'least_frequent_kept_count': counts[finnish[-1]], 'pairing': 'random, one Finnish word per Gothic word, no gold',
    }
    (out / 'control_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf8')
    print(json.dumps(manifest, indent=2))


if __name__ == '__main__':
    main()
