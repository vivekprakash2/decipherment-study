"""MATCHER (Berg-Kirkpatrick and Klein 2011, "Simple Effective Decipherment via Combinatorial Optimization", EMNLP), on a harness run directory.

    python adapters/bkk_matcher.py --run-dir runs/x --pred-out runs/x/bkk_preds.tsv [--score-run-dir runs/x/eval] [--restarts 10] [--seed 1]
    python -m harness.cli evaluate --run-dir runs/x --pred runs/x/bkk_preds.tsv

The method, as stated in the paper (sections 2 and 3):
  - x, an alphabet matching between the lost and the known characters, "restricted many-to-many": every character takes part in at most two
    mappings, and there are exactly max(I, J) mappings. The alphabets are treated as disjoint: the method is not told that a Latin letter on
    one side might be the same letter on the other.
  - y, a lexicon matching, "tau one-to-one": at most one partner per word, tau * min(U, V) pairs in all.
  - The objective is the sum over matched pairs of EDITDIST(u, v; x): insertions and deletions cost eps = 1 / (len u + len v), a substitution
    costs eps too unless the two characters are mapped in x, then it is free.
  - Block coordinate descent from a random x: (1) all-pairs edit distances under x and the best monotonic alignments; (2) y by a minimum-cost
    matching of the given size; (3) x by the linear program that maximises sum c_ij x_ij, where c_ij is the substitution cost the active
    alignments would pay if i were not mapped to j. The LP has integer solutions. Repeat until the objective stops falling. Random restarts,
    keeping the run with the lowest objective.
  - For Ugaritic the paper used greedy competitive linking instead of the Hungarian algorithm for y, "due to the size of the lexicons"; so do
    we (--matching greedy, the default). --matching hungarian solves y exactly when tau * min(U, V) = min(U, V).

Choices the paper does not fix, and ours:
  - tau: the paper's Ugaritic experiment used tau = 1 on lexicons of cognates only. Here tau * min(U, V) = --num-cognates, by default the
    number of scored lost words in the training file: the same oracle count NeuroDecipher is given (D19).
  - The number of restarts is not given in the paper. --restarts (default 10) is recorded in bkk_info.json and must be held fixed across a
    sweep (D10).
  - Ranking. The harness scores a ranked list per lost word. A lost word is ranked against the candidate pool by EDITDIST(u, v; x) under the
    learned alphabet matching, ties broken by length difference and then alphabetically, as the edit-distance reference does. The lexicon
    matching y is not used for the ranking: on the full file it would need a matching over the evaluation words, which is not how NeuroDecipher
    is scored either (its `mle` ranking). The training-file matching accuracy, the paper's own metric, is written to bkk_info.json.

Outputs: --pred-out (the scored words of --score-run-dir if given, else of --run-dir), <pred-out stem>.train.tsv (the training file's scored
words ranked against the training pool, when --score-run-dir is given), and bkk_info.json next to --pred-out (settings, objective per
restart, the alphabet matching, the training matching accuracy, run time).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # So `harness` imports without installing.

from harness.rundir import read_items, read_vocab  # noqa: E402


# ---------------------------------------------------------------------------------------------------------------------------- encoding

def encode(words, alphabet):
    """Words -> (int array [n, L] padded with -1, lengths [n])."""
    index = {c: i for i, c in enumerate(alphabet)}
    L = max((len(w) for w in words), default=0)
    out = np.full((len(words), max(L, 1)), -1, dtype=np.int32)
    for k, w in enumerate(words):
        out[k, :len(w)] = [index[c] for c in w]
    return out, np.array([len(w) for w in words], dtype=np.int32)


# ------------------------------------------------------------------------------------------------------------------------- edit distance

def edit_counts(src, src_len, tgt, tgt_len, x, budget=2_000_000):
    """Unweighted edit distance (insert, delete, unmapped substitution all 1; mapped substitution 0) between every source and every target word,
    [S, T] int16. Vectorised over the pairs, the dynamic program runs over positions. `budget` caps S_chunk * T elements per array."""
    S, T = len(src), len(tgt)
    out = np.empty((S, T), dtype=np.int16)
    La, Lb = src.shape[1], tgt.shape[1]
    xb = x.astype(bool)
    # For every target position m, the target character there (or a padding column that matches nothing).
    xpad = np.zeros((xb.shape[0] + 1, xb.shape[1] + 1), dtype=bool)
    xpad[:-1, :-1] = xb
    tgt_idx = np.where(tgt < 0, xb.shape[1], tgt)
    step = max(1, budget // max(T, 1))
    for s0 in range(0, S, step):
        a = src[s0:s0 + step]
        a_idx = np.where(a < 0, xb.shape[0], a)
        n = len(a)
        prev = [np.full((n, T), m, dtype=np.int16) for m in range(Lb + 1)]   # row 0: m insertions
        res = np.zeros((n, T), dtype=np.int16)
        res_rows = src_len[s0:s0 + step]
        cols = tgt_len
        if (res_rows == 0).any():
            res[res_rows == 0] = cols[None, :].repeat((res_rows == 0).sum(), 0)
        for i in range(1, La + 1):
            cur = [np.full((n, T), i, dtype=np.int16)]
            match_rows = xpad[a_idx[:, i - 1]]                               # [n, J+1]
            for m in range(1, Lb + 1):
                sub = prev[m - 1] + (~match_rows[:, tgt_idx[:, m - 1]]).astype(np.int16)
                best = np.minimum(np.minimum(prev[m], cur[m - 1]) + 1, sub)
                cur.append(best)
            prev = cur
            done = res_rows == i
            if done.any():
                stacked = np.stack(prev, axis=-1)                            # [n, T, Lb+1]
                rows = np.flatnonzero(done)
                res[rows] = np.take_along_axis(stacked[rows], cols[None, :, None].repeat(len(rows), 0), axis=-1)[..., 0]
        out[s0:s0 + n] = res
    return out


def normalised(counts, src_len, tgt_len):
    """EDITDIST with eps = 1 / (len u + len v), so every distance is between 0 and 1."""
    return counts / np.maximum(src_len[:, None] + tgt_len[None, :], 1)


def alignment_subs(a, b, x):
    """The substitution pairs (i, j) of one best monotonic alignment of a to b (int sequences), under x. Ties prefer substitution, then deletion."""
    la, lb = len(a), len(b)
    D = np.zeros((la + 1, lb + 1), dtype=np.int32)
    D[:, 0] = np.arange(la + 1)
    D[0, :] = np.arange(lb + 1)
    for i in range(1, la + 1):
        for j in range(1, lb + 1):
            D[i, j] = min(D[i - 1, j] + 1, D[i, j - 1] + 1, D[i - 1, j - 1] + (0 if x[a[i - 1], b[j - 1]] else 1))
    subs, i, j = [], la, lb
    while i > 0 and j > 0:
        if D[i, j] == D[i - 1, j - 1] + (0 if x[a[i - 1], b[j - 1]] else 1):
            subs.append((a[i - 1], b[j - 1]))
            i, j = i - 1, j - 1
        elif D[i, j] == D[i - 1, j] + 1:
            i -= 1
        else:
            j -= 1
    return subs


# ------------------------------------------------------------------------------------------------------------------------------ updates

def greedy_link(cost, k):
    """Greedy competitive linking: take pairs in order of cost while both words are free, until k pairs. Returns [(u, v)]."""
    order = np.argsort(cost, axis=None, kind='stable')
    used_u, used_v, pairs = np.zeros(cost.shape[0], bool), np.zeros(cost.shape[1], bool), []
    for flat in order:
        u, v = divmod(int(flat), cost.shape[1])
        if used_u[u] or used_v[v]:
            continue
        used_u[u] = used_v[v] = True
        pairs.append((u, v))
        if len(pairs) == k:
            break
    return pairs


def hungarian(cost, k):
    from scipy.optimize import linear_sum_assignment
    if k != min(cost.shape):
        raise ValueError('--matching hungarian needs tau = 1 (k = min(U, V)); use greedy')
    rows, cols = linear_sum_assignment(cost)
    return list(zip(rows.tolist(), cols.tolist()))


def caps(I, J, total):
    """The most mappings each lost (row) and each known (column) character may take part in: 2, the paper's restricted many-to-many, unless
    `total` = max(I, J) mappings cannot fit, which happens when one alphabet is more than twice the other (one-to-many sign relabelling at 75%
    grows Ugaritic from 30 to 50 signs against 23 Hebrew letters: 50 > 2 * 23). Then the smaller alphabet's cap rises just enough,
    ceil(total / its size), so every character of the larger one can still be mapped; the larger alphabet keeps 2. When the paper's constraints
    can be met (every run of the paper and every other cell of our sweeps) they are unchanged."""
    if total <= 2 * min(I, J):
        return 2, 2
    if I < J:
        return -(-total // I), 2
    return 2, -(-total // J)


def alphabet_update(c, total):
    """argmax_x sum c_ij x_ij with row and column sums <= caps() (2 unless that cannot fit) and sum x = total, 0/1 (an LP with integer
    solutions; solved with HiGHS)."""
    from scipy.optimize import linprog
    I, J = c.shape
    cap_i, cap_j = caps(I, J, total)
    A_rows = np.zeros((I, I * J))
    for i in range(I):
        A_rows[i, i * J:(i + 1) * J] = 1
    A_cols = np.zeros((J, I * J))
    for j in range(J):
        A_cols[j, j::J] = 1
    b_ub = np.concatenate([np.full(I, float(cap_i)), np.full(J, float(cap_j))])
    res = linprog(-c.ravel(), A_ub=np.vstack([A_rows, A_cols]), b_ub=b_ub, A_eq=np.ones((1, I * J)), b_eq=[float(total)],
                  bounds=(0, 1), method='highs')
    if res.status != 0:
        raise RuntimeError(f'alphabet LP failed: {res.message}')
    return (res.x.reshape(I, J) > 0.5).astype(np.int8)


def random_alphabet(I, J, rng):
    """A random restricted-many-to-many matching: the LP with random weights."""
    return alphabet_update(rng.random((I, J)), max(I, J))


# --------------------------------------------------------------------------------------------------------------------------------- MATCHER

def descend(src, src_len, tgt, tgt_len, k, x, matching='greedy', max_iters=50):
    """One coordinate descent from alphabet matching x. Returns (objective, x, pairs, iterations)."""
    I, J = x.shape
    link = hungarian if matching == 'hungarian' else greedy_link
    prev_obj, best_x, best_pairs, it = np.inf, x, [], 0
    for it in range(1, max_iters + 1):
        cost = normalised(edit_counts(src, src_len, tgt, tgt_len, x), src_len, tgt_len)
        pairs = link(cost, k)
        obj = float(sum(cost[u, v] for u, v in pairs))
        if obj >= prev_obj - 1e-12:
            break
        prev_obj, best_pairs, best_x = obj, pairs, x
        c = np.zeros((I, J))
        for u, v in pairs:
            eps = 1.0 / (src_len[u] + tgt_len[v])
            for i, j in alignment_subs(src[u, :src_len[u]], tgt[v, :tgt_len[v]], x):
                c[i, j] += eps
        x = alphabet_update(c, max(I, J))
    return prev_obj, best_x, best_pairs, it


def _restart(job):
    """One restart, in a worker process: a random start from the restart's own seed, then descent."""
    r, seed, data, k, matching, max_iters, x0 = job
    src, src_len, tgt, tgt_len, I, J = data
    t0 = time.time()
    x = x0 if x0 is not None else random_alphabet(I, J, np.random.default_rng([seed, r]))
    obj, x, pairs, it = descend(src, src_len, tgt, tgt_len, k, x, matching, max_iters)
    return r, obj, x, pairs, it, round(time.time() - t0, 1)


