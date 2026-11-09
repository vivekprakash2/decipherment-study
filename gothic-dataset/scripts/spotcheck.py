"""Share out the 50-word gold check between people, and add up their answers.

    python3 scripts/spotcheck.py split --names Letitia Colin Soham Vivek     # writes out/spotcheck/<name>.tsv, one block of rows each
    python3 scripts/spotcheck.py summarize [--write]                         # reads every out/spotcheck/*.tsv

The sheet is out/got-common.spotcheck.tsv: 50 random Gothic words of the relatedness files, each with its cognates in Old Norse, Old English
and Proto-Germanic as the build found them in Wiktionary. Nobody has checked these by hand, and the study's claim that evaluation is exact
depends on them being right.

How to fill your file (out/spotcheck/<your name>.tsv), one row per Gothic word:
  1. Search the Gothic word on en.wiktionary.org (entries are filed under the Gothic script, and the search finds them by transliteration).
     Read its Etymology section and its Descendants or Related terms.
  2. Put y in the column `correct (y/n/?)` if every listed Old Norse, Old English and Proto-Germanic form comes from the same root as the
     Gothic word. Put n if any listed form is a loan, comes from a different root, or is a compound paired with a simple word. Put ? if you
     cannot tell.
  3. For every n or ?, write in `note` which form is wrong and why, in a few words.
Do not change any other column. Commit only your own file.

`summarize` counts y, n and ? over all files. The share wrong is n out of y plus n; if it is above 10%, the filters are tightened (for
example direct inheritance only) and the files rebuilt. Words still unchecked are listed.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
SHEET = HERE / 'out' / 'got-common.spotcheck.tsv'
OUT = HERE / 'out' / 'spotcheck'
CHECK = 'correct (y/n/?)'
THRESHOLD = 0.10


def read_sheet(path):
    lines = Path(path).read_text(encoding='utf8').splitlines()
    header = lines[0].split('\t')
    rows = []
    for line in lines[1:]:
        if line:
            cells = line.split('\t')
            rows.append(dict(zip(header, cells + [''] * (len(header) - len(cells)))))
    return header, rows


def blocks(n, parts):
    """Sizes of `parts` consecutive blocks of n rows, as even as possible, larger blocks first."""
    base, extra = divmod(n, parts)
    return [base + (i < extra) for i in range(parts)]


def split(names, sheet=SHEET, out=OUT):
    header, rows = read_sheet(sheet)
    columns = [c for c in header if not c.startswith('correct')] + [CHECK, 'note']
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    start, written = 0, {}
    for name, size in zip(names, blocks(len(rows), len(names))):
        mine = rows[start:start + size]
        start += size
        text = '\t'.join(columns) + '\n' + ''.join('\t'.join(r.get(c, '') for c in columns[:-2]) + '\t\t\n' for r in mine)
        path = out / f'{name.lower()}.tsv'
        path.write_text(text, encoding='utf8')
        written[name] = (path, len(mine), mine[0]['gothic'], mine[-1]['gothic'])
    return written


def summarize(folder=OUT):
    counts = {'y': 0, 'n': 0, '?': 0, '': 0}
    problems, per_file = [], {}
    for path in sorted(Path(folder).glob('*.tsv')):
        header, rows = read_sheet(path)
        mine = {'y': 0, 'n': 0, '?': 0, '': 0}
        for r in rows:
            answer = r.get(CHECK, '').strip().lower()
            answer = answer if answer in mine else '?'
            mine[answer] += 1
            counts[answer] += 1
            if answer in ('n', '?'):
                problems.append((path.stem, r['gothic'], answer, r.get('note', '')))
        per_file[path.stem] = mine
    checked = counts['y'] + counts['n']
    wrong = counts['n'] / checked if checked else 0.0
    lines = ['# Gold check of 50 Gothic words', '',
             f"- Checked: {checked} (y {counts['y']}, n {counts['n']}); unsure: {counts['?']}; not yet checked: {counts['']}.",
             f'- Share wrong among the checked: {wrong:.0%}' + (f' ({counts["n"]} of {checked}).' if checked else '.'),
             f'- Rule: above {THRESHOLD:.0%}, tighten the filters and rebuild. ' + (
                 'Status: ABOVE the threshold.' if wrong > THRESHOLD else 'Status: not above the threshold.' if checked else 'Status: nothing checked yet.'),
             '', '| file | y | n | ? | unchecked |', '|---|---|---|---|---|']
    lines += [f"| {name} | {m['y']} | {m['n']} | {m['?']} | {m['']} |" for name, m in per_file.items()]
    if problems:
        lines += ['', '## Rows marked n or ?', '', '| checked by | Gothic word | answer | note |', '|---|---|---|---|']
        lines += [f'| {who} | {word} | {answer} | {note} |' for who, word, answer, note in problems]
    return '\n'.join(lines) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    sp = sub.add_parser('split')
    sp.add_argument('--names', nargs='+', required=True)
    su = sub.add_parser('summarize')
    su.add_argument('--write', action='store_true', help='also write out/spotcheck/SUMMARY.md')
    args = ap.parse_args(argv)
    if args.command == 'split':
        for name, (path, n, first, last) in split(args.names).items():
            print(f'{name}: {n} words ({first} to {last}) in {path}')
    else:
        text = summarize()
        print(text)
        if args.write:
            (OUT / 'SUMMARY.md').write_text(text, encoding='utf8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
