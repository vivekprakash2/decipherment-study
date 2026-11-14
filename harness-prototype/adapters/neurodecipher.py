"""Run NeuroDecipher (Luo et al. 2019) on a harness run directory and write ranked predictions.

Run it with the project environment (see docs/PACE.md), from the repo root:

    python adapters/neurodecipher.py --run-dir runs/d30 --pred-out runs/d30/nd_preds.tsv --gpu 0
    python -m harness.cli evaluate --run-dir runs/d30 --pred runs/d30/nd_preds.tsv

What it does
  1. Copies `corrupted.cog` with neutral language names, so NeuroDecipher's hard-coded charsets
     (`uga-no_spe`, `heb-no_spe`, ...) are not used.
  2. Registers a charset for each side built from the characters actually present. NeuroDecipher maps
     any character outside its charset to <UNK>, so without this step every relabeled sign or
     lacuna marker would collapse into one symbol.
  3. Trains with the hyperparameters of the published `UgaHebSmallNoSpe` config.
  4. Ranks the known vocabulary for every scored lost word by the model's own score, log P(known | lost)
     (`mle` mode), and writes the top K.

Why the ranking is `mle` and not `flow`: the flow mode solves a min-cost assignment over the lost words
that have a cognate (`cognate_only` loader). That set is the answer key, so using it would leak labels.
The `mle` ranking uses all lost words and needs no labels, so it is the leak-free comparison.

Scoring on the full file (`--score-run-dir RUN/eval`, made by `corrupt --score-cog`, see harness/fullfile.py): the model is
still trained on the run directory's own (small) file. Afterwards every scored word of the evaluation run is ranked against the
evaluation run's candidate pool (the full Hebrew list), and those predictions go to `--pred-out`. The training file's words are
also ranked against the training pool, as before, and written next to it as `<pred-out stem>.train.tsv`, so the old protocol
stays reproducible from the same run.

`--num-cognates` is how many true cognates NeuroDecipher is told exist. The method needs it, and the
default is the number of scored words that survived corruption, as in the published setup.
"""
import argparse
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # So `harness` imports without installing.

from harness.rundir import read_items, read_vocab  # noqa: E402

LOST, KNOWN = 'h-lost', 'h-known'

# Values of nd.config.decipher_config.UgaHebSmallNoSpe, the setup behind the published numbers.
PAPER = dict(num_epochs_per_M_step=150, num_rounds=10, batch_size=500, n_similar=5, capacity=3,
             dropout=0.3, warm_up_steps=5)
QUICK = dict(num_epochs_per_M_step=10, num_rounds=3, batch_size=500, n_similar=5, capacity=3,
             dropout=0.3, warm_up_steps=1)
SMOKE = dict(num_epochs_per_M_step=2, num_rounds=2, batch_size=500, n_similar=5, capacity=3,
             dropout=0.3, warm_up_steps=1)  # Only checks that the plumbing runs. The ranking is meaningless.
PRESETS = {'paper': PAPER, 'quick': QUICK, 'smoke': SMOKE}


def write_input_cog(run_dir: Path, path: Path):
    """corrupted.cog with the two language names replaced."""
    lines = (run_dir / 'corrupted.cog').read_text(encoding='utf8').split('\n')
    lines[0] = f'{LOST}\t{KNOWN}'
    path.write_text('\n'.join(lines), encoding='utf8')


