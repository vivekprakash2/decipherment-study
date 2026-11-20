"""Count how many Gothic-Old Norse gold pairs rest on entries Wiktionary marks as uncertain or derived. Read-only: it rebuilds the
gold the way build_lemma.py does and changes no data file.

    python3 scripts/count_gold_flags.py            # prints the report
    python3 scripts/count_gold_flags.py --write    # also writes out/gold_flags.md and out/gold_flags.tsv

Why: build_lemma.py takes every Gothic and every Old Norse form anywhere in a Proto-Germanic descendants tree and pairs them all.
The hand check (out/spotcheck/) found that its errors come from entries the page marks as uncertain (>?) or derived (⇒). The
kaikki extract records some of these marks, so they can be counted over all pairs, not only the 50-word samples.

What the extract records (checked 2026-11-17 against the pages behind the hand-checked rows):
  * >? (uncertain link)  -> raw_tags 'uncertain'                                       (gaman -> man, unwerjan -> væra)
  * ⇒ (derived)          -> raw_tags 'reshaped by analogy or addition of morphemes', usually (afar -> aurfalr, ruma -> rúmaborg)
  * a form nested under another form of the same language is derived from it, tagged or not  (aurfalr under aur-, anaqal under *qal)
What it does not record, so this count misses it (the hand-checked samples remain the only evidence):
  * "(in X)": an unattested Gothic word known only inside the compound X shows up as a plain Gothic node X  (manaseþs, aiƕatundi)
  * some ⇒ lines carry no tag at all                                                    (lustus -> losti)

A flag is not a verdict. An uncertain answer is wrong under the hand-check rules (n). A derived form needs judgment: a prefix or
a suffix is accepted (y), a compound paired with a simple word is not (n). The report counts them separately.

Per pair, over the answers (the Old Norse forms the scored file accepts):
  clean           no answer flagged and the Gothic word not flagged
  extra           some answers flagged, at least one clean answer left (the word stays scorable, a little too generously)
  only            every answer flagged (no clean answer: the word may be unscorable)
and separately whether the Gothic word itself is flagged derived, and whether the answers come from more than one tree.
"""
import argparse
import collections
import csv
import importlib.util
import json
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

HERE = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location('build_lemma', HERE / 'scripts' / 'build_lemma.py')
bl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bl)

UNCERTAIN = 'uncertain'
DERIVED = 'derived'
DERIVED_TAG = 'reshaped by analogy or addition of morphemes'


def node_flags(node: dict, parent: Optional[dict]) -> Set[str]:
    """Flags of one descendants node: 'uncertain', 'derived' (tagged as reshaped, or nested under a form of its own language)."""
    tags = set(node.get('tags') or []) | set(node.get('raw_tags') or [])
    flags = set()
    if UNCERTAIN in tags:
        flags.add(UNCERTAIN)
    if DERIVED_TAG in tags or (parent is not None and parent.get('lang_code') == node.get('lang_code')):
        flags.add(DERIVED)
    return flags


def walk_with_parent(nodes: Optional[list], parent: Optional[dict] = None) -> Iterable[Tuple[dict, Optional[dict]]]:
    for node in nodes or []:
        yield node, parent
        yield from walk_with_parent(node.get('descendants'), node)


def read_flagged_sets(path: Path) -> List[Tuple[str, Dict[str, Set[str]], Dict[str, Set[str]]]]:
    """Like build_lemma.read_pg_sets, but each form keeps its flags: (headword, {gothic plain: flags}, {Old Norse word: flags}).
    The same forms survive as in read_pg_sets (borrowed Old Norse and non-Latin forms dropped). A form listed twice in one tree is
    flagged only if every listing is."""
    sets = []
    for line in open(path, encoding='utf8'):
        entry = json.loads(line)
        gothic: Dict[str, Set[str]] = {}
        norse: Dict[str, Set[str]] = {}
        for node, parent in walk_with_parent(entry.get('descendants')):
            word = node.get('word')
            if not word:
                continue
            code = node.get('lang_code')
            flags = node_flags(node, parent)
            if code == 'got':
                plain = bl.gothic_script_to_plain(word)
                if plain:
                    gothic[plain] = gothic[plain] & flags if plain in gothic else flags
            elif code == 'non':
                tags = set(node.get('tags') or []) | set(node.get('raw_tags') or [])
                if not (tags & bl.BORROWED_TAGS) and bl.is_latin_word(word):
                    norse[word] = norse[word] & flags if word in norse else flags
        if gothic and norse:
            sets.append((entry['word'], gothic, norse))
    return sets