def matcher(src_words, tgt_words, k, restarts=10, seed=1, matching='greedy', max_iters=50, log=print, x0=None, workers=1):
    """Run MATCHER. Returns a dict: x (the best alphabet matching), pairs (the best lexicon matching, as (source index, target index)), the
    alphabets, the objective of every restart, and iterations. Restart r starts from a random alphabet matching drawn with seed (seed, r), so
    the result does not depend on `workers`. x0 (diagnostics only) replaces the random start of restart 0."""
    src_alpha = sorted({c for w in src_words for c in w})
    tgt_alpha = sorted({c for w in tgt_words for c in w})
    src, src_len = encode(src_words, src_alpha)
    tgt, tgt_len = encode(tgt_words, tgt_alpha)
    jobs = [(r, seed, (src, src_len, tgt, tgt_len, len(src_alpha), len(tgt_alpha)), k, matching, max_iters, x0 if r == 0 else None) for r in range(restarts)]
    if workers > 1:
        import multiprocessing as mp
        pool = mp.get_context('spawn').Pool(workers)
        results = pool.imap_unordered(_restart, jobs)
    else:
        pool, results = None, map(_restart, jobs)
    best, history = None, []
    for r, obj, x, pairs, it, secs in results:
        history.append({'restart': r, 'objective': obj, 'iterations': it, 'seconds': secs})
        log(f'restart {r + 1}/{restarts}: objective {obj:.4f} after {it} iterations ({secs:.0f} s)')
        if best is None or (obj, r) < (best['objective'], best['restart']):
            best = {'objective': obj, 'x': x, 'pairs': pairs, 'restart': r}
    if pool is not None:
        pool.close()
    history.sort(key=lambda h: h['restart'])
    best.update(src_alpha=src_alpha, tgt_alpha=tgt_alpha, history=history)
    return best


