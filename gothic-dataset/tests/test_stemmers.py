import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from stemmers import MIN_STEM, gothic_stem, norse_stem, strip_suffix  # noqa: E402


def test_gothic_stems():
    for word, stem in [('dags', 'dag'), ('gasts', 'gast'), ('giba', 'gib'), ('sunus', 'sun'), ('harjis', 'harj'),
                       ('managei', 'manag'), ('fairneis', 'fairn'), ('niman', 'nim'), ('nasjan', 'nas'), ('fullnan', 'full'),
                       ('salbon', 'salb'), ('hairto', 'hairto'), ('aglo', 'aglo'), ('wair', 'wair'), ('guþ', 'guþ')]:
        assert gothic_stem(word) == stem, word


def test_norse_stems():
    for word, stem in [('hestr', 'hest'), ('steinn', 'stein'), ('stóll', 'stól'), ('gamall', 'gamal'), ('tunga', 'tung'),
                       ('kalla', 'kall'), ('skepja', 'skep'), ('mikill', 'mik'), ('gumi', 'gum'), ('barn', 'barn'),
                       ('stórr', 'stór'), ('vera', 'ver')]:
        assert norse_stem(word) == stem, word


def test_short_words_are_left_alone():
    assert gothic_stem('is') == 'is' and gothic_stem('ik') == 'ik' and gothic_stem('ains') == 'ain'
    assert norse_stem('áss') == 'áss'            # reducing the double s would leave 2 letters
    assert strip_suffix('abc', ('c',)) == ('abc', '')   # stripping would leave 2 letters
    for word in ('is', 'sa', 'an', 'ás', 'guþ', 'wair'):
        assert len(gothic_stem(word)) == len(word) or len(gothic_stem(word)) >= MIN_STEM
