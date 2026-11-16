"""Build the full noisy Gothic-Old Norse file and the noiseless version of the small file, for the train-small, score-full protocol.

    python3 scripts/build_full_noisy.py --raw raw [--seed 0]

Ugaritic-Hebrew trains on a small file and is scored on the full file (D27). This gives Gothic the same two roles, from the files
build_lemma.py already wrote:
  * small noisy file  = out/got-non.lemma.noisy.cog (250 pairs plus unpaired words; the training file, unchanged)
  * full noisy file   = out/got-non.lemma.full_noisy.cog: all 866 pairs of the pairs-only file, plus noise words. It holds every row of the
    small file, so each word of the small file is in it with exactly the same cognates (what harness/fullfile.py checks). It is the
    scoring file. It adds Gothic noise words until the paired share of the Gothic side matches that of the small Ugaritic file
    (221 of 735); the Old Norse noise words are those of the small file, because that file already uses every dictionary entry that
    no tree links to Gothic, so the Old Norse side cannot reach Ugaritic's proportion (the paired share is about 24%, not 7%).
  * small pairs-only  = out/got-non.lemma.small_pairs_only.cog: the 250 pairs of the small file and nothing else, the noiseless
    training file (the counterpart of the Ugaritic pairs-only control, which also has the small file's pairs).
Train on the small noisy or small pairs-only file and score on the full noisy file for both noise versions, so only the training noise
changes. Extra Gothic noise words are lemmas of UD Gothic-PROIEL (at least 3 letters) in no Proto-Germanic tree with a Gothic word,
the same rule as the small file. Reads UD Gothic-PROIEL and kaikki-ProtoGermanic.jsonl (for the linked words) and out/*.cog.
Writes also out/got-non.lemma.full_noisy.manifest.json.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_lemma as bl  # noqa: E402

MISSING = '_'
HEADER = 'got\tnon'


def read_rows(path: Path) -> List[Tuple[str, str]]:
    lines = path.read_text(encoding='utf8').split('\n')
    if lines[0] != HEADER:
        raise ValueError(f'{path}: expected the header "got<TAB>non", found {lines[0]!r}')
    return [tuple(line.split('\t')) for line in lines[1:] if line]


def write_rows(path: Path, rows: List[Tuple[str, str]]):
    path.write_text('\n'.join([HEADER] + [f'{g}\t{n}' for g, n in rows]) + '\n', encoding='utf8')


def split_rows(rows):
    paired = [(g, n) for g, n in rows if g != MISSING and n != MISSING]
    gothic_only = [g for g, n in rows if g != MISSING and n == MISSING]
    known_only = [n for g, n in rows if g == MISSING]
    return paired, gothic_only, known_only


def build(raw: Path, out: Path, seed: int, min_len: int, frac_lost: float):
    small = read_rows(out / 'got-non.lemma.noisy.cog')
    pairs_only = read_rows(out / 'got-non.lemma.pairs_only.cog')
    small_pairs, small_got_noise, small_non_noise = split_rows(small)
    all_pairs, _, _ = split_rows(pairs_only)
    full_gold = dict(all_pairs)
    for g, n in small_pairs:
        if full_gold.get(g) != n:
            raise ValueError(f'{g!r} is not in the pairs-only file with the same cognates')

    sets = bl.read_pg_sets(raw / 'kaikki-ProtoGermanic.jsonl')
    linked_got, _ = bl.linked_words(sets)
    ud_counts, _, _, _ = bl.read_ud(raw / 'UD_Gothic-PROIEL')
    pool = sorted(l for l in ud_counts if len(l) >= min_len and l not in linked_got)
    if not set(small_got_noise) <= set(pool):
        raise ValueError('a Gothic noise word of the small file is not in the noise pool; was it built with different inputs?')
    total = round(len(all_pairs) / frac_lost)
    extra_wanted = total - len(all_pairs) - len(small_got_noise)
    candidates = sorted(set(pool) - set(small_got_noise))
    extra = random.Random(f'full-noisy:{seed}').sample(candidates, min(extra_wanted, len(candidates)))
    if extra_wanted > len(candidates):
        print(f'warning: wanted {extra_wanted} extra Gothic noise words but only {len(candidates)} exist; using all', file=sys.stderr)

    rows = list(all_pairs) + [(g, MISSING) for g in small_got_noise + extra] + [(MISSING, n) for n in small_non_noise]
    random.Random(f'full-noisy-rows:{seed}').shuffle(rows)
    write_rows(out / 'got-non.lemma.full_noisy.cog', rows)
    write_rows(out / 'got-non.lemma.small_pairs_only.cog', small_pairs)

    paired_non = {w for _, n in all_pairs for w in n.split('|')}
    small_paired_non = {w for _, n in small_pairs for w in n.split('|')}
    counts = {
        'small_pairs': len(small_pairs), 'full_pairs': len(all_pairs),
        'gothic_noise_small': len(small_got_noise), 'gothic_noise_full': len(small_got_noise) + len(extra),
        'gothic_noise_pool': len(pool), 'gothic_paired_share_full': round(len(all_pairs) / (len(all_pairs) + len(small_got_noise) + len(extra)), 4),
        'old_norse_noise': len(small_non_noise), 'old_norse_paired_small': len(small_paired_non), 'old_norse_paired_full': len(paired_non),
        'training_pool_small': len(small_paired_non) + len(small_non_noise), 'scoring_pool_full': len(paired_non) + len(small_non_noise),
        'rows_full': len(rows),
    }
    (out / 'got-non.lemma.full_noisy.manifest.json').write_text(json.dumps({
        'parameters': {'seed': seed, 'min_len': min_len, 'paired_fraction_lost': frac_lost},
        'counts': counts, 'inputs_sha256': {'kaikki-ProtoGermanic.jsonl': bl.sha256(raw / 'kaikki-ProtoGermanic.jsonl')},
    }, indent=2) + '\n', encoding='utf8')
    return counts


def main(argv=None):
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', type=Path, default=here / 'raw')
    ap.add_argument('--out', type=Path, default=here / 'out')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--min-len', type=int, default=3)
    ap.add_argument('--paired-fraction-lost', type=float, default=bl.UGARITIC_PAIRED_LOST)
    args = ap.parse_args(argv)
    print(json.dumps(build(args.raw, args.out, args.seed, args.min_len, args.paired_fraction_lost), indent=2))


if __name__ == '__main__':
    main()
