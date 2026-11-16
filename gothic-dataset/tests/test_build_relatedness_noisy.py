import importlib.util
import json
from pathlib import Path

_dir = Path(__file__).resolve().parents[1] / 'scripts'
spec = importlib.util.spec_from_file_location('build_relatedness_noisy', _dir / 'build_relatedness_noisy.py')
brn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brn)


def _node(code, word, **kw):
    return {'lang_code': code, 'word': word, **kw}


def _entry(word, pos='noun', **sense):
    return {'word': word, 'pos': pos, 'senses': [sense or {'glosses': ['x']}]}


def write_raw(tmp):
    raw = tmp / 'raw'
    (raw / 'UD_Gothic-PROIEL').mkdir(parents=True)
    pg = [
        {'word': '*dagaz', 'pos': 'noun', 'senses': [{}], 'descendants': [_node('got', '𐌳𐌰𐌲𐍃'), _node('non', 'dagr'), _node('ang', 'dæġ')]},
        {'word': '*gardaz', 'pos': 'noun', 'senses': [{}], 'descendants': [_node('got', '𐌲𐌰𐍂𐌳𐍃'), _node('non', 'garðr'), _node('ang', 'geard')]},
        {'word': '*wulfaz', 'pos': 'noun', 'senses': [{}], 'descendants': [_node('non', 'úlfr'), _node('ang', 'wulf')]},  # no Gothic
        {'word': '*stainaz', 'pos': 'noun', 'senses': [{}], 'descendants': []},                                          # no Gothic
    ]
    (raw / 'kaikki-ProtoGermanic.jsonl').write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in pg) + '\n', encoding='utf8')
    non = [_entry('dagr'), _entry('garðr'), _entry('úlfr'), _entry('steinn'), _entry('hundr'), _entry('hundar', form_of=[{'word': 'hundr'}]),
           _entry('á')]
    ang = [_entry('dæġ'), _entry('geard'), _entry('wulf'), _entry('stān'), _entry('hund'), _entry('hundas', alt_of=[{'word': 'hund'}])]
    for name, entries in (('kaikki-OldNorse.jsonl', non), ('kaikki-OldEnglish.jsonl', ang)):
        (raw / name).write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in entries) + '\n', encoding='utf8')
    words = ('dags', 'gards', 'wulfs', 'hlaibs', 'mats', 'boka', 'fisks')
    conllu = '\n'.join(f'1\t{w}\t{w}\tNOUN\t_\t_\t0\troot\t_\t_' for w in words) + '\n'
    (raw / 'UD_Gothic-PROIEL' / 'got.conllu').write_text(conllu, encoding='utf8')
    return raw


def read(path):
    lines = Path(path).read_text(encoding='utf8').splitlines()
    return lines[0], [tuple(r.split('\t')) for r in lines[1:]]


def test_noisy_files_share_gothic_side_and_keep_noise_out_of_the_trees(tmp_path):
    out = tmp_path / 'out'
    manifest = brn.build(write_raw(tmp_path), out, seed=0, pairs=2, min_len=3, frac_lost=0.4, frac_known=0.5, strip_marks=False)
    assert manifest['counts']['gothic_noise_words'] == 3  # 2 / 0.4 = 5 Gothic words in all
    gothic = {}
    for code in ('non', 'ang', 'pgmc'):
        header, rows = read(out / f'got-{code}.common.noisy.cog')
        assert header == f'got\t{code}'
        gothic[code] = sorted(g for g, _ in rows if g != '_')
        paired = {g: k for g, k in rows if g != '_' and k != '_'}
        assert sorted(paired) == ['dags', 'gards']
        noise_known = {k for g, k in rows if g == '_'}
        assert noise_known.isdisjoint({w for k in paired.values() for w in k.split('|')})
    assert gothic['non'] == gothic['ang'] == gothic['pgmc']
    noise_got = [g for g in gothic['non'] if g not in ('dags', 'gards')]
    assert len(noise_got) == 3 and set(noise_got) <= {'wulfs', 'hlaibs', 'mats', 'boka', 'fisks'}


def test_known_noise_is_dictionary_entries_not_inflected_forms_or_cognates(tmp_path):
    raw = write_raw(tmp_path)
    non = brn.dictionary_words(raw / 'kaikki-OldNorse.jsonl', 3, False)
    assert 'hundar' not in non and 'hundr' in non and 'á' not in non  # inflected form and a too-short word are out
    ang = brn.dictionary_words(raw / 'kaikki-OldEnglish.jsonl', 3, False)
    assert 'hundas' not in ang and 'hund' in ang
    trees = brn.br.read_trees(raw / 'kaikki-ProtoGermanic.jsonl')
    linked = brn.linked_words(trees, False)
    assert {'dagr', 'garðr'} <= linked['non'] and 'steinn' not in linked['non'] and 'dagaz' in linked['pgmc']
