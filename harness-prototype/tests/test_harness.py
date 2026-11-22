import math
import random
from pathlib import Path

import pytest

from harness import baselines, corruption as C
from harness.dataset import read_cog
from harness.evaluate import chance_floor, evaluate, rank_of_first_hit
from harness.rundir import write_run

REAL = Path(__file__).resolve().parents[1] / 'data/raw/ugaritic_hebrew/uga-heb.small.no_spe.cog'

TOY = """lost\tknown
abcd\txbcd
efgh\tefgx|zzzz
ijk\t_
_\tqqq
abcd\tyyyy
mnop\tmnop
"""


@pytest.fixture
def toy(tmp_path):
    p = tmp_path / 'toy.cog'
    p.write_text(TOY, encoding='utf8')
    return read_cog(p, 'lost', 'known')


def test_read_unions_gold_for_repeated_lost_word(toy):
    by = {it.original: it for it in toy.items}
    assert by['abcd'].gold == {'xbcd', 'yyyy'}
    assert by['ijk'].gold == frozenset()
    assert 'qqq' in toy.known_vocab


def test_corruption_is_deterministic_and_does_not_mutate(toy):
    before = [it.form for it in toy.items]
    a, _ = C.damage(toy, 0.5, 'uniform', False, seed=3)
    b, _ = C.damage(toy, 0.5, 'uniform', False, seed=3)
    c, _ = C.damage(toy, 0.5, 'uniform', False, seed=4)
    assert [it.form for it in a.items] == [it.form for it in b.items]
    assert [it.form for it in toy.items] == before
    assert [it.form for it in a.items] != [it.form for it in c.items] or len(a.items) != len(c.items)


@pytest.mark.parametrize('pattern', ['uniform', 'contiguous', 'edge'])
def test_damage_realized_rate_tracks_requested(pattern):
    rng = random.Random(0)
    words = [''.join(rng.choice('abcdefgh') for _ in range(rng.randint(3, 9))) for _ in range(4000)]
    from harness.dataset import Dataset, Item
    ds = Dataset('l', 'k', [Item(i, w, w, frozenset({'x'})) for i, w in enumerate(words)], ['x'])
    for rate in (0.1, 0.3, 0.5):
        _, st = C.damage(ds, rate, pattern, True, seed=1)
        assert abs(st['realized_rate'] - rate) < 0.02


def test_damage_marked_keeps_length_unmarked_shrinks(toy):
    marked, _ = C.damage(toy, 0.5, 'contiguous', True, seed=0)
    unmarked, _ = C.damage(toy, 0.5, 'contiguous', False, seed=0)
    assert all(len(it.form) == len(it.original) for it in marked.items)
    assert all(len(it.form) <= len(it.original) for it in unmarked.items)
    assert any(len(it.form) < len(it.original) for it in unmarked.items)
    assert all(C.LACUNA in it.form for it in marked.items if it.form != it.original)


def test_contiguous_damage_is_one_span_and_edge_touches_an_edge():
    from harness.dataset import Dataset, Item
    ds = Dataset('l', 'k', [Item(i, 'abcdefghij', 'abcdefghij', frozenset({'x'})) for i in range(200)], ['x'])
    out, _ = C.damage(ds, 0.3, 'contiguous', True, seed=0)
    for it in out.items:
        idx = [i for i, ch in enumerate(it.form) if ch == C.LACUNA]
        assert idx == list(range(idx[0], idx[0] + len(idx)))
    out, _ = C.damage(ds, 0.3, 'edge', True, seed=0)
    for it in out.items:
        idx = [i for i, ch in enumerate(it.form) if ch == C.LACUNA]
        assert idx[0] == 0 or idx[-1] == len(it.form) - 1


def test_total_unmarked_damage_drops_words_and_keeps_gold(toy):
    out, st = C.damage(toy, 1.0, 'uniform', False, seed=0)
    assert out.items == []
    assert st['scored_before'] == len(toy.scored) and st['scored_after'] == 0