def rank_on_pool(model, forms, pool, top, chunk=500):
    """Rank every word of `pool` for every lost word in `forms` by the model's own score, log P(known | lost) (`mle` mode).

    The model is trained on the small file, so its trie covers only the small file's known words. Scoring against a larger pool
    needs a trie over that pool: the known vocabulary NeuroDecipher keeps globally is replaced by the pool and a new Trie is
    built, which is what `Manager` does for the training file. Lost words go through in chunks (a word does not depend on the
    others in the batch once dropout is off). Returns {form: [top-k pool words, best first]}.
    """
    import numpy as np
    import torch
    from dev_misc import Map
    from nd.dataset import vocab as nd_vocab
    from nd.dataset.data_loader import collate_fn
    from nd.model.trie import Trie

    pool = sorted(set(pool))
    nd_vocab._VOCABS[KNOWN] = nd_vocab._Vocab(pool, KNOWN)
    known_words = nd_vocab.get_words(KNOWN)
    if [w.form for w in known_words] != pool:  # A stale cache would silently score against the old vocabulary.
        raise RuntimeError('NeuroDecipher returned the old known vocabulary after it was replaced')
    model.trie = Trie(KNOWN)
    known_batch = collate_fn([Map(word=w, form=w.form, lang=KNOWN, char_seq=w.char_seq, id_seq=w.id_seq) for w in known_words])
    k = min(top, len(pool))

    ranked = {}
    model.eval()
    for start in range(0, len(forms), chunk):
        lost_words = [nd_vocab.Word(LOST, f, i) for i, f in enumerate(forms[start:start + chunk])]
        lost_batch = collate_fn([Map(word=w, form=w.form, lang=LOST, char_seq=w.char_seq, id_seq=w.id_seq) for w in lost_words])
        with torch.no_grad():
            scores = model(Map(lost=lost_batch, known=known_batch, num_samples=len(known_words)), mode='mle').valid_log_probs
        top_idx = torch.topk(scores.tensor, k, dim=1).indices.cpu().numpy()
        col = [w.form for w in scores.col_words]
        for w, row in zip(scores.row_words, top_idx):
            ranked[w.form] = [col[j] for j in row]
        print(f'ranked {min(start + chunk, len(forms))}/{len(forms)} lost words against {len(pool)} candidates', flush=True)
    return ranked


def remove_checkpoints(work: Path) -> int:
    """Delete NeuroDecipher's saved.* files under `work`/log and return the bytes freed.

    NeuroDecipher saves the model, optimizer and the whole lost x known flow matrix at every evaluation.
    Across a sweep that adds up, and the predictions are all the harness needs.
    """
    freed = 0
    for ckpt in Path(work).glob('log/*/*/saved.*'):
        freed += ckpt.stat().st_size
        ckpt.unlink()
    return freed


