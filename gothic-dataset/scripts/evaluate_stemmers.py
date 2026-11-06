"""Check the stemmers against attested inflected forms.

    python3 scripts/evaluate_stemmers.py [--raw raw] [--out out/stemmer_eval.md]

Idea: for a noun or adjective, the longest prefix shared by the lemma and all its attested inflected forms is roughly its
stem (nouns and adjectives do not have the vowel changes that verbs do). We compare the rule stem with that prefix:
  exact       same as the shared prefix
  too long    the rule left letters on that change between forms (ending not stripped, or only partly)
  too short   the rule removed letters that stay the same in every form (over-stripping)
Gothic forms come from the tokens of UD Gothic-PROIEL. Old Norse forms come from the inflected-form entries of the
Wiktionary extract. Only lemmas with at least 3 distinct forms are used, so the numbers describe frequent words.
"""
import argparse
import collections
import glob
import os.path
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_lemma as bl  # noqa: E402
from stemmers import gothic_stem, norse_stem  # noqa: E402


def common_prefix(words) -> str:
    return os.path.commonprefix(sorted(words)) if words else ''


def gothic_paradigms(ud_dir: Path, min_forms: int = 3):
    """{lemma: set of forms} for noun and adjective lemmas, from corpus tokens."""
    forms = collections.defaultdict(set)
    pos = collections.defaultdict(collections.Counter)
    for path in sorted(glob.glob(str(ud_dir / '*.conllu'))):
        for line in open(path, encoding='utf8'):
            if line.startswith('#') or not line.strip():
                continue
            c = line.rstrip('\n').split('\t')
            if '-' in c[0] or '.' in c[0]:
                continue
            lemma = bl.normalize_ud_lemma(c[2])
            form = ''.join(ch for ch in unicodedata.normalize('NFD', c[1].lower()) if not unicodedata.combining(ch))
            if lemma and form and all(ch in bl.PLAIN_ALPHABET for ch in form):
                forms[lemma].add(form)
                pos[lemma][c[3]] += 1
    return {l: f | {l} for l, f in forms.items()
            if pos[l].most_common(1)[0][0] in ('NOUN', 'ADJ') and len(f | {l}) >= min_forms + 1 - 1 and len(f - {l}) >= min_forms - 1}


def norse_paradigms(path: Path, min_forms: int = 3):
    """{lemma: set of forms} for noun and adjective lemmas, from the inflected-form entries."""
    lemma_pos, forms = {}, collections.defaultdict(set)
    for line in open(path, encoding='utf8'):
        e = json_load(line)
        if not bl.is_latin_word(e['word']):
            continue
        senses = e.get('senses') or []
        targets = {t.get('word') for s in senses for t in s.get('form_of', []) if t.get('word')}
        if senses and all('form_of' in s for s in senses) and targets:
            for t in targets:
                if bl.is_latin_word(t):
                    forms[t.lower()].add(e['word'].lower())
        elif bl.is_norse_lemma_entry(e):
            lemma_pos.setdefault(e['word'].lower(), set()).add(e['pos'])
    return {l: f | {l} for l, f in forms.items()
            if lemma_pos.get(l, set()) & {'noun', 'adj'} and len(f - {l}) >= min_forms}


def json_load(line):
    import json
    return json.loads(line)


def usable(paradigms):
    """Keep lemmas whose forms share at least 3 letters. Without that, sound changes (u-umlaut in Old Norse, for
    example) leave no shared prefix and there is nothing to compare with."""
    return {l: f for l, f in paradigms.items() if len(common_prefix(f)) >= 3}


def evaluate(paradigms, stemmer):
    counts = collections.Counter()
    bad = []
    for lemma, forms in sorted(paradigms.items()):
        target = common_prefix(forms)
        stem = stemmer(lemma)
        if stem == target:
            counts['exact'] += 1
        elif len(stem) > len(target) and stem.startswith(target):
            counts['too long'] += 1
            bad.append((lemma, stem, target, 'too long'))
        elif len(stem) < len(target) and target.startswith(stem):
            counts['too short'] += 1
            bad.append((lemma, stem, target, 'too short'))
        else:
            counts['other'] += 1
            bad.append((lemma, stem, target, 'other'))
    return counts, bad


def report(name, all_paradigms, stemmer, sample=14) -> str:
    paradigms = usable(all_paradigms)
    counts, bad = evaluate(paradigms, stemmer)
    n = len(paradigms)
    lines = [f'## {name}: {n} noun and adjective lemmas checked '
             f'({len(all_paradigms)} had at least 3 attested forms, {len(all_paradigms) - n} left out because their forms share fewer than 3 letters)', '']
    lines.append('| result | lemmas | share |\n|---|---|---|')
    for k in ('exact', 'too long', 'too short', 'other'):
        lines.append(f'| {k} | {counts[k]} | {counts[k] / n:.1%} |')
    short = collections.Counter(l[len(s_):] for l, s_, t, kind in bad if kind == 'too short')
    long_ = collections.Counter(l[len(t):] for l, s_, t, kind in bad if kind == 'too long')
    lines += ['', 'What went wrong:', '',
              '- too short, the ending we removed that should have stayed: ' + ', '.join(f'-{e} ({c})' for e, c in short.most_common(8)),
              '- too long, the ending we left on that should have been removed: ' + ', '.join(f'-{e} ({c})' for e, c in long_.most_common(10)),
              '', 'Examples (lemma, rule stem, shared prefix of all forms):', '']
    for kind in ('too long', 'too short', 'other'):
        ex = [b for b in bad if b[3] == kind][:sample // 3 + 1]
        lines.append(f'- {kind}: ' + ', '.join(f'{l} -> {s_} (forms share {t})' for l, s_, t, _ in ex))
    lines.append('')
    return '\n'.join(lines)


def main():
    here = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--raw', type=Path, default=here / 'raw')
    ap.add_argument('--out', type=Path, default=here / 'out' / 'stemmer_eval.md')
    args = ap.parse_args()
    got = gothic_paradigms(args.raw / 'UD_Gothic-PROIEL')
    non = norse_paradigms(args.raw / 'kaikki-OldNorse.jsonl')
    text = '# Stemmer check\n\n' + report('Gothic', got, gothic_stem) + '\n' + report('Old Norse', non, norse_stem)
    # Baseline for context: leaving every word unstemmed.
    text += '\n## Baseline: no stemming\n\n' + '\n'.join(
        f'- {name}: exact {evaluate(usable(par), lambda w: w)[0]["exact"] / len(usable(par)):.1%}' for name, par in (('Gothic', got), ('Old Norse', non))) + '\n'
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(text, encoding='utf8')
    print(text)


if __name__ == '__main__':
    main()
