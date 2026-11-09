import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location('build_relatedness', Path(__file__).resolve().parents[1] / 'scripts/build_relatedness.py')
br = importlib.util.module_from_spec(spec)
spec.loader.exec_module(br)


def _node(code, word, **kw):
    return {'lang_code': code, 'word': word, **kw}


def write_raw(tmp):
    raw = tmp / 'raw'
    (raw / 'UD_Gothic-PROIEL').mkdir(parents=True)
    pg = [
        {'word': 'dagaz', 'descendants': [_node('got', '𐌳𐌰𐌲𐍃'), _node('non', 'dagr'), _node('ang', 'dæġ'), _node('ang', 'dæg')]},
        {'word': 'gardaz', 'descendants': [_node('got', '𐌲𐌰𐍂𐌳𐍃'), _node('non', 'garðr'), _node('ang', 'geard'),
                                          _node('ang', 'gerd', raw_tags=['borrowed'])]},
        {'word': 'af', 'descendants': [_node('got', '𐌰𐍆'), _node('non', 'af'), _node('ang', 'of')]},          # too short
        {'word': 'wulfaz', 'descendants': [_node('got', '𐍅𐌿𐌻𐍆𐍃'), _node('non', 'úlfr'), _node('ang', 'wulf')]},  # not in the corpus
        {'word': 'hlaifaz', 'descendants': [_node('got', '𐌷𐌻𐌰𐌹𐌱𐍃'), _node('non', 'hleifr')]},                 # no Old English
    ]
    (raw / 'kaikki-ProtoGermanic.jsonl').write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in pg) + '\n', encoding='utf8')
    conllu = '\n'.join(f'1\t{w}\t{w}\tNOUN\t_\t_\t0\troot\t_\t_' for w in ('dags', 'gards', 'af', 'hlaibs')) + '\n'
    (raw / 'UD_Gothic-PROIEL' / 'got.conllu').write_text(conllu, encoding='utf8')
    return raw


def test_normalize():
    assert br.normalize('*Dagaz', False) == 'dagaz'
    assert br.normalize('dæġ', False) == 'dæġ'
    assert br.normalize('dæġ', True) == 'dæg'
    assert br.normalize('Ǫ', False) == 'ǫ'


def test_read_trees_drops_borrowed_and_keeps_both_languages(tmp_path):
    trees = br.read_trees(write_raw(tmp_path) / 'kaikki-ProtoGermanic.jsonl')
    by_head = {h: (g, k) for h, g, k in trees}
    assert by_head['dagaz'][0] == {'dags'} and by_head['dagaz'][1]['ang'] == {'dæġ', 'dæg'}
    assert by_head['gardaz'][1]['ang'] == {'geard'}            # the borrowed form is gone
    assert by_head['hlaifaz'][1]['ang'] == set()


def test_gold_and_common_set(tmp_path):
    raw = write_raw(tmp_path)
    trees = br.read_trees(raw / 'kaikki-ProtoGermanic.jsonl')
    gold = br.build_gold(trees, {'dags', 'gards', 'af', 'hlaibs'}, 3, False)
    assert set(gold) == {'dags', 'gards', 'hlaibs'}            # af is shorter than 3 letters; wulfs is not in the corpus
    assert gold['dags'] == {'non': {'dagr'}, 'ang': {'dæġ', 'dæg'}, 'pgmc': {'dagaz'}}
    assert gold['hlaibs']['ang'] == set()
    assert br.common_words(gold) == ['dags', 'gards']          # hlaibs has no Old English cognate


def test_build_writes_aligned_files(tmp_path):
    raw = write_raw(tmp_path)
    out = tmp_path / 'out'
    manifest = br.build(raw, out, seed=0, min_len=3, strip_marks=False, spotcheck=50)
    assert manifest['counts']['common_gothic_words'] == 2
    files = {c: (out / f'got-{c}.common.pairs_only.cog').read_text(encoding='utf8').splitlines() for c in br.LANGS}
    assert all(lines[0] == f'got\t{c}' for c, lines in files.items())
    gothic = {c: [row.split('\t')[0] for row in lines[1:]] for c, lines in files.items()}
    assert gothic['non'] == gothic['ang'] == gothic['pgmc'] and sorted(gothic['non']) == ['dags', 'gards']
    assert dict(row.split('\t') for row in files['ang'][1:])['dags'] == 'dæg|dæġ'
    assert (out / 'got-common.spotcheck.tsv').exists() and (out / 'got-common.manifest.json').exists()


def test_single_files_have_one_cognate_per_word(tmp_path):
    raw = write_raw(tmp_path)
    out = tmp_path / 'out'
    manifest = br.build(raw, out, seed=0, min_len=3, strip_marks=False, spotcheck=50)
    full = {c: dict(r.split('\t') for r in (out / f'got-{c}.common.pairs_only.cog').read_text(encoding='utf8').splitlines()[1:]) for c in br.LANGS}
    for c in br.LANGS:
        rows = (out / f'got-{c}.common.single.pairs_only.cog').read_text(encoding='utf8').splitlines()
        assert rows[0] == f'got\t{c}'
        single = dict(r.split('\t') for r in rows[1:])
        assert set(single) == set(full[c])                       # same Gothic words
        assert all('|' not in v and v in full[c][g].split('|') for g, v in single.items())   # one of the listed cognates
        assert manifest['counts']['per_language'][c]['known_words_in_single_file'] == len(set(single.values()))
    again = br.build(raw, tmp_path / 'out2', seed=0, min_len=3, strip_marks=False, spotcheck=50)
    assert (out / 'got-ang.common.single.pairs_only.cog').read_text(encoding='utf8') == (tmp_path / 'out2' / 'got-ang.common.single.pairs_only.cog').read_text(encoding='utf8')
