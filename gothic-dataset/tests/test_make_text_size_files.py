import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location('make_text_size_files', Path(__file__).resolve().parents[1] / 'scripts/make_text_size_files.py')
mt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mt)


def test_writes_every_version_level_and_seed_with_the_same_sentences_for_both_versions(tmp_path):
    ud = tmp_path / 'raw' / 'UD_Gothic-PROIEL'
    ud.mkdir(parents=True)
    lemmas = [f'w{chr(97 + i)}{chr(97 + j)}' for i in range(5) for j in range(6)]
    # one sentence per lemma; build_text.read_sentences reads the three standard file names
    sentence = lambda l: f'# sent_id = {l}\n1\t{l}\t{l}\tNOUN\t_\t_\t0\troot\t_\t_\n\n'
    (ud / 'got_proiel-ud-train.conllu').write_text(''.join(sentence(l) for l in lemmas), encoding='utf8')
    for name in ('dev', 'test'):
        (ud / f'got_proiel-ud-{name}.conllu').write_text('', encoding='utf8')
    out = tmp_path / 'out'
    out.mkdir()
    pairs = ''.join(f'{l}\tk{l}\n' for l in lemmas[:10])
    (out / 'got-non.lemma.noisy.cog').write_text('got\tnon\n' + pairs + f'{lemmas[20]}\t_\n_\tnoise\n', encoding='utf8')
    (out / 'got-non.lemma.small_pairs_only.cog').write_text('got\tnon\n' + pairs, encoding='utf8')
    mt.main(['--raw', str(tmp_path / 'raw'), '--out', str(out)])
    files = sorted((out / 'size_text').glob('*.cog'))
    assert len(files) == len(mt.VERSIONS) * len(mt.LEVELS) * len(mt.SEEDS)
    noisy = (out / 'size_text' / 'noisy_0.5_seed1.cog').read_text(encoding='utf8').splitlines()
    noiseless = (out / 'size_text' / 'noiseless_0.5_seed1.cog').read_text(encoding='utf8').splitlines()
    pairs_of = lambda lines: {l for l in lines[1:] if not l.startswith('_\t') and not l.endswith('\t_')}
    assert noisy[0] == 'got\tnon' and pairs_of(noisy) == pairs_of(noiseless) and 0 < len(pairs_of(noisy)) < 10
    assert (out / 'size_text' / 'summary.tsv').read_text(encoding='utf8').count('\n') == 41
