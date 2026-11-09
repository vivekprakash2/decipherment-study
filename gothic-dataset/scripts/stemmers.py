"""Simple rule-based stemmers for Gothic and Old Norse dictionary forms (lemmas).

A stem here means the lemma without its inflectional ending: Gothic dags and Old Norse dagr both give dag. The rules are
suffix stripping only, written from the grammar of the two languages and checked against attested inflected forms by
scripts/evaluate_stemmers.py. They are deliberately simple and will be wrong for irregular words.

Input is the plain-letter, lowercase form used in the dataset (Gothic: corpus letters with thorn and hwair; Old Norse:
Wiktionary spelling). A stem is never shorter than MIN_STEM letters, so short words are left alone.
"""
from typing import Tuple

MIN_STEM = 3

# Gothic dictionary forms. Verbs: infinitive -jan (weak class 1), -nan (class 4), -an (strong), -on (class 2 weak, written
# with long o). Nouns and adjectives: nominative singular -s, -is (ja-stems), -us (u-stems), -a, -i, -u (weak and vowel
# stems), -ei (feminine abstract nouns), -eis (ja-stems with a long i). Longest ending is tried first. A final -o is NOT
# stripped: in weak feminine nouns (aglo, aglons) every case form keeps it, so it belongs to the stem.
GOTHIC_ENDINGS = ('jan', 'nan', 'eis', 'ei', 'us', 'is', 'an', 'on', 'a', 'i', 'u', 's')

# Old Norse dictionary forms. Verbs: infinitive -a, -ja. Nouns and adjectives: nominative -r (masculine), -ill (mikill,
# lítill), -a (weak feminine and neuter, also the verb infinitive), -i (weak masculine), -u. When no ending is stripped, a
# doubled final consonant that comes from assimilating -r (steinn, stóll, gamall) is reduced to one.
NORSE_ENDINGS = ('ill', 'ja', 'a', 'i', 'u', 'r')
NORSE_DOUBLED = ('ll', 'nn', 'ss', 'rr')


def strip_suffix(word: str, endings: Tuple[str, ...], min_stem: int = MIN_STEM) -> Tuple[str, str]:
    """Remove the first ending in `endings` that leaves at least `min_stem` letters. Returns (stem, ending removed)."""
    for ending in endings:
        if word.endswith(ending) and len(word) - len(ending) >= min_stem:
            return word[:-len(ending)], ending
    return word, ''


def gothic_stem(word: str) -> str:
    return strip_suffix(word, GOTHIC_ENDINGS)[0]


def norse_stem(word: str) -> str:
    stem, ending = strip_suffix(word, NORSE_ENDINGS)
    if not ending:
        for doubled in NORSE_DOUBLED:
            if word.endswith(doubled) and len(word) - 1 >= MIN_STEM:
                return word[:-1]
    return stem
