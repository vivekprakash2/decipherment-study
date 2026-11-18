import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location('count_gold_flags', Path(__file__).resolve().parents[1] / 'scripts/count_gold_flags.py')
cg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cg)

RESHAPED = 'reshaped by analogy or addition of morphemes'


def _node(code, word, descendants=None, **kw):
    node = {'lang_code': code, 'word': word, **kw}
    if descendants:
        node['descendants'] = descendants
    return node


def write_raw(tmp):
    raw = tmp / 'raw'
    (raw / 'UD_Gothic-PROIEL').mkdir(parents=True)
    pg = [
        # clean: plain Gothic and Old Norse
        {'word': 'dagaz', 'descendants': [_node('non', 'dagr'), _node('got', '𐌳𐌰𐌲𐍃')]},
        # extra: one uncertain answer beside a clean one (like gaman -> man)
        {'word': 'gamaną', 'descendants': [_node('non', 'gaman'), _node('non', 'man', raw_tags=['inherited', 'uncertain']),
                                            _node('got', '𐌲𐌰𐌼𐌰𐌽')]},
        # only: the one answer is nested under a prefix of its own language, tagged reshaped (like afar -> aurfalr)
        {'word': 'aferą', 'descendants': [_node('non', 'aur-', [_node('non', 'aurfalr', raw_tags=[RESHAPED])]),
                                           _node('got', '𐌰𐍆𐌰𐍂')]},
        # gothic_only: the Gothic word is nested under an unattested Gothic form (like anaqal under *qal), untagged
        {'word': 'kwalō', 'descendants': [_node('non', 'kvǫl'), _node('got', '*𐌵𐌰𐌻', [_node('got', '𐌰𐌽𐌰𐌵𐌰𐌻')])]},
        # a form clean in one tree and flagged in another counts as clean; two trees are recorded
        {'word': 'ferhuz', 'descendants': [_node('non', 'fjǫrr', raw_tags=['uncertain']), _node('got', '𐍆𐌰𐌹𐍂𐍈𐌿𐍃')]},
        {'word': 'ferhwą', 'descendants': [_node('non', 'fjǫrr'), _node('got', '𐍆𐌰𐌹𐍂𐍈𐌿𐍃')]},
        # borrowed Old Norse forms are dropped as in the build
        {'word': 'landą', 'descendants': [_node('non', 'land'), _node('non', 'lendr', raw_tags=['borrowed']), _node('got', '𐌻𐌰𐌽𐌳')]},
    ]
    (raw / 'kaikki-ProtoGermanic.jsonl').write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in pg) + '\n', encoding='utf8')
    lemmas = ('dags', 'gaman', 'afar', 'anaqal', 'fairƕus', 'land')
    conllu = '\n'.join(f'1\t{w}\t{w}\tNOUN\t_\t_\t0\troot\t_\t_' for w in lemmas) + '\n'
    (raw / 'UD_Gothic-PROIEL' / 'got.conllu').write_text(conllu, encoding='utf8')
    return raw


def gold_for(tmp):
    raw = write_raw(tmp)
    ud, _, _, _ = cg.bl.read_ud(raw / 'UD_Gothic-PROIEL')
    return cg.flagged_gold(cg.read_flagged_sets(raw / 'kaikki-ProtoGermanic.jsonl'), set(ud), 3)


def test_classes(tmp_path):
    gold = gold_for(tmp_path)
    assert {g: cg.classify(e) for g, e in gold.items()} == {
        'dags': 'clean', 'gaman': 'extra', 'afar': 'only', 'anaqal': 'gothic_only', 'fairƕus': 'clean', 'land': 'clean'}
    assert gold['gaman']['answers']['man'] == {'uncertain'}
    assert gold['afar']['answers']['aurfalr'] == {'derived'}
    assert gold['anaqal']['gothic_flags'] == {'derived'}


def test_same_answers_as_the_build(tmp_path):
    """The flagged gold must keep exactly the answers build_lemma.build_gold gives, or the counts describe a different file."""
    gold = gold_for(tmp_path)
    raw = tmp_path / 'raw'
    ud, _, _, _ = cg.bl.read_ud(raw / 'UD_Gothic-PROIEL')
    plain, _ = cg.bl.build_gold(cg.bl.read_pg_sets(raw / 'kaikki-ProtoGermanic.jsonl'), set(ud), 3)
    assert {g: set(e['answers']) for g, e in gold.items()} == {g: e['non'] for g, e in plain.items()}
    assert gold['fairƕus']['trees'] == ['ferhuz', 'ferhwą']
    assert 'lendr' not in gold['land']['answers']


def test_report_compares_with_hand_verdicts(tmp_path):
    gold = gold_for(tmp_path)
    scored = {g: set(e['answers']) for g, e in gold.items()}
    text, rows = cg.report(gold, scored, {'gaman': ('n', 'vivek'), 'dags': ('y', 'vivek')})
    assert 'answers identical to the scored file: 6' in text
    assert 'Hand n rows flagged by the extract: 1 of 1.' in text
    assert rows[0][0] == 'gothic' and len(rows) == 7
