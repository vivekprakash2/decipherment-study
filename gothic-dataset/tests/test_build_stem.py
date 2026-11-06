import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
spec = importlib.util.spec_from_file_location('build_stem', Path(__file__).resolve().parents[1] / 'scripts/build_stem.py')
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)

LEMMA_COG = """got\tnon
dags\tdagr
daga\tdaga|dagi
gasts\tgestr
dagis\t_
wulfs\t_
wulfis\t_
_\thestr
_\thesti
_\tdagu
"""
PROV = ('lang\\tword\\trole\\tis_name\\tpos\\tpg_ancestors\\tcorpus_tokens\\n'
        'got\\tdags\\tpaired\\tFalse\\tNOUN\\t\\t1\\nnon\\tdagr\\tpaired\\tFalse\\tnoun\\t\\t\\n').replace('\\t', '\t').replace('\\n', '\n')


def run(tmp_path, cog=LEMMA_COG, seed=0):
    (tmp_path / 'got-non.lemma.noisy.cog').write_text(cog, encoding='utf8')
    (tmp_path / 'got-non.lemma.pairs_only.cog').write_text('got\tnon\ndags\tdagr\ndaga\tdaga\n', encoding='utf8')
    (tmp_path / 'got-non.lemma.provenance.tsv').write_text(PROV, encoding='utf8')
    return bs.build(tmp_path, seed)


def rows(path):
    return [l.split('\t') for l in path.read_text(encoding='utf8').strip().split('\n')[1:]]


def test_words_with_the_same_stem_merge_and_noise_collisions_are_dropped(tmp_path):
    m = run(tmp_path)
    r = rows(tmp_path / 'got-non.stem.noisy.cog')
    paired = {g: n for g, n in r if g != '_' and n != '_'}
    # dags and daga both stem to dag; their Old Norse stems merge (dagr, daga, dagi all give dag)
    assert paired['dag'] == 'dag' and paired['gast'] == 'gest'
    got_noise = {g for g, n in r if n == '_'}
    assert 'dag' not in got_noise                       # dagis stems to dag, which is already paired
    assert got_noise == {'wulf'}                        # wulfs and wulfis both give wulf, kept once
    non_noise = {n for g, n in r if g == '_'}
    assert 'dag' not in non_noise                       # dagu stems to dag, already a paired stem
    assert non_noise == {'hest'}                        # hestr and hesti both give hest, kept once
    stats = m['files']['noisy']
    assert stats['paired_lemma_rows'] == 3 and stats['paired_stem_rows'] == 2
    assert stats['gothic_noise_dropped_collision'] == 1 and stats['gothic_noise_dropped_repeat'] == 1
    assert stats['old_norse_noise_dropped_collision'] == 1 and stats['old_norse_noise_dropped_repeat'] == 1


def test_build_is_deterministic_and_stem_file_has_no_pair_of_equal_rows(tmp_path):
    run(tmp_path)
    a = (tmp_path / 'got-non.stem.noisy.cog').read_text(encoding='utf8')
    run(tmp_path)
    assert a == (tmp_path / 'got-non.stem.noisy.cog').read_text(encoding='utf8')
    pairs = rows(tmp_path / 'got-non.stem.pairs_only.cog')
    assert pairs == [['dag', 'dag']] and all('_' not in r for r in pairs)
    prov = (tmp_path / 'got-non.stem.provenance.tsv').read_text(encoding='utf8')
    assert 'got\tdag\tpaired\tFalse\tdaga,dagis,dags' in prov
