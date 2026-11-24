# The BK&K baseline (MATCHER)

What the non-neural baseline is, how our implementation works, how it was run, what it found, and what it cannot do. Built and run 2026-11-23 (Vivek). This document is meant to be enough to pick the work up without asking anyone.

**In one paragraph.** Berg-Kirkpatrick and Klein (2011) decipher a lost language by solving two matching problems at once: which lost signs correspond to which known letters (the *alphabet matching*), and which lost words are cognates of which known words (the *lexicon matching*). They alternate between the two until neither improves, and restart from many random alphabets. We implemented it as specified, ran it on the 190 Ugaritic noiseless cells of our sweeps, and found the following:

- It deciphers. A fully relabelled script scores exactly what the clean one does (A@1 0.627), where edit distance falls to the floor.
- It is the most fragile of the three methods under damage. At 20% contiguous marked damage it scores 0.048, while NeuroDecipher scores about 0.35 and Levenshtein 0.315.
- Its random-restart search does not find the good solution on the noisy Ugaritic file or on Gothic. Those settings are therefore not run.

---

## Contents

1. [The paper](#1-the-paper)
2. [The model, step by step, with examples](#2-the-model-step-by-step-with-examples)
3. [Our implementation](#3-our-implementation)
4. [How it fits our protocol](#4-how-it-fits-our-protocol)
5. [Checks before the sweep](#5-checks-before-the-sweep)
6. [What we run and what we do not](#6-what-we-run-and-what-we-do-not)
7. [Results](#7-results)
8. [Caveats](#8-caveats)
9. [How to run it](#9-how-to-run-it)
10. [Files](#10-files)
11. [Open items](#11-open-items)

---

## 1. The paper

Taylor Berg-Kirkpatrick and Dan Klein, "Simple Effective Decipherment via Combinatorial Optimization", EMNLP 2011, pages 313–321 (ACL Anthology D11-1029). The proposal lists it as the non-neural method (DECISIONS section 1, item 11). No code was released, so we wrote our own (D37 makes Vivek the owner).

**The claim.** A simple objective over two hard matchings, optimised by block coordinate descent with random restarts, deciphers as well as more complex systems while using only two word lists. The paper calls its system MATCHER.

**What the paper reports on Ugaritic** (its Table 4):

- The data were 2,214 Ugaritic words, each with a Hebrew cognate, and their 2,214 Hebrew cognates. Only true cognates were used: a "noiseless" setting with τ = 1.
- Lexicon accuracy, meaning the share of Ugaritic words matched to their correct Hebrew cognate, was **90.4%**.
- Alphabet accuracy was **28 of 33** gold sign correspondences recovered.
- The comparison system was Snyder et al. (2010), which scored 60.4% on a harder task. The paper notes that the tasks differ: MATCHER is given both cognate inventories.

The paper also reports results on Romance cognates (90.1% accuracy) and on a noisy English–Spanish Europarl lexicon. There, only about 50% of the words have cognates, and precision falls as τ (the share of words matched) rises.

**What the paper does not fix**, and we therefore had to choose (section 3.3):

- the number of random restarts;
- how to handle alphabets of very different sizes;
- how to turn the matching into a ranked candidate list (it only scores the matching);
- the value of τ when the cognate count is unknown.

---

## 2. The model, step by step, with examples

### 2.1 The two matchings

- **Alphabet matching x.** For every lost sign *i* and every known letter *j*, x<sub>ij</sub> is 1 if *i* corresponds to *j*. The paper calls the constraint "restricted many-to-many":
  - every sign takes part in at most **2** mappings;
  - there are exactly **max(I, J)** mappings in total, where *I* and *J* are the two alphabet sizes.

  So a sign may have two readings, but the matching cannot simply map everything to everything.

- **Lexicon matching y.** For every lost word *u* and known word *v*, y<sub>uv</sub> is 1 if they are paired. The constraint is "τ one-to-one": each word has at most one partner, and there are exactly τ·min(U, V) pairs, where *U* and *V* are the two lexicon sizes.

The alphabets are treated as **disjoint**. The method is never told that a Latin letter on one side might be the same letter on the other. This matters for us: both of our files are Latin transliterations, so Levenshtein gets the shared letters for free, and MATCHER does not.

### 2.2 The distance between two words, given an alphabet

EDITDIST(u, v; x) is an ordinary edit distance with one change:

- an **insertion** or **deletion** costs ε;
- a **substitution** costs ε, *unless* x maps the two characters, in which case it is **free**.

ε = 1 / (len u + len v), so every distance falls between 0 and 1. Long and short words are therefore comparable.

**Example** (Ugaritic → Hebrew, from our training file). The pair `nxl` → `nHl` ("wadi"):

- If x maps n→n, x→H and l→l, every position is a free substitution, so the distance is **0**.
- If x maps n→n and l→l but not x→H, there is one paid substitution: ε = 1/(3+3), so the distance is **0.167**.

The pair `kbkb` → `kwkb` ("star"), with k→k and b→b but not b→w:

- Positions 1, 3 and 4 are free.
- Position 2 (b against w) is a paid substitution: 1/(4+4) = **0.125**.
- If x also maps b→w (b then has two readings, b and w, which the "at most 2" rule allows), the distance becomes **0**.

That is why the paper allows two readings per sign. In Hebrew spelling, a letter such as w is sometimes a consonant and sometimes a vowel marker, so one Ugaritic sign can meet two Hebrew letters.

### 2.3 The objective

Choose x and y to minimise

> the sum, over the pairs in y, of EDITDIST(u, v; x),

subject to both constraints. With the constraints, the objective cannot be driven to zero by mapping everything or matching nothing.

### 2.4 How it is optimised: block coordinate descent

Start from a random x, then repeat:

1. **Distances.** Compute EDITDIST(u, v; x) for every pair of lost and known words. This is a full U × V table.
2. **Lexicon step (x fixed).** Choose y, the τ·min(U, V) pairs with the smallest total distance. The paper uses the Hungarian algorithm, but on Ugaritic it uses **greedy competitive linking**, because the lexicons are large. That method takes pairs in order of distance, cheapest first, and skips any pair whose words are already taken.
3. **Alphabet step (y fixed).** For every sign pair (i, j), let c<sub>ij</sub> be the total substitution cost that the current best alignments of the matched pairs would *save* if i were mapped to j. Choose the x that maximises the sum of c<sub>ij</sub> over its mappings, under the restricted many-to-many constraint. This is a small linear program whose solutions are always whole numbers.
4. Stop when the objective no longer falls.

Each step can only lower (or keep) the objective, so the procedure always stops. But it stops at a **local** optimum. The paper therefore reruns it from many random alphabets and keeps the run with the lowest objective. Everything in sections 5 to 8 turns on how often a random start reaches a good optimum.

**The paper's toy example** (its Figure 1):

- The lost words are `cat bat cart rat cab`, and the known words `23 1233 120 323 023`.
- With a→2, t→3, b→1, c→0, r→2 and so on, every matched pair has distance 0 except (`cat`, `23`), where the `c` is deleted.
- Alphabet step: once y pairs `cart` with `1233` and `cab` with `120`, the aligned substitutions c/1, a/2 and b/0 recur across pairs, so c<sub>ij</sub> is large for exactly those, and the LP maps them.

### 2.5 An example of what it learns

The best restart for seed 1 at zero corruption made 30 sign mappings. 21 of them are identities (the same Latin letter on both sides). That fits the files being transliterations, even though the method was never told the letters are shared. The other 9 are `& > s`, `* > z`, `Z > S`, `i > a`, `m > t`, `r > y`, `t > h`, `v > $` and `x > H`.

When the 2,182-word lexicon was started from the identity alphabet (section 5.1), the method also learned Ugaritic **d → Hebrew z**. That is the real correspondence of Ugaritic ḏ with Hebrew z.

---

## 3. Our implementation

Code: [`harness-prototype/adapters/bkk_matcher.py`](../harness-prototype/adapters/bkk_matcher.py). It is an adapter like the NeuroDecipher one: it reads a harness run directory and writes a predictions file that `harness.cli evaluate` scores.

### 3.1 What follows the paper exactly

- **Edit distance.** Insertions, deletions and unmapped substitutions cost 1 each, and mapped substitutions cost 0. The total is divided by (len u + len v).
  - The distance is computed with numpy, vectorised over all word pairs at once. The dynamic program runs over positions, and memory is capped by chunking.
  - `alignment_subs` backtracks one best alignment per matched pair to build c<sub>ij</sub>. Ties prefer substitution, then deletion.
- **Lexicon step.** Greedy competitive linking (`greedy_link`) is the default, as the paper used for Ugaritic. `--matching hungarian` (SciPy's `linear_sum_assignment`) is available when τ = 1.
- **Alphabet step.** SciPy's `linprog` (the HiGHS solver) solves the linear program, maximising Σ c<sub>ij</sub>x<sub>ij</sub> with row and column sums ≤ 2 and Σ x = max(I, J). The solution is integral, and we round at 0.5.
- **Random starts.** Each start draws random weights and solves the same linear program, so every starting alphabet already satisfies the constraints.
- **Descent and restarts.** Descent stops when the objective fails to fall by more than 10<sup>−12</sup>. The best restart is the one with the lowest objective; ties go to the lower restart number.

### 3.2 Determinism

Restart *r* draws its start from `numpy.random.default_rng([seed, r])`, so a result does not depend on the number of worker processes. Restarts and the final ranking run in parallel (`--workers`).

On PACE, the zero-corruption runs reproduced the laptop runs to the last digit (A@1 0.6191567369385884, objective 13.375613...). Rerunning with a different worker count gave byte-identical predictions.

### 3.3 Choices the paper does not fix

| Choice | What we did | Why |
|---|---|---|
| τ | τ·min(U, V) = the number of scored lost words in the training file. That is 221 on Ugaritic noiseless, so τ = 1 | This is the same oracle cognate count NeuroDecipher is given (`num_cognates`, D19), so the two methods get the same information |
| Restarts | **200** per run, fixed across the sweep (D10) | Enough on Ugaritic noiseless: every zero-corruption seed had 9–13 of its 200 restarts land in the good optimum (section 5.2) |
| Ranking | Each lost word is ranked against the whole candidate pool by EDITDIST under the learned alphabet. Ties are broken by length difference, then alphabetically, as the edit-distance reference does. **The lexicon matching y is not used for ranking** | The harness scores ranked lists (A@1, A@10). On the full file, using y would need a matching over the evaluation words. NeuroDecipher is scored by its per-word ranking (`mle`), not its flow matching, so this keeps the two comparable. y is still reported, as "training matching accuracy" (the paper's own metric) |
| Alphabets of very different sizes | The cap of 2 is kept whenever max(I, J) ≤ 2·min(I, J). Otherwise only the **smaller** alphabet's cap rises, to ⌈max(I, J) / its size⌉ (`caps()`) | One-to-many sign relabelling at 75% grows Ugaritic from 30 to **50** signs against 23 Hebrew letters. 50 mappings at 2 per letter cannot fit (23 × 2 = 46), so the paper's linear program had no solution. All five seeds of that cell failed until this was added (section 6.3). In every other cell the constraints are unchanged |
| Signs not seen in training | They map to nothing, so substituting them always costs ε | Scoring words can contain signs the small training file lacks |

### 3.4 Outputs of one run

- `bkk_preds.tsv`: the top 10 candidates for each scored word of the full file.
- `bkk_preds.train.tsv`: the training words ranked against the training pool (the old protocol).
- `bkk_info.json`: the settings, every restart's objective, number of iterations and time, the learned alphabet, and the training matching accuracy.

---

## 4. How it fits our protocol

Everything follows **D27**: train on the small file, score on the full file.

| | Ugaritic noiseless |
|---|---|
| Training file | `uga-heb.small.pairs_only.cog`: 221 Ugaritic words, 303 Hebrew words, 221 cognate pairs |
| Scoring file | `uga-heb.no_spe.cog`: 2,182 scored Ugaritic words, ranked against a pool of 39,451 Hebrew words |
| Splits | `train_cognate` (221 words seen in training) and `unseen` (1,961) |
| Metrics | A@1 (the gold cognate is the top candidate), A@10 (it is in the top ten) and MRR, overall and per split |

MATCHER is **unsupervised and sees no labels**. It gets the two training word lists and the number of pairs to match. It learns an alphabet from the small file, then uses that alphabet to rank the full Hebrew pool for every full-file Ugaritic word.

**Every BK&K run is the twin of a NeuroDecipher run.** It uses the same training and scoring files, the same corruption axis and parameters, and the same seed, so `harness.cli corrupt` produces identical run directories. The corruption is applied to the training and scoring files alike, as for NeuroDecipher. Results go to `results/bkk/<sweep>/<the NeuroDecipher run name>/`, so the two methods join by path.

---

## 5. Checks before the sweep

### 5.1 Does the implementation reproduce the paper?

This used the paper's setting as closely as our data allow: the full file's cognate pairs only, with τ = 1.

- Our equivalent of the paper's 2,214 pairs has 2,182 distinct Ugaritic words. 527 of them have more than one gold Hebrew form, giving 2,767 Hebrew words.

| Start | Objective | Lexicon accuracy |
|---|---|---|
| Identity alphabet (each shared Latin letter mapped to itself), greedy matching, no descent | 189.3 | 82.8% |
| Identity alphabet, then coordinate descent | **119.7** | **87.5%** |
| 20 random restarts (best of 20) | 358.3 (range 358–469) | 13.0% |
| Frequency-rank start (most frequent sign to most frequent letter, and so on) | 403.9 | 0.2% |

**Conclusion.** The model and the code are right. From a good start, descent reaches 87.5%, against the paper's 90.4%, on slightly different data. But random restarts on a lexicon this large stop after 3–5 iterations in poor optima. The paper never says how many restarts it used. A related paper by the same authors, Berg-Kirkpatrick and Klein (2013), notes that restart counts alone can move results (D10).

### 5.2 Does it work in the setting we actually report?

The setting we report is the small file: 221 pairs, so each restart is cheap.

- 200 restarts on the small noiseless file take about 40 seconds on PACE.
- **Every one of the five seeds found the good optimum.**
  - The best objectives were 13.1–13.5, and 9–13 of the 200 restarts landed below 20.
  - The typical restart (10th percentile 44.7, median 49.8) is far worse.
  - Training matching accuracy was 93–98%.

The chance that 200 restarts all miss is tiny, which is why 200 was fixed.

| Seed | A@1 | A@10 | Training matching | Objective | Best restart | Restarts below 20 |
|---|---|---|---|---|---|---|
| 1 | 0.619 | 0.845 | 0.937 | 13.376 | 72 | 13 |
| 2 | 0.626 | 0.883 | 0.982 | 13.227 | 65 | 11 |
| 3 | 0.599 | 0.834 | 0.932 | 13.489 | 59 | 11 |
| 4 | 0.656 | 0.877 | 0.955 | 13.246 | 16 | 12 |
| 5 | 0.633 | 0.883 | 0.973 | 13.075 | 115 | 9 |
| **Mean** | **0.627** | **0.864** | **0.956** | | | |

MRR is 0.706. A@1 is 0.633 on the 221 training cognates and 0.626 on the 1,961 unseen words, so the learned alphabet generalises to words it never saw.

---

## 6. What we run and what we do not

### 6.1 The grid: 190 runs, Ugaritic noiseless only

The grid is built by `scripts/make_bkk_grid.py` and written to `slurm/bkk_grid.tsv`.

| Sweep | Cells | Runs |
|---|---|---|
| Zero corruption (clean) | 1 | 5 |
| Sign values: bijective, many-to-one and one-to-many at 25/50/75% | 7 | 35 |
| Damage: contiguous, edge and uniform; marked and unmarked; 5–50% | 26 | 130 |
| Size: 5, 10, 25 and 50% of the training file | 4 | 20 |
| **Total** | 38 | **190** (5 seeds each) |

### 6.2 What is left out, and why

**Ugaritic noisy** (`uga-heb.small.no_spe.cog`: 735 Ugaritic and 4,021 Hebrew words, 221 pairs, so τ = 0.30):

- 200 restarts reached an objective of 19.2 at best: A@1 **0.001** and training matching accuracy 0.5%.
- Descent from the identity alphabet reaches **6.9**, with 92% of its matches correct.
- So the good optimum exists, and the objective prefers it; random restarts just do not find it.
- A noisy run also costs about 26 minutes at 200 restarts, against about 40 seconds for a noiseless one.

**Gothic noiseless** (`got-non.lemma.small_pairs_only.cog`: 250 pairs, 342 Old Norse words):

- At 200 restarts: objective 62.9, A@1 0.006.
- At **2,000 restarts**: objective 59.8 at best, A@1 **0.037** and training matching accuracy 15.6%. NeuroDecipher scores 0.329 here.
- Descent from the identity alphabet reaches **49.6**, with 56% of its matches correct. No random restart came below 55, and the five best were all 59.8–61.1, so a larger budget is unlikely to close the gap.
- A likely reason is the alphabet sizes: 24 Gothic signs against 37 Old Norse letters, including many accented vowels.

**Gothic noisy, Gothic size and relatedness** were not tried, because they inherit the Gothic failure.

The code paths are kept. Adding a version to `RESTARTS` in `make_bkk_grid.py` brings its rows back.

### 6.3 A failure during the sweep, and the fix

The first batch failed on all five seeds of `sign_one_to_many_0.75`, within 10 seconds each. One-to-many relabelling at 75% turns 30 Ugaritic signs into 50, while Hebrew has 23 letters. The paper's constraint asks for 50 mappings with at most 2 per letter, but 23 letters allow only 46, so the linear program had no solution.

We added `caps()` (section 3.3). With it, task 35 gives training matching accuracy 0.891 and A@1 0.531.

The fix changed the code label, so all 55 runs finished by then were rerun (`FORCE=1`). Their results came out identical (for example, seed 4: A@1 0.656, objective 13.246). Now **all 190 results carry one `bkk_version`, `988f37a1`**.

### 6.4 Cost

On PACE CPU nodes (`coc-cpu`, 8 cores per job), a run takes **37 seconds** on average (median 38, maximum 62). That includes corruption, 200 restarts, ranking 2,182 words against 39,451 candidates, and scoring. All 190 runs come to about 2 hours of 8-core time, and finished in four batches.

---

## 7. Results

Each figure is the mean over seeds. NeuroDecipher (ND) and Levenshtein are scored on the same words and pool.

> **ND numbers are provisional.** When this was written, only seeds 1, 2 and part of 5 of the NeuroDecipher sweep were on main (the "seeds" column counts them). Seeds 3 and 4 (Colin, Soham) will change the ND column. The BK&K and Levenshtein columns are complete (5 seeds). Regenerate the table before quoting it (section 9.4).

### 7.1 Every cell

| Cell | BK&K A@1 (sd) | BK&K A@10 | BK&K training matching | ND A@1 (seeds) | Levenshtein A@1 | Levenshtein A@10 |
|---|---|---|---|---|---|---|
| clean | 0.627 (0.021) | 0.864 | 0.956 | 0.683 (5) | 0.564 | 0.731 |
| sign_bijective_1.0 | 0.627 (0.021) | 0.864 | 0.956 | 0.678 (3) | 0.001 | 0.005 |
| sign_many_to_one_0.25 | 0.458 (0.154) | 0.734 | 0.839 | 0.628 (2) | 0.001 | 0.005 |
| sign_many_to_one_0.5 | 0.526 (0.043) | 0.801 | 0.915 | 0.549 (2) | 0.001 | 0.005 |
| sign_many_to_one_0.75 | 0.359 (0.183) | 0.620 | 0.769 | 0.488 (3) | 0.001 | 0.005 |
| sign_one_to_many_0.25 | 0.624 (0.038) | 0.860 | 0.947 | 0.678 (3) | 0.001 | 0.005 |
| sign_one_to_many_0.5 | 0.482 (0.227) | 0.712 | 0.827 | 0.650 (2) | 0.001 | 0.005 |
| sign_one_to_many_0.75 | 0.504 (0.206) | 0.738 | 0.820 | 0.637 (2) | 0.001 | 0.005 |
| contiguous_marked_0.05 | 0.506 (0.034) | 0.757 | 0.907 | 0.603 (3) | 0.504 | 0.702 |
| contiguous_marked_0.1 | 0.344 (0.134) | 0.576 | 0.749 | 0.508 (2) | 0.445 | 0.671 |
| contiguous_marked_0.15 | 0.156 (0.101) | 0.340 | 0.510 | 0.431 (3) | 0.381 | 0.645 |
| contiguous_marked_0.2 | 0.048 (0.019) | 0.136 | 0.290 | 0.348 (2) | 0.315 | 0.616 |
| contiguous_marked_0.3 | 0.013 (0.007) | 0.040 | 0.138 | 0.198 (3) | 0.201 | 0.543 |
| contiguous_marked_0.5 | 0.001 (0.002) | 0.006 | 0.039 | 0.015 (3) | 0.048 | 0.284 |
| contiguous_unmarked_0.1 | 0.130 (0.130) | 0.301 | 0.426 | 0.362 (2) | 0.362 | 0.479 |
| contiguous_unmarked_0.2 | 0.007 (0.007) | 0.034 | 0.079 | 0.132 (2) | 0.150 | 0.220 |
| contiguous_unmarked_0.3 | 0.001 (0.001) | 0.008 | 0.017 | 0.002 (3) | 0.037 | 0.062 |
| contiguous_unmarked_0.5 | 0.000 (0.000) | 0.003 | 0.005 | 0.001 (3) | 0.000 | 0.010 |
| edge_marked_0.1 | 0.343 (0.152) | 0.540 | 0.710 | 0.483 (2) | 0.433 | 0.665 |
| edge_marked_0.2 | 0.054 (0.064) | 0.129 | 0.298 | 0.334 (2) | 0.295 | 0.607 |
| edge_marked_0.3 | 0.022 (0.009) | 0.065 | 0.189 | 0.195 (3) | 0.184 | 0.533 |
| edge_marked_0.5 | 0.001 (0.001) | 0.004 | 0.027 | 0.018 (3) | 0.048 | 0.285 |
| edge_unmarked_0.1 | 0.215 (0.170) | 0.412 | 0.545 | 0.360 (2) | 0.354 | 0.467 |
| edge_unmarked_0.2 | 0.003 (0.003) | 0.013 | 0.037 | 0.157 (2) | 0.140 | 0.205 |
| edge_unmarked_0.3 | 0.000 (0.000) | 0.006 | 0.010 | 0.032 (3) | 0.033 | 0.058 |
| edge_unmarked_0.5 | 0.000 (0.000) | 0.002 | 0.004 | 0.002 (3) | 0.000 | 0.009 |
| uniform_marked_0.1 | 0.400 (0.030) | 0.642 | 0.807 | 0.520 (2) | 0.448 | 0.666 |
| uniform_marked_0.2 | 0.146 (0.112) | 0.283 | 0.440 | 0.377 (2) | 0.345 | 0.590 |
| uniform_marked_0.3 | 0.030 (0.015) | 0.087 | 0.199 | 0.239 (3) | 0.252 | 0.499 |
| uniform_marked_0.5 | 0.002 (0.002) | 0.009 | 0.030 | 0.090 (3) | 0.115 | 0.313 |
| uniform_unmarked_0.1 | 0.254 (0.138) | 0.487 | 0.619 | 0.404 (2) | 0.390 | 0.513 |
| uniform_unmarked_0.2 | 0.063 (0.053) | 0.169 | 0.300 | 0.238 (2) | 0.254 | 0.341 |
| uniform_unmarked_0.3 | 0.003 (0.007) | 0.016 | 0.030 | 0.038 (3) | 0.160 | 0.221 |
| uniform_unmarked_0.5 | 0.001 (0.001) | 0.004 | 0.009 | 0.001 (3) | 0.050 | 0.074 |
| size_0.05 | 0.013 (0.019) | 0.041 | 0.109 | 0.000 (3) | 0.564 | 0.731 |
| size_0.1 | 0.036 (0.049) | 0.090 | 0.164 | 0.001 (3) | 0.564 | 0.731 |
| size_0.25 | 0.233 (0.189) | 0.439 | 0.531 | 0.404 (2) | 0.564 | 0.731 |
| size_0.5 | 0.520 (0.104) | 0.814 | 0.878 | 0.550 (2) | 0.564 | 0.731 |

How to read the damage cells:

- *Contiguous* damages a run of signs, *edge* the start or end of a word, and *uniform* signs at random.
- *Marked* puts a lacuna sign in the damaged place; *unmarked* deletes the sign.
- The number is the share of signs damaged.

Levenshtein does not train, so its size cells all equal the clean score.

### 7.2 What the results show

**1. BK&K deciphers substitutions; Levenshtein does not.**

- Under full bijective relabelling (every sign renamed consistently), BK&K scores **exactly** its clean result on every seed: the same best restart and the same objective to six decimals. The method only ever compares sign identities, never sign names, so a consistent renaming changes nothing it computes. This doubles as a sanity check of the implementation.
- Levenshtein falls to 0.001, because the names no longer match.
- NeuroDecipher also survives (0.678).
- With one-to-many and many-to-one relabelling, BK&K loses some accuracy (0.36–0.62 A@1), and the seed-to-seed spread grows (sd up to 0.23). The restart search finds the good optimum less reliably when the alphabets are distorted.

**2. BK&K is the most fragile method under damage, by a wide margin.**

| Contiguous marked damage | 0% | 5% | 10% | 15% | 20% | 30% |
|---|---|---|---|---|---|---|
| BK&K A@1 | 0.627 | 0.506 | 0.344 | 0.156 | **0.048** | 0.013 |
| NeuroDecipher A@1 (provisional) | 0.683 | 0.603 | 0.508 | 0.431 | 0.348 | 0.198 |
| Levenshtein A@1 | 0.564 | 0.504 | 0.445 | 0.381 | 0.315 | 0.201 |

- From 10% damage on, BK&K is below Levenshtein. By 20% it is near the floor, while the other two still score about 0.3.
- Unmarked damage hurts it even more: 0.130 at 10% contiguous unmarked, against 0.362 for both others.

**3. The damage failure is in the search, not the ranking.** Training matching accuracy (the paper's own metric) falls with damage:

| Cell | Training matching | Training-word ranking A@1 | Full-file A@1 |
|---|---|---|---|
| clean | 0.956 | 0.917 | 0.627 |
| contiguous_marked_0.05 | 0.907 | 0.853 | 0.506 |
| contiguous_marked_0.1 | 0.749 | 0.709 | 0.344 |
| contiguous_marked_0.2 | 0.290 | 0.263 | 0.048 |
| contiguous_unmarked_0.1 | 0.426 | 0.414 | 0.130 |

Damaged words give misleading alignments, so the alphabet step learns wrong mappings, and the next lexicon step builds on them. The hard combinatorial search has no notion of "uncertain". NeuroDecipher's soft, learned scores degrade more gracefully. Levenshtein, which learns nothing, cannot be misled.

**4. It needs data.** With half the training file, BK&K holds up well (0.520, against 0.550 for NeuroDecipher). At a quarter it falls to 0.233, and below that it is near the floor. These two smallest cells (5% and 10% of the file) are the only two of 38 where BK&K beats NeuroDecipher. There NeuroDecipher is at the floor (0.000 and 0.001), so the win is not meaningful.

**5. Overall count** (38 cells): BK&K beats NeuroDecipher in 2 (the 5% and 10% size cells, both near the floor) and Levenshtein in 9 (the clean cell, the 7 sign cells, and contiguous marked 5% by only 0.002).

### 7.3 What it adds to the study

With only NeuroDecipher and Levenshtein, two properties are confounded:

- *deciphering a substitution*: telling which signs correspond, which only a method that learns an alphabet can do;
- *coping with damage*.

BK&K separates them:

- BK&K and NeuroDecipher survive relabelling and Levenshtein does not, so relabelling robustness comes from learning an alphabet.
- BK&K, which also learns an alphabet, collapses under damage while NeuroDecipher does not. So damage robustness is not a by-product of learning an alphabet; it depends on *how* the method searches.

---

## 8. Caveats

1. **Scope: Ugaritic noiseless only.** The noisy and Gothic results are search failures at a fixed budget (section 6.2), not measured robustness. The report should say that MATCHER's random-restart search did not find the good optimum there, not that MATCHER cannot decipher Gothic.
2. **The restart budget is a choice, not part of the method.**
   - 200 is enough for clean Ugaritic noiseless: 9–13 good restarts per seed.
   - In damaged cells the share of good restarts is lower, so part of the drop under damage may be the budget rather than the model. We did not run the identity-start check on damaged cells to separate the two.
   - The budget is fixed across all cells (D10), so comparisons between cells are fair; absolute numbers depend on it.
3. **Oracle τ.** BK&K is told to match exactly 221 pairs, the true count, just as NeuroDecipher is told `num_cognates` (D19). Both get the same help, and the report already lists the NeuroDecipher input as a limitation.
4. **Ranking by the learned distance, not the matching.** The paper scores its matching. We score a ranked list, because that is what the harness and the other methods use. Both numbers are reported (`train_matching_accuracy` and the A@k figures).
5. **The cap change for very unequal alphabets** (`caps()`) departs from the paper in one cell only (one-to-many at 75%). There the smaller alphabet may take 3 mappings per letter instead of 2. Every other cell runs exactly the paper's constraint.
6. **Greedy competitive linking, not Hungarian.** The paper also used greedy linking on Ugaritic. On the small file, Hungarian would be cheap, but we kept the paper's choice.
7. **Seed-to-seed variance is large under corruption** (sd up to 0.23 in the sign cells). Report means with intervals, or medians, as D48 proposes for NeuroDecipher.
8. **Reproduction gap.** We reach 87.5% from a good start, against the paper's 90.4%, on slightly different data. Our file has 2,182 Ugaritic words, not 2,214, and 527 of them have several gold Hebrew forms. We could not reproduce the paper's number from random starts on the large lexicon.

---

## 9. How to run it

### 9.1 One run, anywhere

```bash
cd harness-prototype
python -m harness.cli corrupt --cog data/raw/ugaritic_hebrew/uga-heb.small.pairs_only.cog \
    --score-cog data/raw/ugaritic_hebrew/uga-heb.no_spe.cog --lost uga-no_spe --known heb-no_spe --seed 1 --out runs/bkk_try
python adapters/bkk_matcher.py --run-dir runs/bkk_try --score-run-dir runs/bkk_try/eval \
    --pred-out runs/bkk_try/bkk_preds.tsv --restarts 200 --seed 1 --workers 8
python -m harness.cli evaluate --run-dir runs/bkk_try/eval --pred runs/bkk_try/bkk_preds.tsv --by-split
```

You need SciPy (`pip install -r envs/requirements.txt`, which pins `scipy==1.10.1`). Expected output: training matching accuracy 0.937, objective 13.3756, A@1 0.619. Add `--apply <axis> <params>` to the `corrupt` line to corrupt the data, for example `--apply damage rate=0.1,pattern=contiguous,marked=true`.

Useful options:

- `--restarts N`
- `--matching hungarian` (only when τ = 1)
- `--num-cognates K` (overrides the oracle count)
- `--workers N` (parallel restarts and ranking; this does not change the result)

### 9.2 The sweep on PACE

From `harness-prototype/` on a login node, after `source envs/activate.sh`:

```bash
python3 scripts/bkk_runs.py status                  # finished, queued and missing, by sweep
python3 scripts/bkk_runs.py submit --dry-run        # shows the sbatch command
python3 scripts/bkk_runs.py submit                  # up to 50 tasks; run it again as batches finish
bash scripts/push_results.sh                        # commits results/ (including results/bkk/) and pushes
```

How the job works:

- `slurm/bkk_sweep.sbatch` runs one grid row per array task, on `coc-cpu` with 8 cores and 16 GB.
- A task whose result exists is skipped. `FORCE=1 sbatch --array=<tasks> slurm/bkk_sweep.sbatch` redoes it.
- If your Slurm account is not `cse`, set `export SBATCH_ACCOUNT=<yours>` (Vivek's is `mgt`).
- A failed task leaves no result, and the next `submit` sends it again. To find failures: `sacct -j <job> --format=JobID%18,State,ExitCode -n | grep -v COMPLETED`, then read `runs/slurm/bkk-sweep_<job>_<task>.out`.

### 9.3 What a result looks like

`results/bkk/d27_sweep/uga_noiseless_contiguous_marked_0.1_seed3/` (about 18 KB) contains:

- `result.json`:
  - `sweep`, `name`, `dataset`, `cell`, `axis`, `params`, `level`, `seed` and `seconds`;
  - `code_version` (the harness version; a562d3c2, the same as the NeuroDecipher runs) and `bkk_version` (a hash of `bkk_matcher.py`; 988f37a1 for all 190);
  - `methods.bkk_matcher`: A@1, A@10, MRR, the floor, A@1 per split, `old_protocol_A@1`, `restarts`, `best_restart`, `objective`, `train_matching_accuracy`, `tau`, `num_pairs`, `alphabet_matching` and `objectives` (all 200 restart objectives, sorted).
- `bkk_eval.json` and `bkk_eval_train.json`: the full evaluation on the full file and on the training file.
- `manifest.json`: the corruption that was applied.

### 9.4 Regenerating the tables in section 7

The table comes from `results/bkk/*/*/result.json` together with the NeuroDecipher and edit-distance entries in `results/d27_sweep` and `results/zero_corruption`, filtered to `dataset == 'uga_noiseless'` and averaged by `cell`. Rerun it once seeds 3 and 4 of the NeuroDecipher sweep are on main. `scripts/results_table.py` does not read `results/bkk/` yet (section 11).

---

## 10. Files

| File | What it is |
|---|---|
| `harness-prototype/adapters/bkk_matcher.py` | The method: edit distance, linear program, greedy linking, coordinate descent, restarts, ranking |
| `harness-prototype/tests/test_bkk_matcher.py` | 7 tests: the vectorised edit distance against a plain dynamic program, the linear-program constraints, the cap change, greedy linking, recovery of a toy substitution cipher, the grid twins NeuroDecipher, and the `result.json` layout |
| `harness-prototype/scripts/make_bkk_grid.py` | Builds `slurm/bkk_grid.tsv` (190 rows), and records why Gothic and noisy are left out |
| `harness-prototype/slurm/bkk_grid.tsv` | The runs: sweep, name, version, cell, axis, params, level, seed, files, languages, axis to apply, and restarts |
| `harness-prototype/slurm/bkk_sweep.sbatch` | The CPU job: corrupt, MATCHER, evaluate, write the result |
| `harness-prototype/scripts/bkk_runs.py` | `status` and `submit`; reuses the queue counting of `team_runs.py` |
| `harness-prototype/scripts/write_bkk_result.py` | Writes `result.json` and copies the small files into `results/bkk/` |
| `harness-prototype/scripts/write_result_json.py` | `NOT_RUN_CODE` lists the BK&K adapter, job script and grid, so the NeuroDecipher runs keep code version a562d3c2 |
| `harness-prototype/envs/requirements.txt` | `scipy==1.10.1` |
| `harness-prototype/results/bkk/` | The 190 results |

---

## 11. Open items

- **Record the decisions in DECISIONS.md.** Nothing has been recorded yet. The next free number is D49, since D48 is the open collapsed-runs proposal. The entry should cover:
  - the scope (Ugaritic noiseless only) and the evidence for it;
  - the 200 fixed restarts;
  - τ from the oracle count;
  - ranking by the learned distance;
  - the cap change;
  - the rerun for a single `bkk_version`.
- **Update DECISIONS section 1, item 11** (the methods row), which still says the non-neural baseline is not built.
- **Let `scripts/results_table.py` read `results/bkk/`,** so BK&K rows appear in `all_runs.csv` beside the other two methods.
- **Optional: separate the budget from the model under damage.** Run descent from the identity alphabet on a few damaged cells. If it reaches much better objectives than the 200 restarts did, the damage drop is partly a search budget effect (caveat 2).
- **Optional: Gothic with a different search.** For example, more restarts with a better starting distribution, or a few identity-informed starts labelled as such. That would no longer be the paper's method and should be reported as a variant.