def test_sign_values_bijective_preserves_structure(toy):
    out, st = C.sign_values(toy, 'bijective', 1.0, seed=0)
    assert st['inventory_after'] == st['inventory_before'] and st['collisions'] == 0
    for a, b in zip(toy.items, out.items):
        assert len(a.original) == len(b.form) and all(ord(ch) >= C.PUA_START for ch in b.form)
        assert (len(set(a.original)) == len(set(b.form)))


def test_sign_values_many_to_one_shrinks_inventory():
    from harness.dataset import Dataset, Item
    words = ['abcdefghij', 'jihgfedcba']
    ds = Dataset('l', 'k', [Item(i, w, w, frozenset({'x'})) for i, w in enumerate(words)], ['x'])
    out, st = C.sign_values(ds, 'many_to_one', 0.6, seed=0)
    assert st['inventory_after'] == 10 - 3  # 6 signs merged pairwise into 3.
    assert all(len(it.form) == 10 for it in out.items)


def test_sign_values_one_to_many_grows_inventory():
    from harness.dataset import Dataset, Item
    ds = Dataset('l', 'k', [Item(i, 'abcdefghij' * 20, 'abcdefghij' * 20, frozenset({'x'})) for i in range(5)], ['x'])
    _, st = C.sign_values(ds, 'one_to_many', 0.5, seed=0)
    assert st['inventory_after'] == 15


def test_axes_compose_and_lacuna_survives_relabel(toy):
    d, _ = C.damage(toy, 0.4, 'uniform', True, seed=0)
    out, _ = C.sign_values(d, 'bijective', 1.0, seed=0)
    for a, b in zip(d.items, out.items):
        assert [ch == C.LACUNA for ch in a.form] == [ch == C.LACUNA for ch in b.form]


def test_size_keeps_fraction(toy):
    out, st = C.size(toy, 0.5, seed=0)
    assert len(out.items) == round(0.5 * len(toy.items))


def test_rank_of_first_hit_ignores_repeats():
    assert rank_of_first_hit(['a', 'a', 'b', 'c'], {'c'}) == 3
    assert rank_of_first_hit(['a'], {'z'}) is None


def test_chance_floor_matches_simulation():
    n, g = 50, 3
    f = chance_floor(n, [g], 10)
    rng, trials = random.Random(0), 40000
    a1 = a10 = mrr = 0
    for _ in range(trials):
        perm = rng.sample(range(n), n)
        r = next(i + 1 for i, x in enumerate(perm) if x < g)
        a1 += r <= 1
        a10 += r <= 10
        mrr += (1 / r) if r <= 10 else 0
    assert abs(f['A@1'] - a1 / trials) < 0.01
    assert abs(f['A@10'] - a10 / trials) < 0.01
    assert abs(f['MRR'] - mrr / trials) < 0.01
    assert math.isclose(f['A@1'], g / n)


def _run(tmp_path, ds_orig, ds):
    return write_run(ds, ds_orig, [], tmp_path / 'run')


def test_oracle_scores_one_and_dropped_count_as_misses(toy, tmp_path):
    out, _ = C.damage(toy, 0.4, 'uniform', False, seed=1)
    run = _run(tmp_path, toy, out)
    pred = tmp_path / 'oracle.tsv'
    with pred.open('w') as f:
        for it in out.items:
            if it.gold:
                f.write(f'{it.id}\t' + '\t'.join(sorted(it.gold)) + '\n')
    res = evaluate(run, pred, 'id', 'all')
    n_surviving = len([it for it in out.items if it.gold])
    assert res['A@10'] == pytest.approx(n_surviving / len(toy.scored))
    assert evaluate(run, pred, 'id', 'surviving')['A@1'] == 1.0


def test_string_keyed_predictions_expand_over_collisions(tmp_path):
    from harness.dataset import Dataset, Item
    items = [Item(0, 'ab', 'X', frozenset({'g0'})), Item(1, 'cd', 'X', frozenset({'g1'}))]
    ds = Dataset('l', 'k', items, ['g0', 'g1', 'z'])
    run = write_run(ds, ds, [], tmp_path / 'run')
    pred = tmp_path / 'p.tsv'
    pred.write_text('X\tg0\tg1\n')
    res = evaluate(run, pred, 'form')
    assert res['A@1'] == 0.5 and res['A@10'] == 1.0


