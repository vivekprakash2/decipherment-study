import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location('build_full_noisy', Path(__file__).resolve().parents[1] / 'scripts/build_full_noisy.py')
bfn = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bfn)

GOTHIC = {'dags': '𐌳𐌰𐌲𐍃', 'gards': '𐌲𐌰𐍂𐌳𐍃', 'wulfs': '𐍅𐌿𐌻𐍆𐍃'}


def write_inputs(tmp):
    raw, out = tmp / 'raw', tmp / 'out'
    (raw / 'UD_Gothic-PROIEL').mkdir(parents=True)
    out.mkdir()
    pg = [{'word': '*dagaz', 'descendants': [{'lang_code': 'got', 'word': GOTHIC['dags']}, {'lang_code': 'non', 'word': 'dagr'}]},
          {'word': '*gardaz', 'descendants': [{'lang_code': 'got', 'word': GOTHIC['gards']}, {'lang_code': 'non', 'word': 'garðr'}]},
          {'word': '*wulfaz', 'descendants': [{'lang_code': 'got', 'word': GOTHIC['wulfs']}, {'lang_code': 'non', 'word': 'úlfr'}]}]
    (raw / 'kaikki-ProtoGermanic.jsonl').write_text('\n'.join(json.dumps(e, ensure_ascii=False) for e in pg) + '\n', encoding='utf8')
    words = ('dags', 'gards', 'wulfs', 'mats', 'boka', 'fisks', 'hlaifs', 'saiws', 'razn')
    conllu = '\n'.join(f'1\t{w}\t{w}\tNOUN\t_\t_\t0\troot\t_\t_' for w in words) + '\n'
    (raw / 'UD_Gothic-PROIEL' / 'got.conllu').write_text(conllu, encoding='utf8')
    (out / 'got-non.lemma.pairs_only.cog').write_text('got\tnon\ndags\tdagr\ngards\tgarðr\nwulfs\túlfr\n', encoding='utf8')
    (out / 'got-non.lemma.noisy.cog').write_text('got\tnon\ndags\tdagr\nmats\t_\n_\tsteinn\n_\thundr\n', encoding='utf8')
    return raw, out


def rows(path):
    return [tuple(l.split('\t')) for l in Path(path).read_text(encoding='utf8').splitlines()[1:]]


def test_full_file_holds_every_row_of_the_small_file_and_adds_only_gothic_noise(tmp_path):
    raw, out = write_inputs(tmp_path)
    counts = bfn.build(raw, out, seed=0, min_len=3, frac_lost=0.5)
    full = rows(out / 'got-non.lemma.full_noisy.cog')
    small = rows(out / 'got-non.lemma.noisy.cog')
    assert set(small) <= set(full) and len(set(full)) == len(full)
    pairs = {g: n for g, n in full if g != '_' and n != '_'}
    assert pairs == {'dags': 'dagr', 'gards': 'garðr', 'wulfs': 'úlfr'}
    assert counts['gothic_noise_full'] == 3 and counts['gothic_paired_share_full'] == 0.5   # 3 pairs / 0.5 = 6 Gothic words
    extra = {g for g, n in full if g != '_' and n == '_'} - {'mats'}
    assert extra <= {'boka', 'fisks', 'hlaifs', 'saiws', 'razn'} and len(extra) == 2   # unlinked UD lemmas only
    assert sorted(n for g, n in full if g == '_') == ['hundr', 'steinn']               # Old Norse noise is the small file's


def test_small_pairs_only_file_is_the_pairs_of_the_small_file(tmp_path):
    raw, out = write_inputs(tmp_path)
    bfn.build(raw, out, seed=0, min_len=3, frac_lost=0.5)
    assert rows(out / 'got-non.lemma.small_pairs_only.cog') == [('dags', 'dagr')]


def test_mismatched_cognates_are_rejected(tmp_path):
    raw, out = write_inputs(tmp_path)
    (out / 'got-non.lemma.noisy.cog').write_text('got\tnon\ndags\tother\n', encoding='utf8')
    try:
        bfn.build(raw, out, seed=0, min_len=3, frac_lost=0.5)
    except ValueError as e:
        assert 'dags' in str(e)
    else:
        raise AssertionError('expected a ValueError')
