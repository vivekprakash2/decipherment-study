import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from harness import evaluate_text, text, text_baselines  # noqa: E402
from harness.cli import main as cli_main  # noqa: E402


def make_dataset():
    lines = [
        text.TextLine('A', '1', ['ab', 'cde', 'f'], [frozenset({'ab'}), frozenset({'cde', 'cdx'}), frozenset()]),
        text.TextLine('A', '2', ['gh', 'ij'], [frozenset(), frozenset({'ij'})]),
        text.TextLine('B', '1', ['kl', 'mn', 'op'], [frozenset({'kl'}), frozenset(), frozenset({'op'})]),
    ]
    return text.TextDataset('lost', 'known', lines, ['ab', 'cde', 'cdx', 'ij', 'kl', 'op', 'zz'])


def chunks_of(ratio, join, seed=0):
    return text.segment(make_dataset(), ratio, join, seed)


def test_ratio_one_keeps_every_word_apart_and_ratio_zero_joins_each_line():
    chunks, tokens, stats = chunks_of(1.0, False)
    assert chunks == ['ab', 'cde', 'f', 'gh', 'ij', 'kl', 'mn', 'op'] and stats['realized_ratio'] == 1.0
    chunks, tokens, stats = chunks_of(0.0, False)
    assert chunks == ['abcdef', 'ghij', 'klmnop']           # line breaks stay, spaces are gone
    assert stats['boundaries'] == 5 and stats['boundaries_kept'] == 0


def test_joining_lines_at_ratio_zero_makes_one_chunk_per_group_and_never_crosses_groups():
    chunks, tokens, stats = chunks_of(0.0, True)
    assert chunks == ['abcdefghij', 'klmnop']
    chunks, _, _ = chunks_of(1.0, True)
    assert chunks == ['ab', 'cde', 'f', 'gh', 'ij', 'kl', 'mn', 'op']   # at ratio 1 nothing is removed even with joining


def test_token_offsets_point_at_the_word_and_gold_is_unchanged():
    for ratio in (0.0, 0.5, 1.0):
        chunks, tokens, _ = chunks_of(ratio, True, seed=3)
        assert [t.form for t in tokens] == ['ab', 'cde', 'ij', 'kl', 'op']
        assert all(chunks[t.chunk][t.start:t.end] == t.form for t in tokens)
        assert {t.form: t.gold for t in tokens}['cde'] == frozenset({'cde', 'cdx'})


def test_segmentation_is_deterministic_and_changes_with_the_seed():
    a = chunks_of(0.5, True, seed=1)[0]
    assert a == chunks_of(0.5, True, seed=1)[0]
    assert any(chunks_of(0.5, True, seed=s)[0] != a for s in range(2, 12))


def test_scorer_follows_the_prefix_rule(tmp_path):
    ds = make_dataset()
    chunks, tokens, stats = text.segment(ds, 0.0, False, 0)          # chunks: abcdef, ghij, klmnop
    run = text.write_text_run(ds, chunks, tokens, stats, tmp_path / 'run')
    by_form = {t.form: t for t in text.read_tokens(run)}
    cde, ij = by_form['cde'], by_form['ij']
    lines = [
        f'{cde.chunk}\t{cde.start}\t{cde.end}\tcdx\t0.9',        # right word, full span: hit at rank 2 below
        f'{cde.chunk}\t{cde.start}\t{cde.end}\tzz\t1.0',         # wrong word with the best score: rank 1
        f'{ij.chunk}\t{ij.start}\t{ij.end + 1}\tij\t1.0',        # span runs past the word: not a prefix, a miss
    ]
    pred = tmp_path / 'p.tsv'
    pred.write_text('\n'.join(lines) + '\n')
    res = evaluate_text.evaluate_text(run, pred)
    assert res['n_scored'] == 5 and res['A@1'] == 0.0 and abs(res['A@10'] - 1 / 5) < 1e-9 and abs(res['MRR'] - 0.5 / 5) < 1e-9
    short = ij.chunk, ij.start, ij.start + 1                         # a one-letter prefix of ij with the right word also counts
    pred.write_text(f'{short[0]}\t{short[1]}\t{short[2]}\tij\t1.0\n')
    assert evaluate_text.evaluate_text(run, pred)['A@1'] == 1 / 5


def test_reference_matcher_finds_words_in_segmented_text_and_cli_roundtrip(tmp_path):
    ds = make_dataset()
    lines = [{'group': l.group, 'ref': l.ref, 'words': l.words, 'gold': [sorted(g) for g in l.gold]} for l in ds.lines]
    (tmp_path / 't.jsonl').write_text('\n'.join(json.dumps(l) for l in lines) + '\n')
    (tmp_path / 'k.txt').write_text('\n'.join(ds.known_vocab) + '\n')
    run, pred = tmp_path / 'run', tmp_path / 'p.tsv'
    cli_main(['corrupt-text', '--text', str(tmp_path / 't.jsonl'), '--known-vocab', str(tmp_path / 'k.txt'), '--ratio', '1', '--seed', '0', '--out', str(run)])
    cli_main(['baseline-text', '--run-dir', str(run), '--pred-out', str(pred)])
    res = evaluate_text.evaluate_text(run, pred)
    assert res['n_scored'] == 5 and res['A@1'] == 1.0                # fully segmented, exact words: the matcher finds every one
    assert text_baselines.nearest('cdx', ds.known_vocab, 2)[0] == (0, 'cdx')