def resolve_inc(value: str, num_cognates: int) -> int:
    """How many more cognate pairs NeuroDecipher is asked to trust each round. 'auto' sizes it so that all `num_cognates`
    are trusted from round 6 on, as in the published config (221 cognates, 50 per round, full at round 6), so a file with
    more cognates keeps the same shape of schedule."""
    if value == 'auto':
        return max(1, -(-num_cognates // 5))  # ceiling of num_cognates / 5
    inc = int(value)
    if inc < 1:
        raise ValueError('--inc must be at least 1')
    return inc


def schedule_warning(num_rounds: int, inc: int, num_cognates: int):
    """NeuroDecipher trusts min((round - 1) * inc, num_cognates) pairs in round `round`, so the last round trusts at most
    (num_rounds - 1) * inc. Return a message if that falls short of num_cognates, else None."""
    reach = (num_rounds - 1) * inc
    if reach < num_cognates:
        need = -(-num_cognates // (num_rounds - 1))
        return (f'the schedule only ever trusts {reach} of the {num_cognates} cognates ({num_rounds} rounds x --inc {inc}). '
                f'Use --inc {need} or larger (or --inc auto) so all of them are used.')
    return None


def build_config(preset: str, cog_path, num_cognates: int, inc: int) -> dict:
    hp = dict(PRESETS[preset])
    total_epochs = hp['num_epochs_per_M_step'] * hp['num_rounds']
    return dict(lost_lang=LOST, known_lang=KNOWN, cog_path=str(cog_path), num_cognates=num_cognates, inc=inc,
                eval_interval=total_epochs, check_interval=10, **hp)  # Evaluate once, at the end.


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run-dir', required=True)
    ap.add_argument('--pred-out', required=True)
    ap.add_argument('--preset', choices=sorted(PRESETS), default='paper',
                    help='paper = published small config (10 rounds x 150 epochs). quick = 3 x 10. smoke = 2 x 2.')
    ap.add_argument('--score-run-dir', default=None,
                    help='Train on --run-dir but rank the words of this run directory (RUN/eval from `corrupt --score-cog`), '
                    'against its candidate pool. Training-file predictions are then written as <pred-out stem>.train.tsv.')
    ap.add_argument('--score-chunk', type=int, default=500, help='lost words ranked per forward pass when scoring a run directory')
    ap.add_argument('--num-cognates', type=int, default=None)
    ap.add_argument('--inc', default='50', help='cognate pairs added per round (default 50, the published config), or auto = '
                    'about a fifth of the cognate count. Needs raising when there are more than 450 cognates.')
    ap.add_argument('--seed', type=int, default=1234)
    ap.add_argument('--top', type=int, default=10)
    ap.add_argument('--gpu', default=None, help='GPU index to use, e.g. 0. Omit for CPU.')
    ap.add_argument('--keep-checkpoint', action='store_true',
                    help='Keep the model checkpoint (saved.*). Deleted by default: it includes the full lost x known flow matrix.')
    args = ap.parse_args(argv)

    run_dir = Path(args.run_dir).resolve()
    pred_out = Path(args.pred_out).resolve()
    work = run_dir / f'nd_seed{args.seed}'
    work.mkdir(exist_ok=True)

    items = read_items(run_dir)['kept']
    known_vocab = read_vocab(run_dir)
    scored = [it for it in items if it.gold]
    num_cognates = args.num_cognates or len(scored)
    cog_path = work / 'input.cog'
    write_input_cog(run_dir, cog_path)
    score_dir = Path(args.score_run_dir).resolve() if args.score_run_dir else None
    score_items = read_items(score_dir)['kept'] if score_dir else []
    score_pool = read_vocab(score_dir) if score_dir else []

    # Everything below needs the NeuroDecipher environment, so import late and fail clearly.
    try:
        import torch
        from nd.dataset.charset import BaseCharset, register_charset
        from nd.config import registry
    except ImportError as e:
        sys.exit(f'Cannot import NeuroDecipher ({e}). Activate the project environment first (docs/PACE.md).')

    def register(lang, chars):
        cls = type(f'Charset_{lang}', (BaseCharset,), {'_CHARS': ''.join(sorted(set(chars))), '_FEATURES': ['']})
        register_charset(lang)(cls)

    # Charsets cover the scoring set too, so no scored character falls back to <UNK>.
    register(LOST, (c for it in items + score_items for c in it.form))
    register(KNOWN, (c for w in known_vocab + score_pool for c in w))

    inc = resolve_inc(args.inc, num_cognates)
    cfg = build_config(args.preset, cog_path, num_cognates, inc)
    if args.preset == 'paper':
        warning = schedule_warning(cfg['num_rounds'], inc, num_cognates)
        if warning:
            print(f'warning: {warning}', file=sys.stderr, flush=True)
    print(f'NeuroDecipher settings: preset={args.preset}, num_cognates={num_cognates}, inc={inc}, seed={args.seed}', flush=True)
    registry.register('HarnessRun', [(k, type(v), v) for k, v in cfg.items()])

    os.chdir(work)  # NeuroDecipher writes its log directory under the working directory.
    sys.argv = ['nd', '--config', 'HarnessRun', '--seed', str(args.seed)]
    if args.gpu is not None:
        sys.argv += ['--gpu', str(args.gpu)]
    import nd.main as nd_main
    nd_main.parse_args()
    manager = nd_main.Manager()
    manager.train()

    # Rank every known word for every lost word with the model's own likelihood.
    model = manager.model
    model.eval()
    batch = manager.train_data_loader.entire_batch  # All lost words, not only cognate ones.
    with torch.no_grad():
        scores = model(batch, mode='mle').valid_log_probs  # lost x known
    k = min(args.top, scores.tensor.shape[1])
    top = torch.topk(scores.tensor, k, dim=1).indices.cpu().numpy()
    known_forms = [w.form for w in scores.col_words]
    ranked = {w.form: [known_forms[j] for j in row] for w, row in zip(scores.row_words, top)}

    def write_preds(path, scored_items, ranked_by_form):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('w', encoding='utf8') as f:
            for it in scored_items:
                f.write(f'{it.id}\t' + '\t'.join(ranked_by_form[it.form]) + '\n')
        print(f'wrote {path} ({len(scored_items)} items, top {k}, num_cognates={num_cognates}, inc={inc}, seed={args.seed})')

    if score_dir is None:
        write_preds(pred_out, scored, ranked)
    else:
        write_preds(pred_out.with_suffix('.train.tsv'), scored, ranked)
        scored_eval = [it for it in score_items if it.gold]
        full = rank_on_pool(model, sorted({it.form for it in scored_eval}), score_pool, args.top, args.score_chunk)
        write_preds(pred_out, scored_eval, full)

    if not args.keep_checkpoint:
        freed = remove_checkpoints(work)
        print(f'removed checkpoints ({freed / 1e6:.1f} MB freed); use --keep-checkpoint to keep them')


if __name__ == '__main__':
    main()