def flagged_gold(sets, ud_lemmas: Set[str], min_len: int) -> Dict[str, dict]:
    """The gold of build_lemma.build_gold, with flags. For each Gothic word: answers {lowercased Old Norse: flags}, gothic_flags,
    trees. Across trees a form keeps only the flags it has in every tree it appears in (clean once means clean)."""
    gold: Dict[str, dict] = {}
    for pg_word, gothic, norse in sets:
        gs = {g: f for g, f in gothic.items() if len(g) >= min_len and g in ud_lemmas}
        ns: Dict[str, Set[str]] = {}
        for word, flags in norse.items():
            low = word.lower()
            if len(low) >= min_len:
                ns[low] = ns[low] & flags if low in ns else set(flags)
        if not (gs and ns):
            continue
        for g, gflags in gs.items():
            entry = gold.setdefault(g, {'answers': {}, 'gothic_flags': None, 'trees': []})
            entry['trees'].append(pg_word)
            entry['gothic_flags'] = set(gflags) if entry['gothic_flags'] is None else entry['gothic_flags'] & gflags
            for low, flags in ns.items():
                entry['answers'][low] = entry['answers'][low] & flags if low in entry['answers'] else set(flags)
    return gold


def classify(entry: dict) -> str:
    flagged = [a for a, f in entry['answers'].items() if f]
    if not flagged and not entry['gothic_flags']:
        return 'clean'
    if not flagged:
        return 'gothic_only'  # answers clean, the Gothic word itself derived
    return 'only' if len(flagged) == len(entry['answers']) else 'extra'


def read_scored(path: Path) -> Dict[str, Set[str]]:
    """{Gothic word: set of Old Norse answers} of the scored .cog file (rows with both sides)."""
    rows = list(csv.reader(open(path, encoding='utf8'), delimiter='\t'))[1:]
    return {r[0]: set(r[1].split('|')) for r in rows if len(r) > 1 and r[0] not in ('', '_') and r[1] not in ('', '_')}


def read_verdicts(folder: Path) -> Dict[str, Tuple[str, str]]:
    """{Gothic word: (verdict, file)} from the hand-checked sheets, for the agreement table."""
    out = {}
    for path in sorted(folder.glob('*.tsv')):
        rows = list(csv.reader(open(path, encoding='utf8'), delimiter='\t'))
        if not rows:
            continue
        header = rows[0]
        col = next((i for i, h in enumerate(header) if h.startswith('correct')), None)
        if col is None:
            continue
        for r in rows[1:]:
            if r and len(r) > col and r[col].strip():
                out[r[0]] = (r[col].strip().lower(), path.stem)
    return out


def fmt_flags(entry: dict) -> str:
    parts = [f"{a}[{','.join(sorted(f))}]" if f else a for a, f in sorted(entry['answers'].items())]
    return '|'.join(parts)


