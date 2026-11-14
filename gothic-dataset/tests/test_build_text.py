import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location('build_text', Path(__file__).resolve().parents[1] / 'scripts/build_text.py')
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)

HEADER = '# source = The Gothic Bible, Mark 1\n'


def conllu(sentences):
    """sentences: list of (sent_id, [(form, lemma, upos)])."""
    out = []
    for sent_id, tokens in sentences:
        out += [HEADER, f'# sent_id = {sent_id}\n']
        out += [f'{i}\t{f}\t{l}\t{p}\t_\t_\t0\troot\t_\t_\n' for i, (f, l, p) in enumerate(tokens, 1)]
        out.append('\n')
    return ''.join(out)


def write_raw(tmp, train, dev=(), test=()):
    ud = tmp / 'raw' / 'UD_Gothic-PROIEL'
    ud.mkdir(parents=True)
    for name, sents in zip(bt.UD_FILES, (train, dev, test)):
        (ud / name).write_text(conllu(sents), encoding='utf8')
    return ud


def write_pairs(tmp):
    path = tmp / 'pairs.cog'
    path.write_text('got\tnon\ngards\tgarðr\nqiman\tkoma|kuma\nand\t_\n_\tx\n', encoding='utf8')
    return path


def test_plain_form_lowercases_and_drops_marks():
    assert bt.plain_form('Ïesus') == 'iesus'
    assert bt.plain_form('·ib·') == 'ib'
    assert bt.plain_form('...') == ''


def test_read_pairs_ignores_rows_with_a_missing_side(tmp_path):
    assert bt.read_pairs(write_pairs(tmp_path)) == {'gards': {'garðr'}, 'qiman': {'koma', 'kuma'}}


def test_gold_comes_from_the_lemma_and_short_words_are_not_scored(tmp_path):
    ud = write_raw(tmp_path, [('1', [('garda', 'gards', 'NOUN'), ('qam', 'qiman', 'VERB'), ('jah', 'jah', 'CCONJ')]),
                              ('2', [('gards', 'gards', 'NOUN'), ('ga', 'gards', 'NOUN')])])
    records, counts = bt.build_records(ud, bt.read_pairs(write_pairs(tmp_path)), min_len=3, score='all')
    assert [r['words'] for r in records] == [['garda', 'qam', 'jah'], ['gards', 'ga']]
    assert records[0]['gold'] == [['garðr'], ['koma', 'kuma'], []]
    assert records[1]['gold'] == [['garðr'], []]  # 'ga' is shorter than 3 letters
    assert counts['scored_tokens'] == 3 and counts['scored_tokens_form_is_lemma'] == 1


def test_score_lemma_only_scores_forms_written_as_the_lemma(tmp_path):
    ud = write_raw(tmp_path, [('1', [('garda', 'gards', 'NOUN'), ('gards', 'gards', 'NOUN')])])
    records, counts = bt.build_records(ud, bt.read_pairs(write_pairs(tmp_path)), min_len=3, score='lemma')
    assert records[0]['gold'] == [[], ['garðr']]
    assert counts['scored_tokens'] == 1


def test_punctuation_and_empty_words_are_dropped_and_sentences_stay_in_order(tmp_path):
    ud = write_raw(tmp_path, [('1', [('jah', 'jah', 'CCONJ'), ('.', '.', 'PUNCT')])], dev=[('2', [('...', '...', 'X')])],
                   test=[('3', [('jah', 'jah', 'CCONJ')])])
    records, counts = bt.build_records(ud, {}, min_len=3, score='all')
    assert [r['ref'] for r in records] == ['1', '3']  # the sentence that became empty is omitted
    assert [r['words'] for r in records] == [['jah'], ['jah']]
    assert counts['punctuation_dropped'] == 1 and counts['empty_after_cleaning_dropped'] == 1


def test_written_dataset_is_read_by_the_harness_format(tmp_path):
    ud = write_raw(tmp_path, [('1', [('garda', 'gards', 'NOUN')])])
    records, _ = bt.build_records(ud, bt.read_pairs(write_pairs(tmp_path)), min_len=3, score='all')
    row = json.loads(json.dumps(records[0], ensure_ascii=False))
    assert set(row) == {'group', 'ref', 'words', 'gold'} and len(row['words']) == len(row['gold'])
