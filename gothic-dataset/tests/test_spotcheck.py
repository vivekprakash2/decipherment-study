import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('spotcheck', Path(__file__).resolve().parents[1] / 'scripts/spotcheck.py')
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

SHEET = 'gothic\told_norse\told_english\tproto_germanic\tcorpus_tokens\tcorrect (y/n)\n' + ''.join(
    f'w{i}\tn{i}\te{i}\tp{i}\t{i}\t\n' for i in range(10))


def test_blocks_cover_every_row_and_are_even():
    assert sc.blocks(50, 4) == [13, 13, 12, 12]
    assert sc.blocks(10, 3) == [4, 3, 3] and sum(sc.blocks(50, 4)) == 50


def test_split_gives_each_person_a_distinct_block(tmp_path):
    sheet = tmp_path / 'sheet.tsv'
    sheet.write_text(SHEET, encoding='utf8')
    written = sc.split(['Ann', 'Bo', 'Cy'], sheet=sheet, out=tmp_path / 'out')
    assert [v[1] for v in written.values()] == [4, 3, 3]
    seen = []
    for name in ('ann', 'bo', 'cy'):
        header, rows = sc.read_sheet(tmp_path / 'out' / f'{name}.tsv')
        assert header[-2:] == [sc.CHECK, 'note']
        seen += [r['gothic'] for r in rows]
    assert seen == [f'w{i}' for i in range(10)]


def test_summarize_counts_answers_and_applies_the_threshold(tmp_path):
    sheet = tmp_path / 'sheet.tsv'
    sheet.write_text(SHEET, encoding='utf8')
    sc.split(['Ann', 'Bo'], sheet=sheet, out=tmp_path / 'out')
    assert 'nothing checked yet' in sc.summarize(tmp_path / 'out')
    path = tmp_path / 'out' / 'ann.tsv'
    lines = path.read_text(encoding='utf8').splitlines()
    cells = [l.split('\t') for l in lines]
    for i, answer in ((1, 'y'), (2, 'y'), (3, 'n'), (4, '?')):
        cells[i][-2] = answer
    cells[3][-1] = 'old english form is a loan'
    path.write_text('\n'.join('\t'.join(c) for c in cells) + '\n', encoding='utf8')
    text = sc.summarize(tmp_path / 'out')
    assert 'Checked: 3 (y 2, n 1); unsure: 1; not yet checked: 6.' in text
    assert 'Share wrong among the checked: 33% (1 of 3).' in text and 'ABOVE the threshold' in text
    assert 'old english form is a loan' in text