def report(gold: Dict[str, dict], scored: Dict[str, Set[str]], verdicts: Dict[str, Tuple[str, str]]) -> Tuple[str, List[list]]:
    words = sorted(scored)
    missing = [g for g in words if g not in gold]
    differ = [g for g in words if g in gold and set(gold[g]['answers']) != scored[g]]
    cls = {g: classify(gold[g]) for g in words if g in gold}
    counts = collections.Counter(cls.values())
    n = len(words)

    def by_flag(kind: str, flag: str) -> int:
        return sum(1 for g, c in cls.items() if c == kind and any(flag in f for f in gold[g]['answers'].values()))

    multi = sum(1 for g in cls if len(gold[g]['trees']) > 1)
    unc_only = sum(1 for g, c in cls.items() if c == 'only' and all(UNCERTAIN in f for f in gold[g]['answers'].values()))
    gothic_derived = sum(1 for g in cls if DERIVED in (gold[g]['gothic_flags'] or set()))

    def pct(k):
        return f'{k} ({k / n:.1%})' if n else str(k)

    lines = [
        '# Gold pairs resting on uncertain or derived Wiktionary entries', '',
        'Made by `scripts/count_gold_flags.py` from `raw/kaikki-ProtoGermanic.jsonl` and the UD corpus, over the scored file '
        '`out/got-non.lemma.full_noisy.cog`. A flag is not a verdict: see the script docstring for what each flag means and what '
        'the extract cannot show ("(in X)" compounds, untagged derived lines), which only the hand-checked samples cover.', '',
        f'- Gothic words scored: {n}. Rebuilt from the extract: {n - len(missing)}; answers identical to the scored file: '
        f'{n - len(missing) - len(differ)}.' + (f' **Not rebuilt: {", ".join(missing)}.**' if missing else '')
        + (f' **Answers differ: {", ".join(differ)}.**' if differ else ''), '',
        '| pair | count | meaning |', '|---|---|---|',
        f"| clean | {pct(counts['clean'])} | no answer flagged, Gothic word not flagged |",
        f"| extra | {pct(counts['extra'])} | some answers flagged, a clean answer left: uncertain {by_flag('extra', UNCERTAIN)}, derived {by_flag('extra', DERIVED)} |",
        f"| only | {pct(counts['only'])} | every answer flagged: uncertain {by_flag('only', UNCERTAIN)} (of which all-uncertain {unc_only}), derived {by_flag('only', DERIVED)} |",
        f"| gothic_only | {pct(counts['gothic_only'])} | answers clean, the Gothic word itself derived (a prefixed form is accepted under the rules) |",
        '',
        f'- Gothic word flagged derived (any class): {pct(gothic_derived)}.',
        f'- Answers taken from more than one Proto-Germanic tree: {pct(multi)} (merging can bring in a wrong form; fairƕus was fine).',
        '- Under the hand-check rules an uncertain answer is n, so the uncertain counts are a floor on the error from this source. '
        'Derived counts need judgment: prefixes and suffixes are y, compounds are n.',
    ]
    checked = [g for g in words if g in verdicts and g in cls]
    if checked:
        lines += ['', '## Against the hand-checked rows', '',
                  'Rows of `out/spotcheck/*.tsv` that are in the scored file, with the hand verdict and the flags the extract gives.', '',
                  '| Gothic word | verdict | class | answers [flags] | Gothic flags |', '|---|---|---|---|---|']
        for g in checked:
            lines.append(f"| {g} | {verdicts[g][0]} | {cls[g]} | {fmt_flags(gold[g])} | {','.join(sorted(gold[g]['gothic_flags'] or [])) or '-'} |")
        n_rows = [g for g in checked if verdicts[g][0] == 'n']
        caught = [g for g in n_rows if cls[g] != 'clean']
        lines += ['', f'- Hand n rows flagged by the extract: {len(caught)} of {len(n_rows)}'
                  + (f' (missed: {", ".join(g for g in n_rows if g not in caught)}).' if len(caught) < len(n_rows) else '.')]
    rows = [['gothic', 'class', 'answers_with_flags', 'gothic_flags', 'trees', 'hand_verdict']]
    for g in words:
        if g in cls:
            rows.append([g, cls[g], fmt_flags(gold[g]), ','.join(sorted(gold[g]['gothic_flags'] or [])),
                         '|'.join(gold[g]['trees']), verdicts.get(g, ('', ''))[0]])
    return '\n'.join(lines) + '\n', rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', type=Path, default=HERE / 'raw')
    ap.add_argument('--scored', type=Path, default=HERE / 'out' / 'got-non.lemma.full_noisy.cog')
    ap.add_argument('--spotcheck', type=Path, default=HERE / 'out' / 'spotcheck')
    ap.add_argument('--min-len', type=int, default=3)
    ap.add_argument('--write', action='store_true', help='also write out/gold_flags.md and out/gold_flags.tsv')
    args = ap.parse_args(argv)

    ud_counts, _, _, _ = bl.read_ud(args.raw / 'UD_Gothic-PROIEL')
    sets = read_flagged_sets(args.raw / 'kaikki-ProtoGermanic.jsonl')
    gold = flagged_gold(sets, set(ud_counts), args.min_len)
    text, rows = report(gold, read_scored(args.scored), read_verdicts(args.spotcheck))
    sys.stdout.reconfigure(encoding='utf-8')
    print(text)
    if args.write:
        (HERE / 'out' / 'gold_flags.md').write_text(text, encoding='utf8')
        with open(HERE / 'out' / 'gold_flags.tsv', 'w', encoding='utf8', newline='') as f:
            csv.writer(f, delimiter='\t', lineterminator='\n').writerows(rows)
    return 0


if __name__ == '__main__':
    sys.exit(main())
