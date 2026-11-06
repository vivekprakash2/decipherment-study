import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location('build_lemma', Path(__file__).resolve().parents[1] / 'scripts/build_lemma.py')
bl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bl)


def test_gothic_script_to_plain():
    assert bl.gothic_script_to_plain('𐌰𐍆') == 'af'
    assert bl.gothic_script_to_plain('𐌳𐌰𐌲𐍃') == 'dags'
    assert bl.gothic_script_to_plain('𐍈𐌰') == 'ƕa' and bl.gothic_script_to_plain('𐌸𐌿') == 'þu'
    assert bl.gothic_script_to_plain('abc') is None and bl.gothic_script_to_plain('') is None


def test_normalize_ud_lemma():
    assert bl.normalize_ud_lemma('at-steigan') == 'atsteigan'
    assert bl.normalize_ud_lemma('*seins') == 'seins'
    assert bl.normalize_ud_lemma('aigan*') == 'aigan'      # trailing star marks a restored lemma
    assert bl.normalize_ud_lemma('ā-b') == 'ab'
    assert bl.normalize_ud_lemma('Iesus') == 'iesus'
    assert bl.normalize_ud_lemma('a=b') is None


def test_is_latin_word():
    assert bl.is_latin_word('garðr') and bl.is_latin_word('bǫð')
    assert not bl.is_latin_word('ᚴᛅᚱ') and not bl.is_latin_word('two words') and not bl.is_latin_word('-ligr')


def _node(code, word, **kw):
    return {'lang_code': code, 'word': word, **kw}


def make_raw(tmp):
    raw = tmp / 'raw'
    (raw / 'UD_Gothic-PROIEL').mkdir(parents=True)
    pg = [
        {'word': '*dagaz', 'descendants': [_node('got', '𐌳𐌰𐌲𐍃'), _node('non', 'dagr'), _node('non', 'Dagr'), _node('ang', 'dæg')]},
        {'word': '*gardaz', 'descendants': [_node('got', '𐌲𐌰𐍂𐌳𐍃'), _node('non', 'garðr'), _node('non', 'ᚴᛅᚱᚦᚱ'),
                                           _node('non', 'garðr borrowed', tags=[]), _node('non', 'gerði', raw_tags=['borrowed'])]},
        {'word': '*af', 'descendants': [_node('got', '𐌰𐍆'), _node('non', 'af')]},
        {'word': '*wulfaz', 'descendants': [_node('got', '𐍅𐌿𐌻𐍆𐍃'), _node('non', 'úlfr')]},   # not in the corpus
        {'word': '*gibaną', 'descendants': [_node('got', '𐌲𐌹𐌱𐌰𐌽')]},                         # no Old Norse descendant
        {'word': '*nested', 'descendants': [{'lang_code': 'gmw-pro', 'word': '*x', 'descendants': [_node('non', 'nestr')]},
                                            _node('got', '𐌽𐌴𐍃𐍄𐍃')]},
    ]
    (raw / 'kaikki-ProtoGermanic.jsonl').write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in pg), encoding='utf8')
    forms = [{'word': 'hestar', 'pos': 'noun', 'senses': [{'form_of': [{'word': 'hestr'}]}]},
             {'word': 'esk', 'pos': 'noun', 'senses': [{'alt_of': [{'word': 'ask'}]}]},
             {'word': 'ᚠ', 'pos': 'character'}, {'word': 'hlutr', 'pos': 'letter'}]
    non = forms + [{'word': w, 'pos': p} for w, p in [('dagr', 'noun'), ('Dagr', 'name'), ('garðr', 'noun'), ('úlfr', 'noun'), ('nestr', 'noun'),
                                              ('hundr', 'noun'), ('fiskr', 'noun'), ('maðr', 'noun'), ('konungr', 'noun'),
                                              ('af', 'prep'), ('two words', 'phrase'), ('ᚴᛅᚱ', 'noun')]]
    (raw / 'kaikki-OldNorse.jsonl').write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in non), encoding='utf8')
    conllu = ('# sent_id = 1\n1\tdags\tdags\tNOUN\t_\t_\t0\troot\t_\t_\n2\tgards\tgards\tNOUN\t_\t_\t1\tobj\t_\t_\n'
              '3\taf\taf\tADP\t_\t_\t1\tcase\t_\t_\n4\tnests\tnests\tNOUN\t_\t_\t1\tobj\t_\t_\n'
              '5\tx\tat-giban\tVERB\t_\t_\t1\tobj\t_\t_\n6\tx\tgiba\tNOUN\t_\t_\t1\tobj\t_\t_\n7\tx\tmanna\tNOUN\t_\t_\t1\tobj\t_\t_\n'
              '8\tx\tweis\tPRON\t_\t_\t1\tobj\t_\t_\n9\tx\tfisks\tNOUN\t_\t_\t1\tobj\t_\t_\n10\tx\tbad·lemma\tNOUN\t_\t_\t1\tobj\t_\t_\n')
    (raw / 'UD_Gothic-PROIEL' / 'got_proiel-ud-train.conllu').write_text(conllu, encoding='utf8')
    return raw


