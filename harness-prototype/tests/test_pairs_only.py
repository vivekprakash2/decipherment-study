import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('make_pairs_only', Path(__file__).resolve().parents[1] / 'scripts/make_pairs_only.py')
mp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mp)

SMALL = Path(__file__).resolve().parents[1] / 'data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog'


def test_keeps_only_rows_with_both_sides_in_order():
    lines = 'lost\tknown\nabc\txyz\ndef\t_\n_\tqqq\nghi\tuvw|rst\n'.split('\n')
    header, kept = mp.pairs_only(lines)
    assert header == 'lost\tknown'
    assert kept == ['abc\txyz', 'ghi\tuvw|rst']


def test_real_small_file_gives_221_pairs_and_303_hebrew_words():
    if not SMALL.exists():
        import pytest
        pytest.skip('run scripts/prepare_data.sh first')
    header, kept = mp.pairs_only(SMALL.read_text(encoding='utf8').split('\n'))
    assert len(kept) == 221
    assert len({w for row in kept for w in row.split('\t')[1].split('|')}) == 303
