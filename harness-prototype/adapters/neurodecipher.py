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

    register(LOST, (c for it in items for c in it.form))
    register(KNOWN, (c for w in known_vocab for c in w))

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

    pred_out.parent.mkdir(parents=True, exist_ok=True)
    with pred_out.open('w', encoding='utf8') as f:
        for it in scored:
            f.write(f'{it.id}\t' + '\t'.join(ranked[it.form]) + '\n')
    print(f'wrote {pred_out} ({len(scored)} items, top {k}, num_cognates={num_cognates}, inc={inc}, seed={args.seed})')

    if not args.keep_checkpoint:
        freed = remove_checkpoints(work)
        print(f'removed checkpoints ({freed / 1e6:.1f} MB freed); use --keep-checkpoint to keep them')


if __name__ == '__main__':
    main()
