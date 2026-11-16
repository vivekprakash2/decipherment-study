import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('thin_by_text', Path(__file__).resolve().parents[1] / 'scripts/thin_by_text.py')
tt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tt)

ROWS = [('dags', 'dagr'), ('gards', 'garðr|gerði'), ('wulfs', 'úlfr'), ('mats', '_'), ('boka', '_'), ('_', 'steinn')]


def test_words_whose_lemma_is_absent_are_dropped_and_their_known_words_stay():
    kept, stats = tt.thin(ROWS, {'dags', 'mats'})
    assert ('dags', 'dagr') in kept and ('mats', '_') in kept and ('_', 'steinn') in kept
    assert all(g not in ('gards', 'wulfs', 'boka') for g, _ in kept)
    assert {n for g, n in kept if g == '_'} == {'steinn', 'garðr', 'gerði', 'úlfr'}   # the known vocabulary stays complete
    assert stats == {'pairs_before': 3, 'pairs_kept': 1, 'gothic_noise_before': 2, 'gothic_noise_kept': 1, 'known_words_left_unpaired': 3}


def test_everything_survives_when_every_lemma_is_seen():
    kept, stats = tt.thin(ROWS, {'dags', 'gards', 'wulfs', 'mats', 'boka'})
    assert sorted(kept) == sorted(ROWS) and stats['known_words_left_unpaired'] == 0


def test_a_known_word_kept_by_another_pair_is_not_added_twice():
    kept, _ = tt.thin([('a', 'x|y'), ('b', 'y')], {'a'})
    assert kept == [('a', 'x|y')]


def test_kept_lemmas_grow_with_the_fraction_and_are_seeded():
    sentences = [{f'w{i}', f'w{i + 1}'} for i in range(100)]
    small, large = tt.kept_lemmas(sentences, 0.1, 1), tt.kept_lemmas(sentences, 0.5, 1)
    assert len(small) < len(large) and tt.kept_lemmas(sentences, 0.1, 1) == small and tt.kept_lemmas(sentences, 0.1, 2) != small