def test_written_cog_reads_back_with_corrupted_lost_side(toy, tmp_path):
    out, _ = C.damage(toy, 0.3, 'uniform', True, seed=0)
    run = write_run(out, toy, [], tmp_path / 'run')
    back = read_cog(run / 'corrupted.cog', 'lost', 'known')
    assert {it.form for it in back.items} == {it.form for it in out.items}
    assert set(back.known_vocab) == set(toy.known_vocab)


@pytest.mark.skipif(not REAL.exists(), reason='run scripts/fetch_third_party.sh and scripts/prepare_data.sh first')
def test_real_data_random_baseline_hits_the_floor_and_edit_beats_it(tmp_path):
    orig = read_cog(REAL, 'uga-no_spe', 'heb-no_spe')
    run = write_run(orig, orig, [], tmp_path / 'clean')
    baselines.run(run, 'random', tmp_path / 'rand.tsv', seed=0)
    r = evaluate(run, tmp_path / 'rand.tsv')
    assert abs(r['A@10'] - r['floor']['A@10']) < 0.01
    baselines.run(run, 'edit', tmp_path / 'edit.tsv')
    e = evaluate(run, tmp_path / 'edit.tsv')
    assert e['A@10'] > 10 * r['floor']['A@10']


def test_subsampled_out_items_are_not_misses_but_damage_erased_items_are(toy, tmp_path):
    sub, _ = C.size(toy, 0.5, seed=0)
    both, _ = C.damage(sub, 1.0, 'uniform', False, seed=0)
    run = write_run(sub, toy, [], tmp_path / 'sub')
    pred = tmp_path / 'oracle.tsv'
    pred.write_text(''.join(f'{it.id}\t' + '\t'.join(sorted(it.gold)) + '\n' for it in sub.items if it.gold))
    assert evaluate(run, pred)['A@1'] == 1.0  # Items cut by size are not in the denominator.
    run2 = write_run(both, toy, [], tmp_path / 'both')
    empty = tmp_path / 'empty.tsv'
    empty.write_text('')
    r = evaluate(run2, empty)
    assert r['n_scored'] == len(sub.scored) and r['n_dropped'] == len(sub.scored)  # Erased items stay in.


def test_levenshtein_counts_a_substitution_as_one():
    from harness.baselines import levenshtein, levenshtein_py
    for f in (levenshtein, levenshtein_py):
        assert f('abc', 'aec') == 1 and f('ac', '░') == 2 and f('þiuda', 'þjóð') == 4 and f('', 'ab') == 2


def test_fast_and_plain_levenshtein_agree():
    pytest.importorskip('rapidfuzz')
    from harness.baselines import levenshtein, levenshtein_py
    rng = random.Random(1)
    for _ in range(300):
        a = ''.join(rng.choice('abcþ░') for _ in range(rng.randint(0, 8)))
        b = ''.join(rng.choice('abcþ░') for _ in range(rng.randint(0, 8)))
        assert levenshtein(a, b) == levenshtein_py(a, b)


def test_fast_and_plain_edit_rankings_agree():
    pytest.importorskip('rapidfuzz')
    from harness import baselines
    rng = random.Random(2)
    pool = sorted({''.join(rng.choice('abcþ░') for _ in range(rng.randint(1, 6))) for _ in range(400)})
    for _ in range(50):
        form = ''.join(rng.choice('abcþ░') for _ in range(rng.randint(1, 6)))
        plain = [w for _, _, w in sorted((baselines.levenshtein_py(form, w), abs(len(w) - len(form)), w) for w in pool)[:10]]
        assert baselines.rank_by_edit(form, pool) == plain
    assert baselines.rank_by_edit('ab', ['ab', 'b'], top=10) == ['ab', 'b'] and baselines.rank_by_edit('ab', []) == []