def test_pg_sets_filter_runic_borrowed_and_nested(tmp_path):
    sets = {w: (g, n) for w, g, n in bl.read_pg_sets(make_raw(tmp_path) / 'kaikki-ProtoGermanic.jsonl')}
    assert sets['*dagaz'] == ({'dags'}, {'dagr', 'Dagr'})
    assert sets['*gardaz'] == ({'gards'}, {'garðr'})        # runic, multi-word and borrowed forms removed
    assert sets['*nested'] == ({'nests'}, {'nestr'})        # found through a deeper tree
    assert '*gibaną' not in sets


def test_build_gold_applies_corpus_and_length_filters(tmp_path):
    raw = make_raw(tmp_path)
    sets = bl.read_pg_sets(raw / 'kaikki-ProtoGermanic.jsonl')
    ud_counts, _, _, rejected = bl.read_ud(raw / 'UD_Gothic-PROIEL')
    assert rejected == 1 and 'atgiban' in ud_counts and 'badlemma' not in ud_counts
    gold, names = bl.build_gold(sets, set(ud_counts), 3)
    assert set(gold) == {'dags', 'gards', 'nests'}          # af too short, wulfs not in the corpus
    assert gold['dags']['non'] == {'dagr'} and names['dagr'] is True   # capitalized spelling flags the lowercased word as a name


def test_build_is_deterministic_and_noise_has_no_known_cognate(tmp_path):
    raw = make_raw(tmp_path)
    kw = dict(pairs=2, seed=3, min_len=3, frac_lost=0.5, frac_known=0.5, spotcheck=5)
    m1 = bl.build(raw, tmp_path / 'a', **kw)
    bl.build(raw, tmp_path / 'b', **kw)
    cog_a = (tmp_path / 'a' / 'got-non.lemma.noisy.cog').read_text(encoding='utf8')
    assert cog_a == (tmp_path / 'b' / 'got-non.lemma.noisy.cog').read_text(encoding='utf8')
    lines = cog_a.strip().split('\n')
    assert lines[0] == 'got\tnon'
    rows = [l.split('\t') for l in lines[1:]]
    paired = [r for r in rows if r[0] != '_' and r[1] != '_']
    assert len(paired) == 2 and m1['counts']['noisy_pairs'] == 2
    noise_got = {r[0] for r in rows if r[1] == '_'}
    noise_non = {r[1] for r in rows if r[0] == '_'}
    assert noise_got <= {'atgiban', 'giba', 'manna', 'weis', 'fisks'}       # corpus lemmas with no cognate listed
    assert not ({'dags', 'gards', 'nests', 'wulfs'} & noise_got)
    assert noise_non <= {'hundr', 'fiskr', 'maðr', 'konungr', 'af'} and not ({'dagr', 'garðr', 'nestr', 'úlfr'} & noise_non)
    assert not ({'hestar', 'esk', 'hlutr'} & noise_non)                      # inflected forms, alt spellings, letters
    pairs_only = (tmp_path / 'a' / 'got-non.lemma.pairs_only.cog').read_text(encoding='utf8').strip().split('\n')[1:]
    assert len(pairs_only) == 3 and all('_' not in l.split('\t') for l in pairs_only)
    prov = (tmp_path / 'a' / 'got-non.lemma.provenance.tsv').read_text(encoding='utf8')
    assert prov.startswith('lang\tword\trole\tis_name\tpos\tpg_ancestors\tcorpus_tokens')