def _rank_chunk(job):
    """Top candidates for one chunk of source words (a worker of rank())."""
    src, src_len, tgt, tgt_len, xs, alpha_rank, top = job
    dist = normalised(edit_counts(src, src_len, tgt, tgt_len, xs), src_len, tgt_len)
    # Exact ordering key: distance (rounded to kill float noise), then length difference, then alphabetical.
    return [np.lexsort((alpha_rank, np.abs(tgt_len - src_len[r]), np.round(dist[r], 9)))[:top] for r in range(len(dist))]


def rank(forms, pool, x, src_alpha, tgt_alpha, top=10, workers=1):
    """For every form, the top candidates of the pool by EDITDIST under x (ties: length difference, then alphabetical). Characters the training
    file did not have map to nothing. Chunks of forms run in `workers` processes; the result does not depend on it."""
    s_index = {c: i for i, c in enumerate(src_alpha)}
    t_index = {c: i for i, c in enumerate(tgt_alpha)}
    # Unseen characters get their own index past the alphabet, mapped to nothing.
    s_extra = sorted({c for w in forms for c in w} - set(s_index))
    t_extra = sorted({c for w in pool for c in w} - set(t_index))
    xs = np.zeros((len(src_alpha) + len(s_extra), len(tgt_alpha) + len(t_extra)), dtype=np.int8)
    xs[:len(src_alpha), :len(tgt_alpha)] = x
    src, src_len = encode(forms, list(src_alpha) + s_extra)
    tgt, tgt_len = encode(pool, list(tgt_alpha) + t_extra)
    order_alpha = np.argsort(np.array(pool, dtype=object), kind='stable')
    alpha_rank = np.empty(len(pool), dtype=np.int64)
    alpha_rank[order_alpha] = np.arange(len(pool))
    chunk = 64
    jobs = [(src[s0:s0 + chunk], src_len[s0:s0 + chunk], tgt, tgt_len, xs, alpha_rank, top) for s0 in range(0, len(forms), chunk)]
    if workers > 1 and len(jobs) > 1:
        import multiprocessing as mp
        with mp.get_context('spawn').Pool(min(workers, len(jobs))) as pool_:
            parts = pool_.map(_rank_chunk, jobs)
    else:
        parts = [_rank_chunk(j) for j in jobs]
    return [[pool[i] for i in key] for part in parts for key in part]


