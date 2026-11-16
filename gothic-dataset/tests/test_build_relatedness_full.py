import importlib.util
import json
from itertools import product
from pathlib import Path

spec = importlib.util.spec_from_file_location('build_relatedness_full', Path(__file__).resolve().parents[1] / 'scripts/build_relatedness_full.py')
brf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brf)
bl = brf.bl

TO_SCRIPT = {plain: script for script, plain in bl.GOTHIC_LETTERS.items()}
GOTHIC = ['ga' + x + y for x, y in product('bdgk', 'aeil')]           # 16 Gothic words
alpha = lambda i: ''.join(chr(97 + int(d)) for d in str(i))             # 12 -> 'bc': names without digits


def entry(word):
    return {'word': word, 'pos': 'noun', 'senses': [{}]}


def write_inputs(tmp):
    raw, finnish, out = tmp / 'raw', tmp / 'finnish', tmp / 'out'
    (raw / 'UD_Gothic-PROIEL').mkdir(parents=True)
    (finnish / 'UD_Finnish-TDT').mkdir(parents=True)
    (finnish / 'loans').mkdir()
    out.mkdir()
    pg = [{'word': f'*w{alpha(i)}', 'pos': 'noun', 'senses': [{}], 'descendants': [
        {'lang_code': 'got', 'word': ''.join(TO_SCRIPT[c] for c in g)}, {'lang_code': 'non', 'word': f'non{alpha(i)}'},
        {'lang_code': 'ang', 'word': f'ang{alpha(i)}'}]} for i, g in enumerate(GOTHIC)]
    pg += [entry(f'*pgnoise{alpha(i)}') for i in range(60)]
    (raw / 'kaikki-ProtoGermanic.jsonl').write_text('\n'.join(json.dumps(e) for e in pg) + '\n', encoding='utf8')
    for name, prefix in (('kaikki-OldNorse.jsonl', 'non'), ('kaikki-OldEnglish.jsonl', 'ang')):
        words = [entry(f'{prefix}{alpha(i)}') for i in range(len(GOTHIC))] + [entry(f'{prefix}noise{alpha(i)}') for i in range(60)]
        (raw / name).write_text('\n'.join(json.dumps(e) for e in words) + '\n', encoding='utf8')
    noise_gothic = [f'xx{alpha(i)}' for i in range(60)]
    tokens = GOTHIC + noise_gothic
    (raw / 'UD_Gothic-PROIEL' / 'got.conllu').write_text(
        '\n'.join(f'1\t{w}\t{w}\tNOUN\t_\t_\t0\troot\t_\t_' for w in tokens) + '\n', encoding='utf8')
    fin = [f'fi{alpha(i)}' for i in range(60)]
    (finnish / 'UD_Finnish-TDT' / 'f.conllu').write_text(
        '\n'.join(f'1\t{w}\t{w}\tNOUN\t_\t_\t0\troot\t_\t_' for w in fin) + '\n', encoding='utf8')
    for code in ('pgmc', 'non', 'ang'):
        header = f'got\t{code}'
        rows = [f'{g}\t' + (f'*w{alpha(i)}'.lstrip('*') if code == 'pgmc' else f'{code}{alpha(i)}') for i, g in enumerate(GOTHIC)]
        (out / f'got-{code}.common.single.pairs_only.cog').write_text('\n'.join([header] + rows) + '\n', encoding='utf8')
    return raw, finnish, out


def rows(path):
    return [tuple(l.split('\t')) for l in Path(path).read_text(encoding='utf8').splitlines()[1:]]


def test_equal_pools_nested_files_and_the_gothic_side(tmp_path, monkeypatch):
    monkeypatch.setattr(brf, 'SMALL_PAIRS', 4)
    raw, finnish, out = write_inputs(tmp_path)
    counts = brf.build(raw, out / 'relatedness', out, finnish, seed=0, min_len=3, frac_lost=0.4, seeds_fin=[1, 2])
    rel = out / 'relatedness'
    pools = {}
    gothic_sides = {}
    for code, suffix in (('pgmc', ''), ('non', ''), ('ang', ''), ('fin', '.seed1'), ('fin', '.seed2')):
        full = rows(rel / f'got-{code}.rel.full_noisy{suffix}.cog')
        small = rows(rel / f'got-{code}.rel.noisy{suffix}.cog')
        pairs_only = rows(rel / f'got-{code}.rel.small_pairs_only{suffix}.cog')
        assert set(small) <= set(full) and set(pairs_only) <= set(small)
        assert len(pairs_only) == 4 and len([r for r in full if '_' not in r]) == 16
        known = lambda rs: {k for g, k in rs if k != '_'}
        pools[(code, suffix)] = (len(known(full)), len(known(small)))
        gothic_sides[(code, suffix)] = ({g for g, k in full if g != '_'}, {g for g, k in small if g != '_'})
    assert len(set(pools.values())) == 1                                                  # the same pool sizes for every language
    assert len({tuple(tuple(sorted(x)) for x in v) for v in gothic_sides.values()}) == 1              # the same Gothic words in every language
    assert counts['gothic_noise_small'] == 6 and counts['gothic_noise_full'] == 24       # 4 / 0.4 = 10 and 16 / 0.4 = 40 Gothic words in all


def test_finnish_pairings_differ_by_seed_and_cover_the_same_words(tmp_path, monkeypatch):
    monkeypatch.setattr(brf, 'SMALL_PAIRS', 4)
    raw, finnish, out = write_inputs(tmp_path)
    brf.build(raw, out / 'relatedness', out, finnish, seed=0, min_len=3, frac_lost=0.4, seeds_fin=[1, 2])
    rel = out / 'relatedness'
    pairing = lambda s: dict(r for r in rows(rel / f'got-fin.rel.full_noisy.seed{s}.cog') if '_' not in r)
    assert pairing(1) != pairing(2) and set(pairing(1)) == set(pairing(2)) == set(GOTHIC)
    assert set(pairing(1).values()) == set(pairing(2).values()) and len(set(pairing(1).values())) == 16
