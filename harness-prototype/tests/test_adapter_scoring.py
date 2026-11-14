"""rank_on_pool against stand-ins for NeuroDecipher's modules, so the plumbing is checked without the NeuroDecipher
environment: chunking, the replaced known vocabulary, and the mapping from rows back to words. Whether the real model's
scores are sensible is checked by a run on the cluster (docs/RUNNING.md)."""
import sys
import types
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pytest

torch = pytest.importorskip('torch')
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'adapters'))


class Map(dict):
    __getattr__ = dict.__getitem__


@dataclass(frozen=True)
class Word:
    lang: str
    form: str
    idx: int

    @property
    def char_seq(self):
        return list(self.form)

    @property
    def id_seq(self):
        return [ord(c) for c in self.form]


class Vocab:
    def __init__(self, wordlist, lang):
        self.words = [Word(lang, w, i) for i, w in enumerate(wordlist)]


class Scores:
    def __init__(self, tensor, rows, cols):
        self.tensor, self.row_words, self.col_words = tensor, rows, cols


class ReversalModel:
    """Scores a known word 1 when it is the lost word reversed, and otherwise by how many letters they share."""
    trie = None

    def eval(self):
        pass

    def __call__(self, batch, mode):
        assert mode == 'mle'
        rows, cols = list(batch.lost.words), list(batch.known.words)
        t = torch.tensor([[1.0 if c.form == r.form[::-1] else len(set(c.form) & set(r.form)) / 10 for c in cols] for r in rows])
        return Map(valid_log_probs=Scores(t, rows, cols))


@pytest.fixture
def fake_nd(monkeypatch):
    def collate_fn(batch):
        order = sorted(range(len(batch)), key=lambda i: -len(batch[i]['form']))  # NeuroDecipher sorts by length.
        return Map(words=np.asarray([batch[i]['word'] for i in order], dtype=object), lang=batch[0]['lang'])

    vocab = types.ModuleType('nd.dataset.vocab')
    vocab._VOCABS, vocab._Vocab, vocab.Word = {}, Vocab, Word
    vocab.get_words = lambda lang: vocab._VOCABS[lang].words
    loader = types.ModuleType('nd.dataset.data_loader')
    loader.collate_fn = collate_fn
    trie = types.ModuleType('nd.model.trie')
    trie.Trie = lambda lang: ('trie', lang)
    dataset_pkg = types.ModuleType('nd.dataset')
    dataset_pkg.vocab = vocab
    mods = {'dev_misc': types.SimpleNamespace(Map=Map), 'nd': types.ModuleType('nd'), 'nd.dataset': dataset_pkg,
            'nd.dataset.vocab': vocab, 'nd.dataset.data_loader': loader, 'nd.model': types.ModuleType('nd.model'),
            'nd.model.trie': trie}
    for name, mod in mods.items():
        monkeypatch.setitem(sys.modules, name, mod)
    return vocab


def test_ranks_the_whole_pool_for_every_form_across_chunks(fake_nd):
    import neurodecipher as nd
    model = ReversalModel()
    forms = ['abc', 'xy', 'hello']
    pool = ['cba', 'yx', 'olleh', 'zzz', 'q']
    ranked = nd.rank_on_pool(model, forms, pool, top=3, chunk=2)
    assert set(ranked) == set(forms)
    assert [ranked[f][0] for f in forms] == ['cba', 'yx', 'olleh']
    assert all(len(r) == 3 for r in ranked.values())
    assert model.trie == ('trie', nd.KNOWN)  # The trie was rebuilt over the new pool.


def test_pool_smaller_than_top_returns_the_whole_pool(fake_nd):
    import neurodecipher as nd
    ranked = nd.rank_on_pool(ReversalModel(), ['ab'], ['ba', 'zz'], top=10, chunk=5)
    assert ranked['ab'] == ['ba', 'zz']


def test_stale_vocabulary_is_an_error(fake_nd):
    import neurodecipher as nd

    class Stale(Vocab):
        def __init__(self, wordlist, lang):
            super().__init__(['old'], lang)
    fake_nd._Vocab = Stale
    with pytest.raises(RuntimeError):
        nd.rank_on_pool(ReversalModel(), ['ab'], ['ba'], top=1)