# ------------------------------------------------------------------------------------------------------------------------------------ main

def write_preds(path, items, ranked):
    with Path(path).open('w', encoding='utf8') as f:
        for it, r in zip(items, ranked):
            f.write(str(it.id) + '\t' + '\t'.join(r) + '\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run-dir', required=True, help='the training run directory (its lost words and known_vocab.txt are the two lexicons)')
    ap.add_argument('--score-run-dir', help='score on this run directory instead (the full file, RUN/eval)')
    ap.add_argument('--pred-out', required=True)
    ap.add_argument('--num-cognates', type=int, help='tau * min(U, V); default: the scored words of the training file (the oracle count, D19)')
    ap.add_argument('--restarts', type=int, default=10)
    ap.add_argument('--seed', type=int, default=1)
    ap.add_argument('--matching', choices=('greedy', 'hungarian'), default='greedy')
    ap.add_argument('--max-iters', type=int, default=50)
    ap.add_argument('--top', type=int, default=10)
    ap.add_argument('--workers', type=int, default=1, help='restarts and the ranking run in parallel in this many processes (the result does not change)')
    args = ap.parse_args(argv)

    t0 = time.time()
    run_dir = Path(args.run_dir)
    items = read_items(run_dir)['kept']
    pool = read_vocab(run_dir)
    src_words = sorted({it.form for it in items if it.form})
    k = args.num_cognates or len([it for it in items if it.gold])
    k = min(k, len(src_words), len(pool))
    print(f'MATCHER: {len(src_words)} lost words, {len(pool)} known words, {k} pairs (tau {k / min(len(src_words), len(pool)):.3f}), '
          f'{args.restarts} restarts, seed {args.seed}, {args.matching} matching', flush=True)
    best = matcher(src_words, pool, k, args.restarts, args.seed, args.matching, args.max_iters,
                   log=lambda m: print(m, flush=True), workers=args.workers)

    # The paper's metric on the training file: the share of scored lost words whose matched partner is a gold cognate.
    partner = {src_words[u]: pool[v] for u, v in best['pairs']}
    scored = [it for it in items if it.gold]
    match_acc = sum(partner.get(it.form) in it.gold for it in scored) / max(len(scored), 1)
    mapping = sorted((best['src_alpha'][i], best['tgt_alpha'][j]) for i, j in zip(*np.nonzero(best['x'])))

    pred_out = Path(args.pred_out)
    pred_out.parent.mkdir(parents=True, exist_ok=True)
    train_ranked = rank([it.form for it in scored], pool, best['x'], best['src_alpha'], best['tgt_alpha'], args.top, args.workers)
    if args.score_run_dir:
        score_items = [it for it in read_items(args.score_run_dir)['kept'] if it.gold]
        score_pool = read_vocab(args.score_run_dir)
        t1 = time.time()
        ranked = rank([it.form for it in score_items], score_pool, best['x'], best['src_alpha'], best['tgt_alpha'], args.top, args.workers)
        print(f'ranked {len(score_items)} words against {len(score_pool)} candidates ({time.time() - t1:.0f} s)', flush=True)
        write_preds(pred_out, score_items, ranked)
        write_preds(pred_out.with_name(pred_out.stem + '.train.tsv'), scored, train_ranked)
    else:
        write_preds(pred_out, scored, train_ranked)

    info = {'method': 'MATCHER (Berg-Kirkpatrick and Klein 2011)', 'restarts': args.restarts, 'best_restart': best['restart'], 'seed': args.seed, 'matching': args.matching,
            'num_pairs': k, 'tau': k / min(len(src_words), len(pool)), 'lost_words': len(src_words), 'known_words': len(pool),
            'objective': best['objective'], 'history': best['history'], 'train_matching_accuracy': match_acc,
            'alphabet_matching': [f'{a}>{b}' for a, b in mapping], 'seconds': round(time.time() - t0, 1)}
    (pred_out.parent / 'bkk_info.json').write_text(json.dumps(info, indent=2, ensure_ascii=False) + '\n', encoding='utf8')
    print(f'training matching accuracy {match_acc:.3f}; objective {best["objective"]:.4f}; {time.time() - t0:.0f} s', flush=True)


if __name__ == '__main__':
    main()
