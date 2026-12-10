# Results explained: NeuroDecipher, MATCHER and edit distance

This document is meant to be read top to bottom. It explains what each method is and how it is trained, what data goes in, how the runs were split across the team, and every result. Each table comes with notes on how to read it.

- It covers the **595 team-split NeuroDecipher runs** plus the **25 zero-corruption runs**, so 620 NeuroDecipher runs, each with its edit-distance twin.
- It also covers the **190 MATCHER runs** (Vivek's implementation of Berg-Kirkpatrick and Klein 2011).
- And the **45 segmentation runs** (Colin): NeuroDecipher on running text with word boundaries removed, seeds 1–3 so far (sections 3.4, 5.5 and 6.6).
- Every number was regenerated from `harness-prototype/results/` with `scripts/results_table.py` (section 10): the word-list sweeps on 2026-11-27, segmentation on 2026-11-28.

This file replaces `docs/bkk-matcher.md`; all of the MATCHER material is in sections 3.2 (how it works), 5.3 (the runs), 6.1–6.4 and 6.7 (results), 8 (caveats) and 9 (how to run it).

---

## Contents

0. [The short version](#0-the-short-version)
1. [The task, the protocol and the metrics](#1-the-task-the-protocol-and-the-metrics)
2. [The data](#2-the-data)
3. [The methods](#3-the-methods)
4. [The corruptions](#4-the-corruptions)
5. [How the runs were done](#5-how-the-runs-were-done)
6. [Results](#6-results)
7. [What it all means, and questions to expect](#7-what-it-all-means-and-questions-to-expect)
8. [Caveats](#8-caveats)
9. [How to run MATCHER](#9-how-to-run-matcher)
10. [How to regenerate every table](#10-how-to-regenerate-every-table)
11. [Files](#11-files)
12. [Open items](#12-open-items)

---

## 0. The short version

The question is what actually breaks decipherment. We take language pairs whose readings are already known, corrupt the "lost" side in one controlled way at a time, and measure how much each method loses. The gold answers survive every corruption, so the scoring is exact.

The seven findings, with the number to quote for each:

1. **Relabelling the script is free for methods that learn an alphabet.** Give every Ugaritic sign a new name:
   - NeuroDecipher goes from 0.683 to 0.672 A@1;
   - MATCHER scores exactly its clean 0.627;
   - edit distance falls to 0.001.
2. **Merging signs hurts more than splitting them.** At 75% of signs, a merge leaves NeuroDecipher at 0.477 and a split at 0.649.
3. **Under damage, training stops paying off.**
   - With a clean training file, NeuroDecipher tracks the untrained edit distance (0.351 against 0.315 at 20% contiguous damage).
   - MATCHER is at the floor by 20% (0.048).
   - With noise words in the training file, NeuroDecipher collapses by 15% (0.043), while edit distance still scores 0.377.
4. **Marking a gap matters more than the shape of the damage.** At 20% on Ugaritic noiseless, NeuroDecipher scores 0.351, 0.332 and 0.373 with gaps marked (contiguous, edge, uniform), but 0.105, 0.124 and 0.233 with the signs silently deleted.
5. **Training data is a cliff.** Ugaritic NeuroDecipher scores:
   - 0.570 with 110 training pairs;
   - 0.346 with 55 (median 0.423);
   - 0.001 with 22.

   Gothic needs about 200 pairs.
6. **The choice of known language moves accuracy almost fivefold.** On the same 717 Gothic words, NeuroDecipher scores:
   - 0.672 with Proto-Germanic;
   - 0.312 with Old English;
   - 0.159 with Old Norse;
   - 0.001 with Finnish (unrelated, chance).
7. **Losing word boundaries is a cliff for NeuroDecipher.** On Ugaritic running text it scores:
   - 0.776 with every space kept (edit distance 0.667);
   - 0.375 with 75% kept (median 0.559), already below edit distance's 0.446;
   - a median of 0.000 with half kept, while edit distance still scores 0.268.

   Three seeds so far, on a different scoring set from the word-list findings (section 6.6).

One more thing to know before reading any table: **7.2% of eligible NeuroDecipher runs collapse in training** (18 of 250). They are kept in every mean, so we always show the median next to it (section 6.8).

---

## 1. The task, the protocol and the metrics

### 1.1 The task

Each method gets two word lists:

- the **lost** language: Ugaritic, or Gothic;
- the **known** language: Hebrew, or Old Norse and the other relatedness languages.

There are no translations between the two lists. For every lost word, the method must return a **ranked list of known words**, its guesses for the word's cognate.

A **cognate** is a word that descends from the same ancestor word. For example, Ugaritic `kbkb` and Hebrew `kwkb` both mean "star". Both come from Proto-Semitic *\*kabkab-* "star", probably a doubled root. Ugaritic kept the two b's. In Hebrew the first b became w, giving *\*kawkab*, and the *aw* later became *ô*: *kôkāḇ*, spelled `kwkb`. Arabic *kawkab* shows the same b → w change, and Akkadian *kakkabu* shows another way of changing the first b. Some sources reconstruct the ancestor directly as *\*kawkab-*.

Training is **unsupervised**: which lost word goes with which known word is never shown to a method. The training file's rows pair them, but both methods read the two columns as separate word lists (MATCHER sorts the lost words; NeuroDecipher loads each side as its own vocabulary), and the pairing is used only to score the output.

A method is given two pieces of side information:

- **The number of pairs to find**: 221 on Ugaritic, 250 on Gothic. This is part of the published setup and is listed as a limitation.
- **In the noiseless versions, which words have a partner.** Both lists contain only the cognate words, so every word is known to have a match somewhere. The noisy versions hide this with unpaired words, which is why they are harder and more realistic.

How each method finds the pairs on its own is in sections 3.1 and 3.2.

### 1.2 The protocol: train small, score full (D27)

This follows Section 5 of Luo et al. (2019).

| Step | Ugaritic–Hebrew | Gothic–Old Norse |
|---|---|---|
| **Train** on the small file | 221 cognate pairs, plus 514 unpaired Ugaritic and 3,800 unpaired Hebrew words in the noisy version | 250 cognate pairs, plus the unpaired words in the noisy version |
| **Score** on the full file | All **2,182** Ugaritic words that have a cognate | All **866** Gothic words that have a cognate |
| Candidate **pool** each word is ranked against | **39,451** Hebrew words | **4,637** Old Norse words |

So most scored words were never seen in training. The model has to generalise what it learned about sound correspondences.

### 1.3 Splits of the scored words

The harness reports each result overall and also by split:

- **`train_cognate`**: scored words that were in the training file with their cognate. There are 221 on Ugaritic and 250 on Gothic.
- **`train_other`**: scored words that were in the training file but as "noise" (unpaired). There are 154 on Ugaritic noisy. These words do have a cognate in the full file, which the small file left out.
- **`unseen`**: everything else. There are 1,961 on Ugaritic noiseless, 1,807 on Ugaritic noisy and 616 on Gothic.

Zero-corruption A@1 by split shows the generalisation gap:

| Version | Method | train_cognate | train_other | unseen |
|---|---|---|---|---|
| Ugaritic noiseless | NeuroDecipher | 0.924 | – | 0.656 |
| Ugaritic noiseless | MATCHER | 0.633 | – | 0.626 |
| Ugaritic noiseless | Edit distance | 0.557 | – | 0.565 |
| Ugaritic noisy | NeuroDecipher | 0.587 | 0.442 | 0.482 |
| Gothic noiseless | NeuroDecipher | 0.514 | – | 0.254 |
| Gothic noisy | NeuroDecipher | 0.085 | – | 0.071 |

How to read this table:

- NeuroDecipher partly memorises its training pairs (0.924 against 0.656 on unseen words).
- MATCHER barely does (0.633 against 0.626), because all it keeps is an alphabet.
- Edit distance has nothing to memorise.

### 1.4 Metrics

- **A@1** (accuracy at 1): the share of scored words whose top guess is a gold cognate. This is the **headline** number.
- **A@10**: the share whose gold cognate is somewhere in the top 10. This is the realistic case of a shortlist a scholar reviews.
- **MRR** (mean reciprocal rank): the mean of 1/rank of the first correct guess. It is 1.0 if every word is right at rank 1, and 0.5 if every word is right at rank 2.

More scoring rules:

- A hit is **any** gold cognate. Some words have several, such as `brr` → `brr|brwr`.
- A word erased completely by damage counts as a **miss**.
- **Chance**: A@1 is about 1/pool. That is about 0.00003 for Ugaritic and 0.0002 for Gothic. On 2,182 scored words, one word is 0.0005.

### 1.5 The ranking we score (D18)

NeuroDecipher's code can output two rankings:

- **the flow ranking**: an assignment solved only over the lost words *known to have a cognate*. It therefore uses part of the answer key.
- **its own likelihood ranking (`mle`)**: no leak.

We score `mle` everywhere. On the released configuration, the leak is worth 0.039 A@1 (0.681 flow against 0.642 mle).

---

## 2. The data

### 2.1 The four versions

There are two language pairs, each with and without noise words in the training file. Only the training file differs between noisy and noiseless; both are scored on the same full file.

**What "noise" means here.** A noise word is a word with no partner in the training file. It is not damaged characters: damage is a corruption axis (section 4), applied on top of either version.

- **Noiseless training:** a closed matching puzzle. Ugaritic has 221 lost and 221 known words, and every word pairs with exactly one word on the other side. The method has only to find the pairing. This is an idealisation, because it gives away which words have a cognate.
- **Noisy training:** the same 221 pairs hidden among unpaired words. On Ugaritic that is 735 lost words and 4,021 known words. The method must find the 221 pairs and also leave the other words unmatched. This is the realistic case: in a real corpus most words have no cognate. The Ugaritic noisy file is Luo et al.'s released file; the noiseless one is ours, made by removing the unpaired words (D35).
- **Why it matters:**
  - NeuroDecipher scores 0.683 noiseless against 0.490 noisy on Ugaritic, and 0.329 against 0.075 on Gothic.
  - Edit distance does not train, so noise in the training file cannot affect it, and it scores the same on both.
  - Noise also makes damage worse for NeuroDecipher (section 6.3).

| Version | Training file | Lost words | Known words | True pairs | Scoring file | Scored | Pool |
|---|---|---|---|---|---|---|---|
| Ugaritic noisy | `uga-heb.small.no_spe.cog` (Luo 2019 release) | 735 | 4,021 (4,103 forms) | 221 | `uga-heb.no_spe.cog` | 2,182 | 39,451 |
| Ugaritic noiseless | `uga-heb.small.pairs_only.cog` (the 221 pairs alone, D35) | 221 | 221 (303 forms) | 221 | same | 2,182 | 39,451 |
| Gothic noisy | `got-non.lemma.noisy.cog` | 831 | 3,794 | 250 | `got-non.lemma.full_noisy.cog` | 866 | 4,637 |
| Gothic noiseless | `got-non.lemma.small_pairs_only.cog` | 250 | 250 | 250 | same | 866 | 4,637 |

How to read this table:

- **The columns, left to right.** The first five describe what the method trains on. The last three describe how it is graded.
  - **Lost words, Known words and True pairs** count the training file: how many words are on each side, and how many of them really pair.
  - **Scored** is how many lost-language words get a grade. That is every distinct word in the full file with at least one gold cognate, so 2,182 on Ugaritic and 866 on Gothic. It is the denominator of A@1. Lost words with no cognate anywhere are never scored. Scored can be larger than Lost words because the two columns count different files. Lost words counts the small training file; Scored counts the full file (7,267 Ugaritic words). On Ugaritic noisy, the 2,182 scored words are 221 trained with their cognate, 154 seen as noise words and 1,807 never seen. The model can still rank unseen words because it learns letter correspondences, not individual words.
  - **Pool** is how many known-language forms each scored word is ranked against. That is the whole known side of the full file, distractors included. For each scored word the method ranks all 39,451 Hebrew forms, and the word is a hit at A@1 if the top one is a gold cognate.
  - So A@1 = (scored words whose top choice in the pool is a gold cognate) / Scored, and chance A@1 is about 1 / Pool.

- **What a `.cog` file looks like.** It has two tab-separated columns, lost and known. `_` means "no partner" (a noise word), and `|` separates alternative gold forms. For example:

  ```
  msgr    msgr
  win     wayn
  brr     brr|brwr
  _       taufr        <- an Old Norse noise word with no Gothic partner
  ```

- **Why "forms" and "words" differ.** A known entry like `brr|brwr` counts as one row but two candidate forms, so the pool counts forms.
- **The 514 unpaired Ugaritic words in the noisy training file** are unpaired *in that file*. 154 of them do have a cognate in the full file (the small file leaves out their Hebrew partner), so they are scored, as the `train_other` split. The other 360 have no cognate anywhere and are never scored. So 735 = 221 + 154 + 360, and the scored total is 221 + 154 + 1,807 unseen = 2,182.
- **Ugaritic–Hebrew** comes from the Luo et al. (2019) release, which originally comes from Snyder et al. (2010). The full file has 7,267 Ugaritic words, of which 2,214 pair rows give 2,182 distinct scored words.
- **Gothic–Old Norse was rebuilt by us**, because Luo et al. (2021) never released theirs.
  - The Gothic lemmas come from UD Gothic-PROIEL.
    - **UD** is Universal Dependencies, a collection of treebanks in over 100 languages that share one annotation scheme: lemma, part of speech, morphology and syntax for every word.
    - **PROIEL** (Pragmatic Resources in Old Indo-European Languages, University of Oslo) annotated the New Testament in old languages. Its Gothic part is Wulfila's 4th-century Bible translation, converted to UD: 5,401 sentences, 55,336 words, pinned to commit 0505b6a.
    - We take its **lemmas** (dictionary forms, e.g. *giban* "to give", not the inflected *gibands*) as the Gothic word list. We also take its sentences as the running text for segmentation.
  - The cognates come from Wiktionary descendant trees, via the kaikki.org extract.
    - **kaikki.org** hosts machine-readable JSON dumps of Wiktionary, made by the Wiktextract tool (Ylönen, LREC 2022).
    - A Proto-Germanic entry lists its descendants in each daughter language. For example, *\*dagaz* "day" lists Gothic *dags* and Old Norse *dagr*.
    - **Our rule: two words in the same Proto-Germanic tree are cognates.** No human picked the pairs. That is why the gold is "automatic" and means "cognates according to Wiktionary".
  - Words have at least three letters.
  - **The gold was checked by hand** (D45, Vivek). A random sample of 50 relatedness words had 3 errors (6%, interval about 2–16%). All 44 pairs that the extract marks as uncertain or derived were checked: 19 were wrong, which is 2.2% of the 866. That is below the 10% rebuild threshold we fixed in advance.

### 2.2 Other data

- **The 866-pair Gothic reference** (`got_pairs866`): an older pilot setup that trains and scores on all 866 pairs, against a pool of 1,093. It is kept only as a reference point.
- **Relatedness files** (D36).
  - 717 Gothic words that have a cognate in all four known languages.
  - Each Gothic word is paired with one cognate in Proto-Germanic, Old English, Old Norse, and Finnish (the control).
  - Training uses 250 pairs. Scoring covers all 717 words, against pools of **equal size (4,232)** for every language, so the languages are compared fairly.
  - The **Finnish control** pairs the 717 Gothic words at random with UD Finnish-TDT lemmas, after removing Germanic loans. A method that "finds" cognates there is inventing them; its expected score is chance.
- **Running text**, for segmentation only (section 3.4). Each word in the text carries its gold cognates, if it has any; a word with gold is a **scored token**.

  | Text | Source | Words | Lines | Scored tokens | Distinct words (types) | Types with a cognate | Pool |
  |---|---|---|---|---|---|---|---|
  | Ugaritic (`uga_text`) | Copenhagen Ugaritic Corpus, 334 tablet columns | 27,060 | 7,465 | 11,409 | 5,291 | 1,176 | 2,767 Hebrew |
  | Gothic (`got_text_lemma`) | UD Gothic-PROIEL | 55,336 | 5,401 | 5,099 | 8,694 | 455 | 1,093 Old Norse |

  - **The pools hold cognates only.** They are every gold cognate of the cognate file (2,767 Hebrew, 1,093 Old Norse), with no unrelated distractor words, so they are 14 and 4 times smaller than the word-list pools.
  - **Scores count tokens, not types.** A frequent word counts once per occurrence.
  - **There is no separate full file.** A segmentation run trains on the text and is scored on the same text.

  So segmentation numbers can be compared with each other, but not with the word-list numbers in the rest of this document.

---

## 3. The methods

| | NeuroDecipher | MATCHER | Edit distance |
|---|---|---|---|
| Kind | Neural (seq2seq + flow) | Combinatorial (two hard matchings) | No learning |
| Learns | Sound correspondences in context, as network weights | An alphabet: which lost signs correspond to which known letters | Nothing |
| Trained on | The small file | The small file | – |
| Is told | The number of cognate pairs (221 or 250) | The same count | – |
| Runs on | GPU, 2–20 min a run | CPU (8 cores), about 40 s a run | CPU, seconds |
| Knows that Latin letters on both sides are the same? | No (separate embeddings) | No (disjoint alphabets) | **Yes**: it compares spellings directly |

The last row explains a lot of the results. Both files are Latin transliterations, so edit distance gets every shared letter for free, while the other two must learn it. That is why edit distance is so strong on clean Ugaritic, and why it collapses when the signs are renamed.

### 3.1 NeuroDecipher (Luo, Cao and Barzilay 2019)

**The model.** A character-level sequence-to-sequence network: it reads a lost word letter by letter and writes a known word letter by letter.

- **Encoder**: a bidirectional LSTM. It gives each lost letter a vector that summarises it in the context of the whole word.
- **Decoder**: an LSTM that writes the known word. At each step it uses **attention**, a soft pointer to the lost letters that matter for the next output letter.
- A **monotonic regulariser** pushes that pointer to move left to right, because sound change mostly keeps letter order.
- Sizes: 250-dimensional embeddings and hidden states, one layer, and a universal character inventory of 50.
- The model gives a probability to any known word given a lost word, by multiplying the probabilities of its letters.

**How it is trained without answers.** Training is self-training in rounds: 10 rounds of 150 epochs, the published schedule.

1. **Pairing step.** Every lost–known pair gets a cost: early on the negative log probability, and from round 6 an expected edit distance. A **minimum-cost flow** solver then picks the cheapest set of pairs overall, under global constraints. Each lost word is used once, and capacity 3 limits how many lost words can map to one known word.
2. **Training step.** The model is trained to produce the chosen pairs.
3. **Repeat.** Round 1 treats all pairs as equally likely. The number of pairs it trusts grows by 50 per round, up to the cognate count. The model weights and the optimiser are reset every round.

   Round by round (`nd/train/trainer.py`, Ugaritic, 221 cognates):

   | Round | Pairing step: costs from | Pairs N | Cost | Flow after smoothing | Training step |
   |---|---|---|---|---|---|
   | 1 | No model yet: no solve | 0 | none | Uniform: 221 spread evenly over every lost × known cell | 150 epochs from random weights |
   | 2 | The round-1 model | 50 | −log P(known \| lost) | 0.25 × uniform + 0.75 × the 50 chosen pairs | Reset weights, 150 epochs |
   | 3 | The round-2 model | 100 | −log P | 0.25 × round 2 + 0.75 × the 100 new pairs | Reset, 150 epochs |
   | 4, 5 | The previous model | 150, 200 | −log P | Same rule | Same |
   | 6 | The round-5 model | 221 | **Expected edit distance** | Same rule | Same |
   | 7–10 | The previous model | 221 | Expected edit distance | Same rule | Same |

   Between two pairing steps, three things change:
   - **The model that computes the costs.** It was retrained from fresh weights on the last flow, so every pair's cost is recomputed.
   - **N.** More pairs are trusted each round.
   - **From round 6, the cost formula.**

   The graph, the capacity of 3 and the top-5 pruning stay the same. A pair chosen once and then dropped keeps 0.25 of its weight in the next round, 0.0625 in the one after, and so on.

   The loss weights each lost word by its total flow, so lost words outside the N chosen pairs carry only that leftover weight and contribute little. Each round's model learns mainly from the pairs trusted so far.

The idea is that related languages share regular correspondences, so even partly right pairs teach the model something, and the next pairing improves. This loop is also why **runs can collapse**: if the early pairs are mostly wrong, the model learns them and reinforces them in the next round (section 6.8).

**Details from the code (`nd/`).**

- **Universal character embeddings** (`nd/model/modules.py`). There are 50 shared "sound slots". Every Ugaritic letter and every Hebrew letter is a learned mix of those slots. Two letters that put weight on the same slots behave alike, and that is the learned alphabet. Sign names never enter the model, which is why a consistent relabelling costs nothing.
- **Soft feedback.** At each step the decoder is fed the probability-weighted average of the letter embeddings, not the letter it actually picked.
- **Scoring every known word at once.** A trie over the known vocabulary gives log P(known | lost) for every known word in one pass. Ranking by that probability is the `mle` scoring we report.
- **The training loss** (`nd/train/trainer.py`). For each lost word it is −log Σ over known words of flow(lost, known) × P(known | lost), plus the monotonic regulariser. Pairs the flow trusts more count more.
- **Flow smoothing.** The new pairing is mixed with the old: flow = 0.25 × old + 0.75 × new.
- **Pruning.** The solver only links lost words to known words that are among the 5 closest of some lost word (`n_similar = 5`).
- **Expected edit distance** (from round 6). The model writes 10 sampled outputs for each lost word, and the cost of a candidate is the probability-weighted edit distance from those samples to it.
  - The candidate itself counts as an extra "sample" at distance 0, weighted by the model's probability of producing it exactly.
  - Each distance is divided by the shorter length + 1.
  - Duplicate samples are dropped (`nd/flow/edit_dist.py`).
  - Costs are multiplied by 100 and rounded for the solver.
- **The flow solver** is Google OR-tools `SimpleMinCostFlow` (`nd/flow/min_cost_flow.py`).
  - **The graph:** source → each lost word (capacity 1, cost 0); lost word → known word (capacity 1, cost = the pair's cost, only for known words in some lost word's top 5); known word → sink (capacity 3, cost 0).
  - The solver pushes exactly N units, the number of pairs trusted this round, from source to sink at the lowest total cost. Each unit that goes lost → known is one chosen pair.

**Where the gold is used, and where it is not.**

| Place | Uses the gold? |
|---|---|
| Training data | The training file's rows pair the words, but `VocabDataset` loads each side as a separate vocabulary, so the pairing is never read |
| The flow | It uses only the **count** N (up to `num_cognates` = 221), a stated limitation, not which pairs are right |
| The flow's own accuracy log (`_check_acc`) | Yes, but it only writes a log line and feeds nothing back |
| NeuroDecipher's built-in evaluator | Restricted to lost words with a cognate (`cognate_only`); its `flow` ranking matches only those words, which leaks the answer key. It only logs and saves the latest checkpoint, with no choice of the best epoch, so training is unaffected; we report neither |
| Noiseless files and the size axis | The gold built the input: noiseless keeps only words with a partner, and size thins the true pairs. This is data construction, stated as "noiseless" |
| Our scoring | Yes. It picks the 2,182 scored words, and A@1 checks each top choice against the gold. Under `mle` each word is ranked on its own against the full pool, so choosing which words to score cannot change any word's ranking |

#### A worked example: `kbkb` → `kwkb` ("star")

The numbers here are made up for illustration; they are not a real run.

1. **Encode.** The biLSTM reads k, b, k, b and gives each letter a vector that also knows its neighbours. For example, the first b "knows" it sits between two k's.
2. **Decode letter by letter.** Each output step attends to the Ugaritic letters and gives a probability for each Hebrew letter.

   | Step | Attends mostly to | Probabilities | Hebrew letter in `kwkb` |
   |---|---|---|---|
   | 1 | k₁ | k 0.90 | k |
   | 2 | b₁ | b 0.55, w 0.35 | w |
   | 3 | k₂ | k 0.85 | k |
   | 4 | b₂ | b 0.80 | b |
   | 5 | end | end 0.95 | end |

3. **Score the whole word.** P(`kwkb` | `kbkb`) is the product of the step probabilities: 0.90 × 0.35 × 0.85 × 0.80 × 0.95 ≈ 0.20. The trie does this for all 39,451 Hebrew forms. If `kwkb` gets the highest probability, `kbkb` is a hit at A@1.
4. **Training needs no answers.** In round 1 the flow is uniform. The loss is still lowest when many Ugaritic words land on some real Hebrew word, so a consistent mapping (k→k, b→b or w, …) is rewarded. If `kbkb`–`kwkb` is among the cheapest 50 pairs in round 2, the next model trains mostly on such pairs. b→w becomes more likely, and other words with the same change get easier to pair in round 3.

**What we changed.** Nothing in the method:

- two compatibility patches, for PyTorch 1.12 on PACE;
- the published schedule;
- scoring with `mle` (section 1.5);
- for train-small/score-full, our adapter re-applies the trained model to the full file's vocabulary. The weights depend only on letters, so they transfer.

**Reproduction.** On the released configuration (train and score the small noisy file), five seeds give 0.642 (sd 0.058) with `mle` and 0.681 (sd 0.071) with flow. The published figure is **0.659**, inside the interval of both.

### 3.2 MATCHER (Berg-Kirkpatrick and Klein 2011)

"Simple Effective Decipherment via Combinatorial Optimization", EMNLP 2011. **No code was released**, so Vivek wrote our implementation (D37, D49): `harness-prototype/adapters/bkk_matcher.py`.

**The claim of the paper.** A simple objective over two hard matchings, optimised by block coordinate descent with random restarts, deciphers as well as more complex systems while using only two word lists.

**What the paper reports on Ugaritic** (its Table 4):

- 2,214 Ugaritic words, each with a Hebrew cognate, against their 2,214 Hebrew cognates. True cognates only: a noiseless setting with τ = 1.
- **90.4%** lexicon accuracy, meaning the share of Ugaritic words matched to the right Hebrew word.
- 28 of 33 gold sign correspondences recovered.

#### The two matchings

- **Alphabet matching x.** x<sub>ij</sub> = 1 if lost sign *i* corresponds to known letter *j*. The constraint is "restricted many-to-many": every sign takes part in at most **2** mappings, and there are exactly **max(I, J)** mappings in total. So a sign may have two readings, but the method cannot simply map everything to everything.
- **Lexicon matching y.** y<sub>uv</sub> = 1 if lost word *u* is paired with known word *v*. The constraint is one-to-one, with exactly τ·min(U, V) pairs.

The alphabets are **disjoint**. MATCHER is never told that a Latin letter on one side might be the same letter on the other.

#### The distance between two words, given an alphabet

EDITDIST(u, v; x) is an edit distance in which:

- an insertion or deletion costs ε;
- a substitution costs ε, **unless x maps the two signs**, in which case it is free.

Here ε = 1/(len u + len v), so every distance lies between 0 and 1.

Examples from our training file:

- `nxl` → `nHl` ("wadi"). If x maps n→n, x→H and l→l, the distance is **0**. Without x→H, there is one paid substitution of 1/6, so the distance is **0.167**.
- `kbkb` → `kwkb` ("star"). With k→k and b→b but not b→w, the distance is 1/8 = **0.125**. If x also maps b→w, it is **0**. That is allowed, because b then has two readings, b and w.

This is why two readings per sign are allowed: in Hebrew spelling, w is sometimes a consonant and sometimes a vowel marker.

#### The objective and how it is optimised

MATCHER minimises **the sum of EDITDIST over the pairs in y**, subject to both constraints. It does so by block coordinate descent:

1. **Distances.** Compute EDITDIST for every lost–known pair, a full U × V table.
2. **Lexicon step (x fixed).** Pick the τ·min(U, V) cheapest pairs by **greedy competitive linking**: take pairs cheapest first, and skip any pair whose words are already taken. The paper uses this on Ugaritic.
3. **Alphabet step (y fixed).** For every sign pair (i, j), c<sub>ij</sub> is the substitution cost that the matched pairs would save if i were mapped to j. Choose the x that maximises Σ c<sub>ij</sub>x<sub>ij</sub>. This is a small linear program whose solutions are always whole numbers.
4. **Repeat** until the objective stops falling.

Each step can only lower the objective, so it stops, but only at a **local** optimum. MATCHER therefore restarts from many random alphabets and keeps the best run. **Everything about MATCHER's results turns on how often a random start reaches a good optimum.**

The paper's toy example (its Figure 1):

- Lost words `cat bat cart rat cab`, known words `23 1233 120 323 023`.
- With a→2, t→3, b→1, c→0 and so on, every matched pair has distance 0 except (`cat`, `23`).
- Once y pairs `cart`↔`1233` and `cab`↔`120`, the aligned substitutions recur, so c<sub>ij</sub> is large for exactly those, and the linear program maps them.

#### A worked iteration with our words

Every number below was produced by running our code (`bkk_matcher.py`: `random_alphabet`, `edit_counts`, `greedy_link`, `alignment_subs`, `alphabet_update`) on a toy of five cognate pairs:

| Ugaritic | `kbkb` | `nxl` | `mlk` | `ym` | `bt` |
|---|---|---|---|---|---|
| Hebrew | `kwkb` | `nHl` | `mlk` | `ym` | `byt` |
| Meaning | star | wadi | king | sea | house |

The alphabets are 8 Ugaritic signs (b k l m n t x y) and 9 Hebrew letters (H b k l m n t w y). So x has exactly max(8, 9) = **9** mappings, at most 2 per sign, and the lexicon step picks 5 pairs (τ = 1).

**Restart 88 (seed 1): the random start.** A 8 × 9 table of random weights, fed to the linear program, gives:

> x₁ = b→t, b→w, m→m, m→y, t→b, t→m, x→b, x→n, y→w

Only m→m and b→w are right; it does not even map k→k.

##### Iteration 1

**EDITDIST, one pair in full.** `kbkb` against `kwkb` under x₁ is a standard edit-distance table. Each cell is the cheapest of:

- the cell above + 1 (delete);
- the cell to the left + 1 (insert);
- the diagonal + 0 if x₁ maps the two letters, else + 1 (substitute).

| | – | k | w | k | b |
|---|---|---|---|---|---|
| **–** | 0 | 1 | 2 | 3 | 4 |
| **k** | 1 | 1 | 2 | 3 | 4 |
| **b** | 2 | 2 | **1** | 2 | 3 |
| **k** | 3 | 3 | 2 | 2 | 3 |
| **b** | 4 | 4 | 3 | 3 | **3** |

Count 3, so the distance is 3 / (4 + 4) = **0.375**. k–k is paid twice, because x₁ lacks k→k, and b–b is paid once. Only b–w is free: the bold 1 is where 1 + 0 was carried down the diagonal.

**A wrong pair that looks cheap.** `bt` against `kwkb`:

| | – | k | w | k | b |
|---|---|---|---|---|---|
| **–** | 0 | 1 | 2 | 3 | 4 |
| **b** | 1 | 1 | 1 | 2 | 3 |
| **t** | 2 | 2 | 2 | 2 | **2** |

Insert k, then b–w is free (b→w), insert k, then t–b is free (t→b). Count 2, distance 2/6 = **0.333**. The random mappings t→b and b→w happen to suit this wrong pair.

**All distances under x₁** (count / total length):

| | `kwkb` | `nHl` | `mlk` | `ym` | `byt` |
|---|---|---|---|---|---|
| `kbkb` | 3/8 = 0.375 | 0.571 | 0.571 | 0.667 | 3/7 = **0.429** |
| `nxl` | 0.571 | 3/6 = **0.500** | 0.500 | 0.600 | 0.500 |
| `mlk` | 0.571 | 0.500 | 2/6 = **0.333** | 0.400 | 0.500 |
| `ym` | 0.500 | 0.600 | 0.600 | 1/4 = **0.250** | 0.400 |
| `bt` | 2/6 = **0.333** | 0.600 | 0.600 | 0.250 | 0.600 |

**Lexicon step** (greedy competitive linking: go through the cells cheapest first, and take a pair if neither word is taken yet):

1. `ym`–`ym` 0.250.
2. `bt`–`ym` 0.250 is skipped, because `ym` is taken.
3. `mlk`–`mlk` 0.333.
4. `bt`–`kwkb` 0.333 (**wrong**).
5. `kbkb`–`kwkb` 0.375 is skipped, because `kwkb` is taken. The true pair loses to a wrong one.
6. The 0.400 cells are skipped, because `ym` and `mlk` are taken.
7. `kbkb`–`byt` 0.429 (**wrong**: its true partner is gone).
8. `nxl`–`nHl` 0.500.

The objective is 0.25 + 0.333 + 0.333 + 0.429 + 0.5 = **1.845**.

**Alphabet step.** Each matched pair adds its ε to every letter pair its best alignment lines up:

| Matched pair | ε | Lined up |
|---|---|---|
| `ym`–`ym` | 1/4 | m–m, y–y |
| `mlk`–`mlk` | 1/6 | m–m, l–l, k–k |
| `bt`–`kwkb` | 1/6 | b–w, t–b |
| `kbkb`–`byt` | 1/7 | k–y, b–b, b–t |
| `nxl`–`nHl` | 1/6 | n–n, x–H, l–l |

That gives:

- c<sub>mm</sub> = 0.417 and c<sub>ll</sub> = 0.333;
- c<sub>yy</sub> = 0.250;
- c<sub>bw</sub> = c<sub>kk</sub> = c<sub>nn</sub> = c<sub>tb</sub> = c<sub>xH</sub> = 0.167;
- c<sub>bb</sub> = c<sub>bt</sub> = c<sub>ky</sub> = 0.143.

The linear program keeps the 9 mappings with the largest total, at most 2 per sign. That is the 8 largest, plus one of the three tied at 0.143, which the solver resolves as b→b:

> x₂ = **b→b, b→w, k→k, l→l, m→m, n→n, t→b, x→H, y→y**

The right correspondences supported by the *right* pairs win. Only t→b, supported by the wrong pair, survives.

##### Iteration 2

Under x₂, `kbkb`–`kwkb` falls from 0.375 to **0**, `nxl`–`nHl` and the identical pairs to 0, and `bt`–`byt` from 0.600 to 2/5 = 0.400. It still pays t–t, because x₂ has t→b, not t→t. Greedy linking now picks all five true pairs, and the objective is **0.400**. Alignment `bt`–`byt` lines up b–b and t–t (ε = 1/5), so c<sub>tt</sub> = 0.2 and c<sub>tb</sub> = 0:

> x₃ = b→b, b→w, k→k, l→l, m→m, n→n, **t→t**, x→H, y→y

##### Iteration 3 and stop

`bt`–`byt` table under x₃:

| | – | b | y | t |
|---|---|---|---|---|
| **–** | 0 | 1 | 2 | 3 |
| **b** | 1 | 0 | 1 | 2 |
| **t** | 2 | 1 | 1 | **1** |

Count 1: insert y, the vowel letter Hebrew writes in *bayit*. Distance 1/5 = **0.2**, and the objective is 0.2. Iteration 4 gives the same pairs and objective, so descent stops and returns x₃.

##### Over all 200 restarts of this toy

Only **9 of 200** reach the best objective, 0.2. The most common endings are 0.325 (25 restarts) and 0.783 (23); many end with every pair wrong. For example, restart 99 starts with 5 wrong pairs and stops after 3 iterations with all 5 still wrong. This is the same 9–13 in 200 we see on real Ugaritic, and it is why the restart budget matters.

**How a bad start goes wrong.** With 23–30 signs, a random alphabet usually gets almost nothing right. The cheapest pairs are then mostly wrong pairs that happen to share mapped letters, and the alphabet step learns the mappings those wrong pairs support. The result is a self-consistent wrong solution, a local optimum that descent cannot leave. On clean Ugaritic only 9–13 of 200 restarts avoid this (section 6.7).

**Scoring.** After training, each scored word is ranked against all 39,451 Hebrew forms by EDITDIST under the final alphabet. An unseen word with the same b→w change benefits, because the mapping, not the word, was learned.

#### An example of what it learns

The best restart for seed 1 at zero corruption made 30 sign mappings.

- 21 are identities: the same Latin letter on both sides. MATCHER found these without being told the letters are shared.
- The other 9 are `& > s`, `* > z`, `Z > S`, `i > a`, `m > t`, `r > y`, `t > h`, `v > $` and `x > H`.
- Started from the identity alphabet on the full lexicon, it also learned Ugaritic **d → Hebrew z**, the real correspondence of Ugaritic ḏ with Hebrew z.

#### Implementation details

**What follows the paper exactly:**

- **Edit distance**: insertions, deletions and unmapped substitutions cost 1, mapped substitutions cost 0, and the total is divided by (len u + len v). It is vectorised in numpy over all pairs at once. `alignment_subs` backtracks one best alignment per matched pair to build c<sub>ij</sub>.
- **Lexicon step**: greedy competitive linking (`greedy_link`) by default. `--matching hungarian` is available when τ = 1.
- **Alphabet step**: SciPy `linprog` (the HiGHS solver), with row and column sums ≤ 2 and Σx = max(I, J). In full:

  > maximise Σ<sub>i,j</sub> c<sub>ij</sub> x<sub>ij</sub>, subject to Σ<sub>j</sub> x<sub>ij</sub> ≤ 2 for every lost sign i; Σ<sub>i</sub> x<sub>ij</sub> ≤ 2 for every known letter j; Σ<sub>i,j</sub> x<sub>ij</sub> = max(I, J); and 0 ≤ x<sub>ij</sub> ≤ 1.

  - **Why it lowers the objective.** With the pairs and their alignments held fixed, the cost is the indels plus ε for every lined-up letter pair that x does not map. Mapping (i, j) saves exactly c<sub>ij</sub>, so maximising Σ c<sub>ij</sub> x<sub>ij</sub> minimises the cost. The next distance step re-optimises the alignments, which can only lower it further.
  - **Why the answer is 0/1 without forcing it.** It is a flow problem. The source sends up to 2 units to each lost sign; each sign sends up to 1 unit to each known letter; each letter sends up to 2 units to the sink; and exactly max(I, J) units flow in all. Flow problems with whole-number capacities have whole-number optimal solutions, so the solver returns 0s and 1s. The code rounds at 0.5 only to clean floating-point noise.
  - **Size.** The problem has I × J variables: 72 in the toy and about 690 on clean Ugaritic (30 × 23). It solves in milliseconds.
  - **The same program makes the random start**, with uniform random numbers in place of c.
- **Random starts**: each start solves the same linear program with random weights, so every starting alphabet already satisfies the constraints. Restart *r* draws an I × J matrix of uniform random numbers and keeps the max(I, J) mappings with the largest total weight, at most 2 per sign. That is the only randomness in MATCHER.
- **Each alphabet step rebuilds x from scratch** from c<sub>ij</sub> (`descend`). The previous x matters only through the alignments it chose. If fewer than max(I, J) sign pairs have c<sub>ij</sub> > 0, the rest of the mappings are filled with zero-weight pairs, which never help any word.
- **Stopping**: descent stops when the objective improves by 10<sup>−12</sup> or less. The best restart is the lowest objective, with ties going to the lower restart number.

**Determinism.** Restart *r* draws from `numpy.random.default_rng([seed, r])`, so the result does not depend on the number of workers. The PACE runs reproduced the laptop runs to the last digit.

**Choices the paper does not fix:**

| Choice | What we did | Why |
|---|---|---|
| τ | τ·min(U, V) = the number of training pairs (221 on Ugaritic noiseless, so τ = 1) | It is the same oracle count NeuroDecipher is told (D19), so both get the same help |
| Restarts | **200 per run**, fixed across every cell (D10) | On clean Ugaritic noiseless, every seed had 9–13 of its 200 restarts land in the good optimum. Berg-Kirkpatrick and Klein (2013) show that restart count alone moves results, so it must be fixed |
| Ranking | Each scored word is ranked against the **whole pool by EDITDIST under the learned alphabet**. Ties are broken by length difference, then alphabetically. The matching y is **not** used for ranking | The harness scores ranked lists. y is still reported, as **training matching accuracy** (the paper's own metric) |
| Very unequal alphabets | The cap of 2 stays unless max(I, J) > 2·min(I, J). Then only the smaller alphabet's cap rises, to ⌈max/size⌉ (`caps()`) | One-to-many relabelling at 75% grows Ugaritic to 50 signs against 23 Hebrew letters. 50 mappings at 2 per letter cannot fit (23 × 2 = 46), so the paper's linear program had no solution. This affects that one cell only |
| Signs not seen in training | They map to nothing, so they always cost ε | Scoring words can contain signs the training file lacks |

### 3.3 Edit distance (the untrained reference)

- **How it works**: the Levenshtein distance from the lost word to every known word, which ranks the pool. Ties are broken by length difference, then alphabetically. It uses rapidfuzz (D46).
- **Training**: none. It is not trained, so the noisy and noiseless versions and every size cell score the same (0.564 on Ugaritic, 0.156 on Gothic).
- **What it measures**: how much of a task is plain spelling similarity. It reads Latin transliterations directly, so on Ugaritic–Hebrew, where many cognates are spelled almost alike, it is strong.
- **A bug we found**: NeuroDecipher's bundled `editdistance` package silently charges 2 for a substitution. We use a standard implementation and rescored the earlier runs (`scripts/rescore_edit.py`).

### 3.4 Segmentation: running text as a list of chunks (Colin)

NeuroDecipher reads a list of words and cannot read unbroken text. The front-end (`harness/text_wordlist.py`) turns a segmentation level into a word list it can read:

1. **Remove boundaries.** Remove a share of the spaces in the running text at random (the seed picks which). Line breaks stay, so a chunk never runs across two lines of a tablet or two Gothic sentences. The pieces left are **chunks**: with one of two spaces removed, the line `A B C` might become the chunks `AB` and `C`.
2. **One item per distinct chunk.** Each distinct chunk string becomes one lost "word". Its gold is the union of the gold of every token inside every copy of that chunk.
3. **Train NeuroDecipher on that list, unchanged.** It is told how many chunk types contain a cognate (the oracle count, as elsewhere), and its schedule is sized to that number (`--inc auto`).
4. **Score every gold token.** A token takes the ranking of its chunk.
   - **Chunk-initial (the headline)**: the token counts only if it starts its chunk. This is as close as a word list can come to Luo et al. (2021)'s rule that the predicted span must start at the word.
   - **Any position**: the token counts wherever it sits in the chunk.
   - The denominator is always every gold token (11,409 or 5,099), so it does not change with the level. A token that does not start its chunk is a miss under the headline rule. `initial_share`, the share of tokens that start a chunk, is the most the headline rule can score.
5. **Edit distance** ranks the same chunks against the same pool, and is scored the same way.

There are two training lists per text:

- **All chunks** (`uga_text`, `got_text_lemma`): every chunk type, most of which hold no cognate. This is the noisy setting: 1,176 of the 5,291 Ugaritic types have a cognate at full spacing, and 455 of the 8,694 Gothic types.
- **Gold chunks** (`uga_text_gold`, `got_text_lemma_gold`): only the chunk types that contain a cognate. This is the noiseless setting. The score cannot change, since the types left out hold no gold token. Edit distance does not train, so it scores the same on both lists.

**The old stand-in (superseded).** Before this front-end existed, the axis was run with an edit-distance **span matcher** (`results/segmentation_ref/`). For every start position and span of 2–8 letters it found the nearest known words, ranked by distance per letter. It searched spans, so it never needed boundaries, and it only bounded how little the axis could matter (section 6.6).

---

## 4. The corruptions

Every corruption is applied to the **lost side only**, under these rules:

- **Same input for every method.** It is applied to the training and scoring files alike, and every method's run of a cell uses the same corruption seed, so the three methods see identical inputs.
- **No leaked answers.** It is applied to **every** lost word, not just the scored ones, so it does not reveal which words have a cognate.
- **Erased words.** A word erased completely is dropped from the lost side, and its gold still counts as a miss.

| Axis | Cells | What it does | Example (`kbkb`) |
|---|---|---|---|
| **Sign values** | `sign_bijective_1.0` | Every sign gets a fresh name. No information is lost: this is the control | `kbkb` → `QXQX` |
| | `sign_many_to_one_{0.25,0.5,0.75}` | That share of signs is merged in pairs, so two signs share one label. Information is lost, and some words collide | k and g → `Q`: `kbkb` and `gbgb` look alike |
| | `sign_one_to_many_{0.25,0.5,0.75}` | That share of signs is split into two variants (allographs), chosen at random each time the sign occurs | `kbkb` → `Q₁XQ₂X` |
| **Damage** | `{contiguous,edge,uniform}_{marked,unmarked}_{rate}` | That share of each word's signs is damaged. **Contiguous**: one run anywhere in the word. **Edge**: a run at the start or end. **Uniform**: signs at random. **Marked**: a gap sign `░` stands where the sign was, as an epigrapher writes it. **Unmarked**: silently deleted, so the word gets shorter | contiguous marked 50%: `k░░b`; unmarked: `kb` |
| **Size** | `size_{0.5,0.25,0.1,0.05}` | Keep that share of the **training** words at random; the scoring is unchanged | Ugaritic keeps 110, 55, 22 and 11 pairs |
| | `size_text_{...}` (Gothic) | Thin the Gothic **running text** instead. Frequent words survive, so more pairs are kept | 201, 155, 101 and 71 of 250 pairs |
| **Relatedness** | `known_{pgmc,ang,non,fin}` | Swap the known language | Gothic against Proto-Germanic, Old English, Old Norse, Finnish |
| **Segmentation** | `seg_ratio_{1.0,0.75,0.5,0.25,0.0}` | Keep that share of the spaces in running text; line breaks stay. The level that also removes line breaks gives chunks of thousands of letters and is not run: it counts as a level the method fails | `A B C` → `AB C` |

Damage levels are 5, 10, 15, 20, 30 and 50% for contiguous marked, and 10, 20, 30 and 50% for the rest (D21, D44). The 5% and 15% levels were added around the cliff found in the pilot.

**Share of words changed.** The tables show `words changed`, the share of lost words that the corruption actually altered.

- Damage is applied per word with rounding, so short words often escape. Contiguous marked at 5% changes only 19% of Ugaritic words, and at 10% it changes 38%.
- Sign relabelling changes every word (1.00).
- For segmentation it is the share of gold tokens that no longer stand as a chunk of their own: 0.35, 0.62, 0.83 and 0.98 of Ugaritic tokens at 75, 50, 25 and 0% of spaces kept.

---

## 5. How the runs were done

### 5.1 The team split (D42)

The grid was 820 NeuroDecipher runs. We left out the 225 Gothic noisy runs (D43): Gothic noisy is at the floor even at zero corruption (0.075). That left **595 runs**, split **by seed**:

| Seed | Owner | Runs of that seed | GPU-hours | GPUs it ran on |
|---|---|---|---|---|
| 1 | Ting Ya | 119 | 12.5 | A40 82, RTX 6000 37 |
| 2 | Vivek | 119 | 17.8 | V100 117, A40 2 |
| 3 | Colin (run by Vivek on PACE) | 119 | 12.2 | L40S 44, RTX 6000 42, V100 32, A40 1 |
| 4 | Soham | 119 | 12.3 | A40 119 |
| 5 | Dealt out in turn across the four | 119 | 12.2 | A40 59, V100 33, L40S 17, RTX 6000 10 |

- **Why split by seed.** If one person's GPUs behave differently, the difference lands on every cell alike instead of distorting one curve. And if one share is late, every curve still has its other seeds.
- **Shares.** Each person's share was 148 or 149 runs: their own seed, plus a quarter of seed 5.
- **Total.** With the 25 zero-corruption runs, there are **620 NeuroDecipher runs and 71.9 GPU-hours** on PACE-ICE:

  | GPU | Runs |
  |---|---|
  | A40 | 273 |
  | V100 | 197 |
  | RTX 6000 | 89 |
  | L40S | 61 |

- **Run length.** The median run took 1.9 minutes on Ugaritic noiseless, 16.8 on Ugaritic noisy, 1.8 on Gothic noiseless and 1.7 in relatedness. Noisy runs are slower because the flow problem is 735 × 4,021 instead of 221 × 303.
- **What each NeuroDecipher run also produced**: the edit-distance score for the same corrupted files.

### 5.2 Seeds

Every cell has five seeds, and a seed sets both the corruption draw and the model's initialisation. We report the **mean with a 95% interval** (t-based, n = 5), the **median**, and the **min–max**.

### 5.3 The MATCHER runs (Vivek)

**The grid.** 190 runs: the twin of every Ugaritic noiseless NeuroDecipher run. Each twin has the same files, corruption and seed, so `harness.cli corrupt` produces identical run directories.

| Sweep | Cells | Runs |
|---|---|---|
| Zero corruption | 1 | 5 |
| Sign values | 7 | 35 |
| Damage | 26 | 130 |
| Size | 4 | 20 |
| **Total** | 38 | **190** |

**Running.**

- Runs used PACE CPU nodes (`coc-cpu`, 8 cores), at a mean of **37 seconds** a run (about 2 hours of 8-core time in all).
- **Why CPU, not GPU.** MATCHER has no neural network: it is NumPy edit distances, a small linear program in SciPy (HiGHS, CPU only), and greedy linking, which is a sequential loop. The linear program has about 690 variables and solves in milliseconds, so moving data to a GPU would cost more than it saves. The parallel part is the 200 independent restarts, which spread across the 8 cores (`--workers`, with the same result for any number of workers). At 37 seconds a run there was nothing to speed up, and the scarce GPU hours went to NeuroDecipher (121 GPU-hours).
- All 190 carry `bkk_version` 988f37a1 and `code_version` a562d3c2.
- Results are in `results/bkk/<sweep>/<the NeuroDecipher run name>/`.

**A failure during the sweep.** The first batch failed on all five seeds of `sign_one_to_many_0.75`: the linear program had no solution (section 3.2). We added `caps()` and reran the 55 runs finished by then (`FORCE=1`). Their results were identical.

**Not run, and why.** On these settings, MATCHER's random-restart search does not find the good optimum:

- **Ugaritic noisy** (τ = 0.30). 200 restarts reach an objective of 19.2 at best (A@1 0.001). Descent from the identity alphabet reaches **6.9**, with 92% of its matches right. So the good optimum exists, and the objective prefers it; random restarts just miss it. A run would also take about 26 minutes.
- **Gothic noiseless.** 2,000 restarts reach 59.8 at best (A@1 0.037; NeuroDecipher scores 0.329 here), against **49.6** from the identity alphabet. The five best restarts are all between 59.8 and 61.1, so a bigger budget is unlikely to help. A likely cause is the alphabets: 24 Gothic signs against 37 Old Norse letters, with many accented vowels.
- **Gothic noisy, Gothic size and relatedness** inherit the Gothic failure.

Starting from the identity alphabet would hand MATCHER the answer, so we used it only as this check. **The way to say it:** a search failure at a fixed budget, not a measured inability to decipher Gothic.

### 5.4 Collapsed runs: the rule (D48)

Some NeuroDecipher runs land near zero while other seeds of the same cell succeed. We fixed the rule **before seeds 3 and 4 were in**:

- **Keep every run**: no reruns and no replacement seeds. Collapsed runs stay in every mean.
- **Count a run as collapsed** if its A@1 is below a third of its cell's median, in cells whose median is at least 0.10. Below that a cell is near the floor, and a collapse cannot be told apart from the curve.
- **A claim that one cell beats another must also hold for the median.**

### 5.5 The segmentation runs (Colin)

**The grid** (`slurm/segmentation_grid.tsv`, 80 rows at five seeds):

| Version | Training list | Spaces kept | Rows |
|---|---|---|---|
| `uga_text` | All chunks | 100, 75, 50, 25, 0% | 25 |
| `got_text_lemma` | All chunks | 100% only | 5 |
| `uga_text_gold` | Gold chunks | 100, 75, 50, 25, 0% | 25 |
| `got_text_lemma_gold` | Gold chunks | 100, 75, 50, 25, 0% | 25 |

- Gothic all-chunks runs only at full spacing. It scores at chance there (0.002), because 455 cognate types sit among 8,694. Lower levels would only add noise, so that cell is the floor.
- **On main now: 45 runs**, seeds 1–3 of every row except Gothic gold at 0%, which has no results yet. Seeds 4 and 5 are held back until 1–3 have been checked (`segmentation_runs.py submit --max-seed 5`).

**Running.**

- The runs used PACE-ICE GPUs (V100 27, RTX 6000 16, A40 2), 48.8 GPU-hours in all.
- Chunk lists are longer than the word lists, so a run takes 6 minutes (Gothic gold chunks, full spacing) to about 2 hours (25% of spaces kept).
- All 45 carry `code_version` a562d3c2 (the same NeuroDecipher code as the team split) and `segmentation_version` 51fb53ad (the front-end, its job script and grid).
- Results are in `results/segmentation/<version>_<cell>_seed<N>/`. `words.tsv.gz` there has one row per gold token, with the rank each method gave it.

---

## 6. Results

The cell names follow section 4. **ND** is NeuroDecipher.

- **ND A@1** is the mean ± the 95% interval half-width.
- **MATCHER A@1** is the mean, with the sd in brackets.
- **Edit** is the edit distance. It is deterministic given the corrupted files, so it needs no interval.

### 6.1 Zero corruption

| Version | Train pairs | Scored | Pool | ND A@1 | ND median | ND min–max | ND A@10 | ND MRR | Edit A@1 | Edit A@10 | MATCHER A@1 | MATCHER A@10 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Ugaritic noisy | 221 | 2,182 | 39,451 | 0.490 ± 0.118 | 0.499 | 0.349–0.614 | 0.669 | 0.546 | 0.564 | 0.731 | – | – |
| Ugaritic noiseless | 221 | 2,182 | 39,451 | **0.683** ± 0.017 | 0.688 | 0.668–0.698 | 0.826 | 0.732 | 0.564 | 0.731 | 0.627 (0.021) | 0.864 |
| Gothic noisy | 250 | 866 | 4,637 | 0.075 ± 0.025 | 0.065 | 0.059–0.099 | 0.185 | 0.105 | 0.156 | 0.396 | – | – |
| Gothic noiseless | 250 | 866 | 4,637 | **0.329** ± 0.043 | 0.322 | 0.283–0.378 | 0.521 | 0.389 | 0.156 | 0.396 | – | – |
| Gothic 866-pair reference | 866 | 866 | 1,093 | 0.524 ± 0.008 | 0.523 | 0.518–0.536 | 0.655 | 0.564 | 0.264 | 0.566 | – | – |

What this shows:

- **Noise words in training are expensive.** They cost 0.19 A@1 on Ugaritic and 0.25 on Gothic. With them, the untrained edit distance **beats** NeuroDecipher on both pairs (0.564 against 0.490, and 0.156 against 0.075).
- **Without noise, NeuroDecipher leads**: by 0.12 on Ugaritic, and by a factor of two on Gothic.
- **Noise also makes training unstable.** Ugaritic noisy seeds range from 0.349 to 0.614; noiseless seeds range only from 0.668 to 0.698.
- **Gothic is harder than Ugaritic for every method.** Gothic and Old Norse are spelled less alike (edit distance 0.156 against 0.564), and NeuroDecipher has fewer clean signals to learn from.
- **MATCHER sits between the other two** on clean Ugaritic: below NeuroDecipher, above edit distance. Its A@10 is the best of all three (0.864).

### 6.2 Sign values

**Ugaritic noiseless, all three methods:**

| Cell | ND A@1 | ND median | ND min–max | ND A@10 | MATCHER A@1 | MATCHER A@10 | Edit A@1 |
|---|---|---|---|---|---|---|---|
| clean | 0.683 ± 0.017 | 0.688 | 0.668–0.698 | 0.826 | 0.627 (0.021) | 0.864 | 0.564 |
| bijective (all renamed) | 0.672 ± 0.018 | 0.670 | 0.655–0.696 | 0.824 | **0.627 (0.021)** | 0.864 | **0.001** |
| many-to-one 25% | 0.623 ± 0.017 | 0.625 | 0.603–0.639 | 0.800 | 0.458 (0.154) | 0.734 | 0.001 |
| many-to-one 50% | 0.551 ± 0.031 | 0.549 | 0.519–0.590 | 0.773 | 0.526 (0.043) | 0.801 | 0.001 |
| many-to-one 75% | 0.477 ± 0.042 | 0.470 | 0.443–0.525 | 0.728 | 0.359 (0.183) | 0.620 | 0.001 |
| one-to-many 25% | 0.680 ± 0.015 | 0.684 | 0.660–0.690 | 0.821 | 0.624 (0.038) | 0.860 | 0.001 |
| one-to-many 50% | 0.646 ± 0.030 | 0.648 | 0.618–0.674 | 0.797 | 0.482 (0.227) | 0.712 | 0.001 |
| one-to-many 75% | 0.649 ± 0.022 | 0.652 | 0.621–0.668 | 0.798 | 0.504 (0.206) | 0.738 | 0.001 |

**Ugaritic noisy and Gothic noiseless (NeuroDecipher):**

| Cell | Ugaritic noisy A@1 | median | min–max | Gothic noiseless A@1 | median | min–max |
|---|---|---|---|---|---|---|
| clean | 0.490 ± 0.118 | 0.499 | 0.349–0.614 | 0.329 ± 0.043 | 0.322 | 0.283–0.378 |
| bijective | 0.490 ± 0.118 | 0.499 | 0.349–0.614 | 0.283 ± 0.178 | 0.341 | **0.028**–0.374 |
| many-to-one 25% | 0.247 ± 0.159 | 0.293 | 0.022–0.325 | 0.074 ± 0.148 | 0.015 | 0.000–0.281 |
| many-to-one 50% | 0.076 ± 0.068 | 0.065 | 0.015–0.136 | 0.101 ± 0.130 | 0.061 | 0.007–0.219 |
| many-to-one 75% | 0.031 ± 0.063 | 0.011 | 0.004–0.121 | 0.061 ± 0.099 | 0.017 | 0.005–0.196 |
| one-to-many 25% | 0.437 ± 0.070 | 0.426 | 0.383–0.532 | 0.159 ± 0.180 | 0.129 | 0.022–0.321 |
| one-to-many 50% | 0.308 ± 0.152 | 0.245 | 0.211–0.512 | 0.132 ± 0.166 | 0.100 | 0.006–0.304 |
| one-to-many 75% | 0.207 ± 0.140 | 0.177 | 0.099–0.398 | 0.173 ± 0.120 | 0.176 | 0.018–0.278 |

Edit distance scores 0.001 (Ugaritic) or 0.002 (Gothic) in every sign cell.

How to explain it:

1. **Relabelling is free for alphabet learners.**
   - MATCHER compares only *whether* two signs are the same, never what they are called. A consistent renaming therefore changes nothing it computes: same best restart, same objective to six decimals, on every seed. This doubles as a check that the implementation is right.
   - NeuroDecipher learns a separate embedding per sign, so it is unaffected too. On noisy Ugaritic it is bit-for-bit identical (0.490); on noiseless the difference of 0.011 is within seed noise.
   - Edit distance compares spellings, so once the names differ it has nothing to go on.
     - In **every** sign cell, every Ugaritic sign gets a fresh label from Unicode's private-use area (`corruption.py`, `PUA_START`). The fraction only sets how many signs are also merged or split. So no Ugaritic label ever equals a Hebrew letter.
     - With no shared characters, every position costs, and Levenshtein(a, b) = max(len a, len b). For example, `kbkb` → `QXQX` is 4 from `kwkb` and 4 from every other Hebrew word of up to 4 letters.
     - The ranking is therefore decided by the tie-breaks alone: words of the same length first, then alphabetical. That is why A@1 is 0.001: barely above chance, and only because length is still informative.
     - Its 0.564 on clean data is borrowed: the shared Latin transliteration acts as a free, correct alphabet (k = k, b = b). A real undeciphered script has no such shared labels, so the relabelled cell is the realistic one for it.
2. **Merging hurts more than splitting.**
   - A merge destroys information: two signs become indistinguishable, and some words collide.
   - A split only adds variants that a learner can map back together.
   - For NeuroDecipher at 75%: merge 0.477, split 0.649.
3. **MATCHER becomes unstable under distortion.** Its sd reaches 0.23, because the restarts find the good optimum less reliably when the alphabets are distorted. Seed by seed it either finds it or does not.
4. **Noise and Gothic amplify everything.** A 25% merge halves NeuroDecipher on noisy Ugaritic (0.490 → 0.247), and on Gothic it drops to a median of 0.015. Most of the very wide intervals on Gothic come from collapsed seeds. The bijective control has one seed at 0.028 against a median of 0.341 (section 6.8).

### 6.3 Damage

**Ugaritic noiseless, all three methods** (the central result):

| Cell | Words changed | ND A@1 | ND median | ND min–max | ND A@10 | MATCHER A@1 | MATCHER A@10 | Edit A@1 | Edit A@10 |
|---|---|---|---|---|---|---|---|---|---|
| clean | 0.00 | 0.683 ± 0.017 | 0.688 | 0.668–0.698 | 0.826 | 0.627 (0.021) | 0.864 | 0.564 | 0.731 |
| contiguous marked 5% | 0.19 | 0.599 ± 0.008 | 0.599 | 0.589–0.606 | 0.791 | 0.506 (0.034) | 0.757 | 0.502 | 0.702 |
| contiguous marked 10% | 0.38 | 0.408 ± 0.283 | **0.499** | **0.000**–0.524 | 0.592 | 0.344 (0.134) | 0.576 | 0.439 | 0.670 |
| contiguous marked 15% | 0.57 | 0.427 ± 0.021 | 0.423 | 0.412–0.455 | 0.724 | 0.156 (0.101) | 0.340 | 0.377 | 0.641 |
| contiguous marked 20% | 0.75 | 0.351 ± 0.019 | 0.349 | 0.331–0.375 | 0.691 | **0.048** (0.019) | 0.136 | 0.315 | 0.615 |
| contiguous marked 30% | 0.94 | 0.201 ± 0.017 | 0.208 | 0.176–0.209 | 0.531 | 0.013 (0.007) | 0.040 | 0.196 | 0.540 |
| contiguous marked 50% | 1.00 | 0.020 ± 0.018 | 0.019 | 0.004–0.035 | 0.064 | 0.001 (0.002) | 0.006 | 0.048 | 0.281 |
| contiguous unmarked 10% | 0.38 | 0.356 ± 0.036 | 0.357 | 0.328–0.396 | 0.523 | 0.130 (0.130) | 0.301 | 0.355 | 0.474 |
| contiguous unmarked 20% | 0.75 | 0.105 ± 0.073 | 0.125 | 0.001–0.140 | 0.214 | 0.007 (0.007) | 0.034 | 0.146 | 0.213 |
| contiguous unmarked 30% | 0.94 | 0.001 ± 0.001 | 0.000 | 0.000–0.003 | 0.004 | 0.001 (0.001) | 0.008 | 0.036 | 0.061 |
| contiguous unmarked 50% | 1.00 | 0.002 ± 0.002 | 0.001 | 0.000–0.004 | 0.004 | 0.000 (0.000) | 0.003 | 0.000 | 0.011 |
| edge marked 10% | 0.39 | 0.478 ± 0.027 | 0.478 | 0.457–0.509 | 0.730 | 0.343 (0.152) | 0.540 | 0.431 | 0.664 |
| edge marked 20% | 0.76 | 0.332 ± 0.012 | 0.328 | 0.324–0.344 | 0.665 | 0.054 (0.064) | 0.129 | 0.297 | 0.607 |
| edge marked 30% | 0.94 | 0.193 ± 0.014 | 0.191 | 0.179–0.208 | 0.526 | 0.022 (0.009) | 0.065 | 0.183 | 0.533 |
| edge marked 50% | 1.00 | 0.016 ± 0.022 | 0.012 | 0.004–0.047 | 0.056 | 0.001 (0.001) | 0.004 | 0.048 | 0.284 |
| edge unmarked 10% | 0.39 | 0.363 ± 0.030 | 0.374 | 0.329–0.385 | 0.571 | 0.215 (0.170) | 0.412 | 0.349 | 0.462 |
| edge unmarked 20% | 0.76 | 0.124 ± 0.085 | 0.151 | 0.003–0.163 | 0.284 | 0.003 (0.003) | 0.013 | 0.137 | 0.201 |
| edge unmarked 30% | 0.94 | 0.035 ± 0.046 | 0.025 | 0.001–0.078 | 0.092 | 0.000 (0.000) | 0.006 | 0.035 | 0.059 |
| edge unmarked 50% | 1.00 | 0.002 ± 0.002 | 0.002 | 0.000–0.005 | 0.005 | 0.000 (0.000) | 0.002 | 0.000 | 0.010 |
| uniform marked 10% | 0.33 | 0.499 ± 0.026 | 0.495 | 0.476–0.523 | 0.714 | 0.400 (0.030) | 0.642 | 0.442 | 0.660 |
| uniform marked 20% | 0.56 | 0.373 ± 0.013 | 0.372 | 0.356–0.384 | 0.617 | 0.146 (0.112) | 0.283 | 0.337 | 0.582 |
| uniform marked 30% | 0.73 | 0.241 ± 0.018 | 0.242 | 0.226–0.261 | 0.454 | 0.030 (0.015) | 0.087 | 0.247 | 0.493 |
| uniform marked 50% | 0.91 | 0.086 ± 0.024 | 0.085 | 0.061–0.111 | 0.210 | 0.002 (0.002) | 0.009 | 0.114 | 0.308 |
| uniform unmarked 10% | 0.33 | 0.400 ± 0.023 | 0.402 | 0.379–0.427 | 0.562 | 0.254 (0.138) | 0.487 | 0.382 | 0.502 |
| uniform unmarked 20% | 0.56 | 0.233 ± 0.013 | 0.231 | 0.222–0.246 | 0.374 | 0.063 (0.053) | 0.169 | 0.249 | 0.333 |
| uniform unmarked 30% | 0.73 | 0.024 ± 0.060 | 0.002 | 0.001–0.110 | 0.046 | 0.003 (0.007) | 0.016 | 0.155 | 0.213 |
| uniform unmarked 50% | 0.91 | 0.001 ± 0.001 | 0.001 | 0.000–0.003 | 0.002 | 0.001 (0.001) | 0.004 | 0.050 | 0.073 |

**Ugaritic noisy (NeuroDecipher)** — the same cells with noise words in training. Edit distance is identical to the noiseless table, because it ignores training:

| Cell | ND A@1 | median | min–max | Edit A@1 |
|---|---|---|---|---|
| clean | 0.490 ± 0.118 | 0.499 | 0.349–0.614 | 0.564 |
| contiguous marked 5% | 0.335 ± 0.145 | 0.353 | 0.140–0.445 | 0.502 |
| contiguous marked 10% | 0.160 ± 0.132 | 0.213 | 0.044–0.250 | 0.439 |
| contiguous marked 15% | **0.043** ± 0.043 | 0.042 | 0.008–0.087 | **0.377** |
| contiguous marked 20% | 0.028 ± 0.039 | 0.011 | 0.002–0.073 | 0.315 |
| contiguous marked 30% | 0.005 ± 0.009 | 0.002 | 0.000–0.017 | 0.196 |
| contiguous marked 50% | 0.001 ± 0.001 | 0.000 | 0.000–0.001 | 0.048 |
| contiguous unmarked 10% | 0.026 ± 0.022 | 0.028 | 0.005–0.044 | 0.355 |
| contiguous unmarked 20% | 0.001 ± 0.001 | 0.001 | 0.000–0.002 | 0.146 |
| edge marked 10% | 0.090 ± 0.074 | 0.073 | 0.025–0.177 | 0.431 |
| edge marked 20% | 0.045 ± 0.039 | 0.027 | 0.018–0.086 | 0.297 |
| edge unmarked 10% | 0.110 ± 0.165 | 0.036 | 0.007–0.309 | 0.349 |
| uniform marked 10% | 0.177 ± 0.143 | 0.149 | 0.063–0.369 | 0.442 |
| uniform marked 20% | 0.060 ± 0.047 | 0.057 | 0.009–0.113 | 0.337 |
| uniform marked 30% | 0.018 ± 0.012 | 0.018 | 0.005–0.029 | 0.247 |
| uniform unmarked 10% | 0.049 ± 0.071 | 0.033 | 0.006–0.148 | 0.382 |

The remaining noisy cells (unmarked at 20% and above, and every 50% cell) are all at 0.006 or below.

**Gothic noiseless (NeuroDecipher):**

| Cell | Words changed | ND A@1 | median | min–max | ND A@10 | Edit A@1 | Edit A@10 |
|---|---|---|---|---|---|---|---|
| clean | 0.00 | 0.329 ± 0.043 | 0.322 | 0.283–0.378 | 0.521 | 0.156 | 0.396 |
| contiguous marked 5% | 0.32 | 0.187 ± 0.150 | 0.217 | 0.002–0.296 | 0.324 | 0.144 | 0.375 |
| contiguous marked 10% | 0.62 | 0.153 ± 0.134 | 0.195 | 0.005–0.256 | 0.288 | 0.132 | 0.351 |
| contiguous marked 15% | 0.85 | 0.067 ± 0.074 | 0.046 | 0.005–0.133 | 0.150 | 0.121 | 0.332 |
| contiguous marked 20% | 0.95 | 0.027 ± 0.024 | 0.029 | 0.000–0.047 | 0.064 | 0.109 | 0.308 |
| contiguous marked 30% | 1.00 | 0.016 ± 0.007 | 0.013 | 0.010–0.022 | 0.042 | 0.083 | 0.267 |
| contiguous marked 50% | 1.00 | 0.011 ± 0.007 | 0.009 | 0.006–0.020 | 0.033 | 0.042 | 0.154 |
| contiguous unmarked 10% | 0.62 | 0.061 ± 0.049 | 0.053 | 0.027–0.126 | 0.146 | 0.105 | 0.313 |
| contiguous unmarked 20% | 0.95 | 0.011 ± 0.011 | 0.010 | 0.002–0.023 | 0.035 | 0.062 | 0.213 |
| edge marked 10% | 0.63 | 0.103 ± 0.088 | 0.112 | 0.020–0.209 | 0.214 | 0.145 | 0.358 |
| edge marked 20% | 0.96 | 0.068 ± 0.048 | 0.076 | 0.027–0.122 | 0.150 | 0.118 | 0.325 |
| edge unmarked 10% | 0.63 | 0.092 ± 0.119 | 0.058 | 0.002–0.222 | 0.171 | 0.118 | 0.321 |
| edge unmarked 20% | 0.96 | 0.018 ± 0.011 | 0.021 | 0.007–0.029 | 0.042 | 0.077 | 0.251 |
| uniform marked 10% | 0.46 | 0.100 ± 0.147 | 0.039 | 0.000–0.276 | 0.193 | 0.133 | 0.351 |
| uniform marked 20% | 0.73 | 0.031 ± 0.040 | 0.024 | 0.001–0.080 | 0.080 | 0.109 | 0.313 |
| uniform unmarked 10% | 0.46 | 0.184 ± 0.068 | 0.185 | 0.104–0.244 | 0.330 | 0.114 | 0.309 |
| uniform unmarked 20% | 0.73 | 0.042 ± 0.066 | 0.027 | 0.001–0.134 | 0.094 | 0.079 | 0.240 |

All Gothic cells at 30% and 50% are at 0.016 or below for NeuroDecipher. Gothic words are longer, so a given rate changes more of them: 5% already changes 32% of words, against 19% on Ugaritic.

How to explain it:

1. **With a clean training file, NeuroDecipher tracks edit distance instead of staying above it.**
   - The clean lead of 0.12 shrinks to about 0.04 at 20% marked damage (0.351 against 0.315), and to 0.005 at 30% (0.201 against 0.196).
   - Under heavy or unmarked damage it is level or below: at uniform unmarked 30%, the median is 0.002 against 0.155.
   - Whatever NeuroDecipher learns adds little once words are damaged.
2. **MATCHER is the most fragile method.** It is below edit distance from 10% damage on, and near the floor by 20% (0.048). Unmarked damage is worse still: 0.130 at contiguous unmarked 10%, while the other two are at about 0.355.
3. **With noise words in training, NeuroDecipher collapses early.** It scores 0.160 at 10% and 0.043 at 15%, while edit distance still finds 0.377. Edit distance is above NeuroDecipher in every noisy damage cell, except two 50% unmarked cells where both are at 0.000. This is the realistic case: a real corpus is noisy and damaged.
4. **On Gothic, NeuroDecipher starts at twice edit distance and falls below it from 15%** (0.067 against 0.121), and stays below. At 5–10% it is still ahead, but with very wide intervals, because some seeds collapse.
5. **Marked versus unmarked damage.**

   | 20% damage, Ugaritic noiseless | Contiguous | Edge | Uniform |
   |---|---|---|---|
   | ND, marked | 0.351 | 0.332 | 0.373 |
   | ND, unmarked | 0.105 | 0.124 | 0.233 |
   | Edit, marked | 0.315 | 0.297 | 0.337 |
   | Edit, unmarked | 0.146 | 0.137 | 0.249 |

   - Within a row the three shapes are close. Between the rows, the gap is large.
   - A silent deletion shortens the word and shifts every later sign, which misleads both learned alignments and plain string matching.
   - A marked gap keeps the word's length and positions, so in practice, the epigraphic convention of recording where a gap falls is what matters.
6. **The NeuroDecipher dip at contiguous marked 10%** (mean 0.408, below the 0.427 at 15%) comes from one collapsed seed (seed 3, 0.000). Its median, 0.499, follows the curve. **Quote the median there.**

### 6.4 Training data (size)

**Ugaritic:**

| Cell | Training pairs kept | ND noiseless A@1 | median | min–max | MATCHER A@1 | ND noisy A@1 | median | Edit A@1 |
|---|---|---|---|---|---|---|---|---|
| clean | 221 | 0.683 ± 0.017 | 0.688 | 0.668–0.698 | 0.627 (0.021) | 0.490 ± 0.118 | 0.499 | 0.564 |
| size 50% | 110 | 0.570 ± 0.029 | 0.568 | 0.548–0.607 | 0.520 (0.104) | 0.070 ± 0.113 | 0.020 | 0.564 |
| size 25% | 55 (noisy 56) | 0.346 ± 0.246 | **0.423** | 0.004–0.497 | 0.233 (0.189) | 0.007 ± 0.010 | 0.003 | 0.564 |
| size 10% | 22 (noisy 23) | 0.001 ± 0.001 | 0.001 | 0.000–0.003 | 0.036 (0.049) | 0.002 ± 0.003 | 0.004 | 0.564 |
| size 5% | 11 (noisy 12) | 0.001 ± 0.003 | 0.000 | 0.000–0.005 | 0.013 (0.019) | 0.000 ± 0.001 | 0.000 | 0.564 |

**Gothic noiseless (NeuroDecipher), two ways of thinning:**

| Cell | Training pairs kept (range) | ND A@1 | median | min–max | ND A@10 | Edit A@1 |
|---|---|---|---|---|---|---|
| clean | 250 | 0.329 ± 0.043 | 0.322 | 0.283–0.378 | 0.521 | 0.156 |
| text 50% | 201 (191–213) | 0.301 ± 0.041 | 0.294 | 0.260–0.348 | 0.491 | 0.156 |
| text 25% | 155 (148–163) | 0.087 ± 0.111 | 0.033 | 0.015–0.216 | 0.190 | 0.156 |
| word list 50% | 125 | 0.029 ± 0.023 | 0.029 | 0.006–0.050 | 0.097 | 0.156 |
| text 10% | 101 (93–105) | 0.018 ± 0.022 | 0.007 | 0.002–0.043 | 0.067 | 0.156 |
| text 5% | 71 (64–78) | 0.005 ± 0.005 | 0.003 | 0.001–0.010 | 0.027 | 0.156 |
| word list 25% | 62 | 0.007 ± 0.007 | 0.007 | 0.001–0.016 | 0.032 | 0.156 |
| word list 10% | 25 | 0.001 ± 0.001 | 0.001 | 0.000–0.002 | 0.015 | 0.156 |
| word list 5% | 12 | 0.001 ± 0.001 | 0.001 | 0.000–0.002 | 0.011 | 0.156 |

How to explain it:

1. **It is a cliff, not a slope.**
   - Ugaritic NeuroDecipher holds with 110 pairs (0.570), is shaky with 55 (median 0.423, one seed at 0.004), and is gone with 22.
   - MATCHER has the same shape: 0.520, 0.233, 0.036.
   - The only two cells where MATCHER's mean beats NeuroDecipher's are the 5% and 10% cells. There both are at the floor, so it means nothing.
2. **Gothic needs more pairs.** About 200 pairs keep 0.301, but 155 are already down to a median of 0.033.
3. **The number of pairs is what matters, not which words.** Thinning running text keeps frequent words, and thinning the word list keeps random ones. Sorted by pairs kept (the table is sorted that way), the two fall on one curve.
4. **Below about 100 Ugaritic pairs, untrained edit distance (0.564) beats both trained methods.**
5. **Noise amplifies the cliff.** Noisy Ugaritic falls to 0.070 already at half the file, where noiseless keeps 0.570. Halving a noisy file keeps the same share of noise, so the ratio of noise to signal does not change, but there are fewer true pairs to pull the self-training loop the right way.

### 6.5 Relatedness

Gothic against four known languages: the same 717 scored words, 250 training pairs, and a pool of 4,232 for each language.

| Known language | ND A@1 | median | min–max | ND A@10 | ND MRR | Edit A@1 | Edit A@10 | ND ÷ Edit |
|---|---|---|---|---|---|---|---|---|
| Proto-Germanic | **0.672** ± 0.028 | 0.682 | 0.639–0.695 | 0.794 | 0.713 | 0.361 | 0.693 | 1.9× |
| Old English | 0.312 ± 0.022 | 0.315 | 0.287–0.329 | 0.498 | 0.370 | 0.155 | 0.411 | 2.0× |
| Old Norse | 0.159 ± 0.195 | 0.141 | 0.010–0.364 | 0.259 | 0.188 | 0.138 | 0.375 | 1.2× |
| Finnish (control) | 0.001 ± 0.001 | 0.001 | 0.000–0.001 | 0.005 | 0.002 | 0.000 | 0.003 | – |

How to explain it:

1. **The choice of relative moves accuracy almost fivefold** (Proto-Germanic against Old Norse).
   - Proto-Germanic is the reconstructed ancestor, so it is the closest "relative".
   - Luo et al. (2021) also found Proto-Germanic a better bridge than Old Norse. We confirm it with equal pools and the same scored words.
2. **Old English is above Old Norse**, contrary to the ladder in our proposal. The proposal placed Old Norse closer, following the contested Gotho-Nordic grouping, so we treat that step as uncertain.
3. **The Finnish control stays at chance**, so the method does not invent cognates where there are none. This is the sanity check most papers skip.
4. **Old Norse has the widest interval**: two of its five seeds collapsed.
5. **Edit distance does better on closer languages too, but NeuroDecipher's lead grows with closeness**: from 1.2× on Old Norse to 1.9× on Proto-Germanic. NeuroDecipher learns correspondences that plain spelling similarity misses, and the closer the relative, the more regular they are.

### 6.6 Segmentation

**Three seeds per cell so far**, so this section gives the mean, the median and the min–max, with no interval. The scoring follows section 3.4: chunk-initial A@1 over every gold token, against pools of cognates only. **Do not compare these numbers with the word-list tables.**

**Ugaritic running text** (11,409 gold tokens, pool 2,767 Hebrew words; chance A@1 0.0004):

| Spaces kept | Tokens changed | Can score at most | Chunk types with a cognate | ND, all chunks: mean / median (min–max) | ND, gold chunks: mean / median (min–max) | Edit A@1 / A@10 |
|---|---|---|---|---|---|---|
| 100% | 0.00 | 1.00 | 1,176 of 5,291 | **0.776** / 0.781 (0.761–0.785) | **0.855** / 0.859 (0.847–0.860) | 0.667 / 0.844 |
| 75% | 0.35 | 0.80 | 3,502 of 7,734 | 0.375 / 0.559 (0.003–0.562) | 0.392 / 0.584 (0.007–0.585) | 0.446 / 0.593 |
| 50% | 0.62 | 0.61 | 5,001 of 8,835 | 0.126 / 0.000 (0.000–0.377) | 0.136 / 0.014 (0.002–0.393) | 0.268 / 0.374 |
| 25% | 0.83 | 0.42 | 5,687 of 8,637 | 0.168 / 0.246 (0.004–0.254) | 0.090 / 0.017 (0.004–0.247) | 0.126 / 0.191 |
| 0% | 0.98 | 0.22 | 5,062 of 6,629 | 0.041 / 0.002 (0.001–0.120) | 0.000 / 0.000 (0.000–0.000) | 0.019 / 0.042 |

The columns:

- **Tokens changed**: the share of gold tokens that no longer stand alone (section 4).
- **Can score at most**: the share that start their chunk (`initial_share`), the ceiling of the headline rule.
- **Chunk types with a cognate**: the oracle count NeuroDecipher is told, out of all chunk types. The gold-chunks version trains on the first number, the all-chunks version on the second.
- NeuroDecipher A@10, all chunks: 0.848, 0.462, 0.173, 0.243 and 0.069. Gold chunks: 0.928, 0.473, 0.198, 0.142 and 0.003.

**Gothic running text** (5,099 gold tokens, pool 1,093 Old Norse words; chance A@1 0.0009):

| Spaces kept | Tokens changed | Can score at most | ND, gold chunks: mean / median (min–max) | ND A@10 | Edit A@1 / A@10 |
|---|---|---|---|---|---|
| 100% | 0.00 | 1.00 | **0.473** / 0.481 (0.445–0.492) | 0.661 | 0.285 / 0.548 |
| 75% | 0.42 | 0.77 | 0.172 / 0.204 (0.023–0.289) | 0.370 | 0.174 / 0.345 |
| 50% | 0.72 | 0.53 | 0.018 / 0.016 (0.012–0.026) | 0.066 | 0.086 / 0.180 |
| 25% | 0.91 | 0.31 | 0.014 / 0.012 (0.003–0.027) | 0.054 | 0.028 / 0.064 |
| 0% | – | – | not yet run | | |

Gothic all chunks, at 100% only, scores **0.002** (0.000–0.006; A@10 0.032).

How to explain it:

1. **With the spaces intact, NeuroDecipher reads running text well.** On Ugaritic it scores 0.776 on all chunks and 0.855 on gold chunks, against 0.667 for edit distance. These are higher than the word-list scores because frequent, easy words count once per occurrence, the pool holds cognates only, and training and scoring use the same text.
2. **Training noise decides Gothic at full spacing.** The gold chunks score 0.473 and all chunks score 0.002, which is chance. Only 455 of 8,694 Gothic types have a cognate, a 1-in-19 ratio, against 1 in 4.5 on Ugaritic. This is the same failure as Gothic noisy on the word list (0.075).
3. **Boundary loss is a cliff, not a slope.**
   - Removing a quarter of the spaces halves NeuroDecipher's mean on Ugaritic (0.776 to 0.375). Its median, 0.559, is still above edit distance (0.446).
   - With half the spaces gone, two of three seeds are at 0 in both versions: a median of 0.000 and 0.014, against 0.268 for edit distance.
   - Edit distance declines steadily: 0.667, 0.446, 0.268, 0.126, 0.019.
   - Gothic shows the same shape: 0.473, 0.172, 0.018, while edit distance goes 0.285, 0.174, 0.086.
4. **Removing the training noise stops helping once boundaries go.** Below 100%, neither version is consistently ahead. The noise that matters is now inside each chunk, as extra letters from a neighbouring word, and leaving out the chunks with no cognate does not remove it.
5. **The headline rule is not what costs the score.** Counting a token wherever it sits in its chunk changes A@1 by at most 0.015. For example, Ugaritic edit distance at 50% scores 0.268 chunk-initial and 0.277 at any position, and NeuroDecipher 0.126 and 0.127. A merged chunk's ranking rarely finds the cognate of even its first word.
6. **The mean at 25% (0.168) is above the mean at 50% (0.126) only because of collapses**: the medians are 0.246 and 0.000. With three seeds, read the median.
7. **Collapses.** Four runs collapse under the D48 rule, out of 21 in cells with a median of at least 0.10. Three are seed 2: both Ugaritic versions at 75%, and Ugaritic all chunks at 25%. The fourth is seed 1 of Gothic gold chunks at 75%. A seed sets both the boundaries removed and the initialisation, so a draw of boundaries that is hard to learn from cannot be told apart from bad training.

**The old stand-in, and why it was too optimistic.** The span matcher (section 3.4) on Ugaritic text, three seeds, deterministic:

| Spaces kept | 100% | 75% | 50% | 25% | 0% | 0%, line breaks also removed |
|---|---|---|---|---|---|---|
| A@1 | 0.677 | 0.660 | 0.645 | 0.627 | 0.610 | 0.585 |

It searches every span, so it never needed boundaries; it bounded how little the axis could matter. The chunk runs measure how much it matters to a word-list method: a lot. Luo et al. (2021) built a method that finds boundaries and cognates jointly, but its code was never released (its GitHub issue has been open since 2021).

### 6.7 What MATCHER adds

**The damage failure is in the search, not the ranking.** Training matching accuracy, the paper's own metric (how many of the 221 training pairs MATCHER's lexicon matching gets right), falls with damage:

| Cell | Training matching | Training-word ranking A@1 | Full-file A@1 |
|---|---|---|---|
| clean | 0.956 | 0.917 | 0.627 |
| contiguous marked 5% | 0.907 | 0.853 | 0.506 |
| contiguous marked 10% | 0.749 | 0.709 | 0.344 |
| contiguous marked 20% | 0.290 | 0.263 | 0.048 |
| contiguous unmarked 10% | 0.426 | 0.414 | 0.130 |

Damaged words suggest wrong alignments, so the alphabet step learns wrong mappings, and the next lexicon step builds on them. The hard combinatorial updates have no notion of "uncertain". NeuroDecipher's soft, learned scores degrade more gracefully. Edit distance learns nothing, so it cannot be misled.

**Step by step, how damage breaks it** (contiguous marked 15%, where 57% of words have lost a character):

1. **The margin shrinks.** Under EDITDIST, a lacuna `░` costs ε = 1/(|u|+|v|) unless x maps it to that letter. For short Ugaritic words, one lacuna in `kbkb` adds 1/8, which is as much as a real wrong letter. Right partners now look little better than wrong ones.
2. **The lexicon step must still commit to exactly 221 pairs, all at full weight.** Greedy linking has no "unsure" option, so it takes some wrong pairs, and each counts as much as a right one.
3. **The alphabet step counts their substitutions.** With at most 2 mappings per letter, a few wrong counts can win a slot and push out a right mapping. The lacuna is a 31st sign and always takes its 2 slots, usually on frequent Hebrew letters (m, n, w, y), so damaged words drift toward partners rich in those letters.
4. **Descent locks it in.** Every step can only lower the objective, so a wrong alphabet and the wrong pairs it favours reinforce each other. Descent stops in 3 to 5 iterations, at a local optimum.
5. **The restarts land in different basins.** At 15%, the five seeds end far apart, and the lower the objective, the more training pairs are right:

   | Seed | Final objective | Training matching |
   |---|---|---|
   | 2 | 25.4 | 0.769 |
   | 3 | 28.4 | 0.620 |
   | 5 | 33.3 | 0.466 |
   | 1 | 34.6 | 0.462 |
   | 4 | 41.5 | 0.235 |

   So the objective still prefers the right answer, and the failure is that 200 random starts often do not reach it. The seeds also differ in which characters were damaged, so this is suggestive, not proof. The test is in section 12: descend from the identity alphabet.

**Not a cliff at exactly 15%.** The decline is steady: 0.627, 0.506, 0.344, 0.156, 0.048 from clean to 20%. MATCHER falls below edit distance at 10%. 15% is where the gap is largest (0.156 against 0.377). **Unmarked damage is worse** (0.130 at 10%): the words also get shorter, so there is no lacuna sign to absorb the loss, and the alignments shift.

**It separates two properties that would otherwise be confounded.** With only NeuroDecipher and edit distance, we could not tell whether NeuroDecipher's robustness to relabelling and its behaviour under damage come from the same thing. MATCHER settles it:

- MATCHER and NeuroDecipher survive relabelling, and edit distance does not. So **relabelling robustness comes from learning an alphabet**.
- MATCHER also learns an alphabet, yet collapses under damage, while NeuroDecipher declines gradually. So **damage robustness is not a by-product of learning an alphabet**. It depends on *how* the method searches: soft scores against hard matchings.

**Overall count** (38 cells, means of five seeds):

- MATCHER beats NeuroDecipher in 2 cells: size 5% and 10%, both at the floor.
- It beats edit distance in 9: clean, the 7 sign cells, and contiguous marked 5% (by only 0.004).
- Two cells, contiguous and edge unmarked at 50%, have every method at about 0.

**MATCHER's seed checks at zero corruption:**

| Seed | A@1 | A@10 | Training matching | Objective | Best restart | Restarts below 20 |
|---|---|---|---|---|---|---|
| 1 | 0.619 | 0.845 | 0.937 | 13.376 | 72 | 13 |
| 2 | 0.626 | 0.883 | 0.982 | 13.227 | 65 | 11 |
| 3 | 0.599 | 0.834 | 0.932 | 13.489 | 59 | 11 |
| 4 | 0.656 | 0.877 | 0.955 | 13.246 | 16 | 12 |
| 5 | 0.633 | 0.883 | 0.973 | 13.075 | 115 | 9 |
| **Mean** | **0.627** | **0.864** | **0.956** | | | |

How to read it:

- A typical restart is far worse: the 10th percentile objective is 44.7, and the median 49.8.
- Only 9–13 of 200 restarts land in the good optimum, but every seed had at least 9, so 200 is enough on clean data.
- MRR is 0.706.

**Reproducing the paper** (full file, cognate pairs only, τ = 1):

| Start | Objective | Lexicon accuracy |
|---|---|---|
| Identity alphabet, greedy matching, no descent | 189.3 | 82.8% |
| Identity alphabet, then coordinate descent | **119.7** | **87.5%** (paper: 90.4%) |
| 20 random restarts, best of 20 | 358.3 | 13.0% |
| Frequency-rank start | 403.9 | 0.2% |

What this shows:

- The model and code are right: from a good start we reach 87.5%, against the paper's 90.4%, on slightly different data (2,182 words, not 2,214).
- On a lexicon this large, random restarts stop after 3–5 iterations in poor optima.
- The paper never says how many restarts it used.

### 6.8 Collapsed NeuroDecipher runs

**18 of 250 eligible runs collapsed (7.2%)**, in the 50 cells with a median of at least 0.10.

| Version | Collapsed / eligible | Where |
|---|---|---|
| Gothic noiseless | 9 / 50 | Sign values 6 of 20, damage 3 of 20 |
| Relatedness | 2 / 15 | Both in the Old Norse cell |
| Ugaritic noiseless | 4 / 135 | Damage 3 of 85, size 1 of 10 |
| Ugaritic noisy | 3 / 45 | Damage 2 of 15, sign values 1 of 25 |
| Gothic 866-pair reference | 0 / 5 | – |

The pattern:

- **None in any clean cell.** They appear only under corruption or noise.
- **No cell has more than two.**

These counts cover the word-list sweeps. Segmentation, at three seeds, adds **4 collapses of 21 eligible runs**, three of them seed 2 (section 6.6).

**They are training failures, not scoring or hardware faults.** A collapsed run also fails on its own training cognates: median A@1 0.04, against 0.59 for the others.

**Not a GPU effect.**

- By seed, collapses number 3, 0, 2, 5 and 8 (seeds 1 to 5).
- By GPU: A40 12/115, RTX 6000 3/39, L40S 1/24, V100 2/72.
- The GPU is confounded with the seed: seed 2 ran almost all on V100, and seed 4 all on A40.
- Within a seed the rates are alike: seed 5 on A40 5/26, against 3/24 on other GPUs.
- A40 against the rest: Fisher p = 0.09.

**Likely cause: the self-training loop** (section 3.1). A run whose early pairs are mostly wrong trains on them and reinforces them. This is inferred, not observed.

**What it means for reading tables.** When a cell's min is near 0 and its median is well above its mean, a collapse is pulling the mean down. Quote the median for such cells, for example:

- Ugaritic contiguous marked 10%: mean 0.408, median 0.499;
- Ugaritic size 25%: 0.346, median 0.423;
- Gothic bijective: 0.283, median 0.341.

---

## 7. What it all means, and questions to expect

**The one-line summary.** Unknown sign values are the least of the problems for any method that learns an alphabet. The amount of training data, the choice of relative and word boundaries are thresholds that decide whether there is any result. Damage is where training stops paying off, especially with a noisy training file, which is the realistic case.

| Axis | NeuroDecipher | MATCHER | Edit distance |
|---|---|---|---|
| Sign values (75% merged) | Holds: 0.477 | Holds, unstable: 0.359 | Fails at any relabelling: 0.001 |
| Damage (20%, contiguous marked) | Slope: 0.351 | Breaks by 20%: 0.048 | Slope: 0.315 |
| Damage, noisy training | Breaks by 15%: 0.043 | Not run (search fails) | Unaffected: 0.377 at 15% |
| Training pairs (Ugaritic) | Cliff: 0.346 at 55, 0.001 at 22 | Cliff: 0.233 at 55, 0.036 at 22 | Does not train: 0.564 |
| Relatedness (Gothic) | Steep: 0.672 → 0.159; Finnish 0.001 | Not run (search fails) | Gentler: 0.361 → 0.138 |
| Segmentation (Ugaritic text) | Cliff: 0.776 → 0.375 at 75% of spaces, median 0.000 at 50% | Not run | Slope: 0.667 → 0.446 → 0.268 |

**Questions teammates or graders are likely to ask:**

- **"Why is edit distance so good? Isn't it supposed to be a floor?"** On Ugaritic–Hebrew, many cognates are spelled almost alike in transliteration, and edit distance gets shared letters for free. It is a strong baseline for this pair and weak for Gothic (0.156). It also fails completely once the signs are renamed, which is the real decipherment situation.
- **"Why is NeuroDecipher's 10% damage mean lower than its 15% mean?"** One seed collapsed (0.000). Use the median, 0.499.
- **"Why is MATCHER only on Ugaritic noiseless?"** Its random-restart search does not find the good optimum elsewhere, even though the optimum exists (descent from the identity alphabet finds it). That is a search failure at a fixed budget, not proof that MATCHER cannot decipher Gothic.
- **"Is NeuroDecipher a pre-trained model you fine-tuned?"** No.
  - There are no pre-trained weights. Every one of the 665 runs builds a fresh model with random (Xavier) weights and trains it from scratch, unsupervised, on that run's own corrupted files. It even re-initialises the weights at the start of every round.
  - What we reuse is the published **code and settings**: the architecture, the schedule and the hyperparameters, unchanged apart from two compatibility patches. We tuned nothing.
  - So the wording to use is: "We run the published NeuroDecipher implementation, trained from scratch for each run with its published settings."
  - Contrast Luo et al. (2021), which does ship pre-trained phonological embeddings.
- **"Is MATCHER an EM algorithm?"** Not strictly. Call it EM-like: block coordinate descent with hard assignments, close to "hard" (Viterbi) EM. The lexicon step plays the E-step, guessing the hidden pairing, and the alphabet step plays the M-step, refitting the parameters. Three things differ from EM:
  - there is no probability model or likelihood, only a sum of edit distances;
  - each step makes a hard 0/1 choice under matching constraints, where EM would compute a posterior distribution over the hidden pairing;
  - each pair contributes one best alignment, not an average over all alignments.

  It is to EM what k-means is to a Gaussian mixture. It shares EM's guarantee that the objective never gets worse, and its weakness of getting stuck in local optima. NeuroDecipher is closer to EM: its code names the stages "E step" and "M step", and smooths the flow between rounds. Its pairing is still a hard flow solution, though, and the model is reset every round.
- **"What does 'a search failure at a fixed budget' mean?"** The budget is the number of random restarts, set in advance and the same in every cell (200, and 2,000 for the Gothic check). If each restart reaches the good optimum with probability p, then N restarts find it at least once with probability 1 − (1 − p)<sup>N</sup>.
  - Clean Ugaritic: p ≈ 11/200, so 200 restarts are essentially sure to find it.
  - Ugaritic noisy: 0 of 200 found it, so p is probably below about 1.5%.
  - Gothic: 0 of 2,000 found it, so p is probably below about 0.15%. These bounds use the "rule of three": with 0 hits in N tries, p < 3/N at 95%.

  More restarts or a smarter start might still find it, so we cannot claim MATCHER is unable, only that it failed within this budget. The budget is fixed because restart count alone moves results (Berg-Kirkpatrick and Klein 2013), and tuning it per cell would bias the comparison.
- **"Is MATCHER's damage collapse the model or the restart budget?"** We have not separated them (section 12). Its training matching accuracy falls too, so at minimum the search is being misled.
- **"Does MATCHER cheat on relabelling, scoring exactly the same?"** No. That is the expected behaviour: it only ever compares sign identities, so a consistent renaming changes nothing it computes. It is a check of the implementation.
- **"Why train small and score full?"** It is the protocol of the original paper (Section 5 of Luo 2019). It also tests generalisation to unseen words, which is what a decipherer actually needs: 1,807 of the 2,182 scored Ugaritic words were never in training. Training on the full file would make the flow matrix about 95 times larger.
- **"Why not train on the full file and score the small one?"** Every scored word would then be a training word, so it would measure fit, not generalisation; that is the released code's setup, which we used only as a check (D9, D39). Seen words do score higher: 0.583 for words trained with their cognate against 0.502 for unseen ones (D40). It would also score 221 words instead of 2,182, which is noisier, against a pool of 4,103 instead of 39,451, which is easier. And the size axis would break, since thinning the training file would then also change which words are scored.
- **"Isn't training on everything the realistic setting?"** Yes: with a real script you would train on all the text and read all of it. We did not run that because of the cost. Our protocol is the conservative one: the method has seen 10% of the data, so the cliffs, especially the size cliff, describe a method that has seen a small sample.
- **"Are NeuroDecipher and MATCHER state of the art?"** No. They are published, reproducible examples of two families, neural and combinatorial; the report never calls them the best. NeuroDecipher (2019) was the best on Ugaritic–Hebrew when published. Its successor, Luo et al. (2021), finds word boundaries and cognates together and adds a phonetic prior. MATCHER (2011) is older. LLM-based attempts are newer still, and we did not build that arm.
- **"Why didn't you use the state of the art?"** There are two candidates, and neither could be run as a fair, verified arm in our time:
  - **Luo et al. (2021)** is the strongest general method. Its release repo (`third_party/DecipherUnsegmented`) has only pretrained phonological embeddings, an IPA composer and Iberian data, with no training code. A GitHub issue asking for the code has been open since March 2021. The training code exists only as an uncleaned research snapshot (`xib`, branch `tacl`) that we could not verify runs, and its Gothic data was never released (`harness-prototype/docs/STATUS.md`).
  - **Tamburini (2025)**, CSA_OptMatcher, is combinatorial optimisation with coupled simulated annealing. It reports 90.4% noiseless and 87.6% noisy on Ugaritic. Its noisy file is built differently from Luo's (about 1,100 unpaired words per side), and it drops the cognate count, so the numbers are not comparable. Its code needs Python 3.7, PyTorch 1.10.2 and the author's EditDistanceWild package. We chose instead to reimplement the classic MATCHER, which the 2025 matcher builds on, and to validate it against its paper (D49).

  The answer to give: our contribution is the controlled benchmark, which does not depend on the method. NeuroDecipher is the method whose published number we could reproduce (0.642 against 0.659). A stronger method can be run on the same 855 cells, and that is the natural next step.
- **"So are the findings just about these two models?"** It depends on the finding:
  - **The benchmark and protocol** do not depend on any method, so a newer method can be run on them as they are.
  - **Sign values:** this follows from how the methods work. Any method that learns a character mapping, Luo 2021 included, should get relabelling for free. The edit-distance collapse comes from the data, not from a model.
  - **Size and relatedness:** that they are cliffs probably holds generally. Where each cliff sits (55 pairs) is specific to NeuroDecipher, and a phonetic prior could move it. The relatedness ranking agrees with Luo 2021.
  - **Damage:** this holds only partly. MATCHER's drop may partly be its restart budget, and the collapse with a noisy training file is specific to NeuroDecipher.
  - **Segmentation** depends most on the model. We fed merged chunks to a method that expects a word list, and Luo 2021 was built for exactly this case. Read it as "word-list methods fall off a cliff without word boundaries", not "decipherment does".
- **"Why not just rerun collapsed seeds?"** That would be choosing which results to keep. We fixed the rule in advance: keep everything, and show the median.
- **"Is the GPU behind the collapses?"** No evidence of that (section 6.8).
- **"I thought NeuroDecipher could not run on unsegmented text?"** It cannot read unbroken text. The front-end (section 3.4) gives it each merged chunk as a "word", so it runs, and the result is how badly it does. The progress report and the first draft of the final report used the span matcher instead, and said NeuroDecipher fails at every level below 100%.
- **"Why is segmentation at 100% higher than the word-list zero-corruption score?"** It is a different test: tokens, not types, so frequent easy words count many times; a pool of 2,767 cognates, not 39,451 words; and training and scoring use the same text.
- **"Did the methods see the answers?"** No. They never see which word pairs with which.

- They are told the *number* of cognate pairs, a stated limitation.
- In the noiseless versions, the word lists contain only words that have a partner. That is what "noiseless" means, and the noisy versions are the test without it.
- We removed the flow ranking's answer-key leak.

---

## 8. Caveats

1. **Every method is told the true number of cognates.** NeuroDecipher gets `num_cognates` (as published), and MATCHER gets the same τ.
2. **A seed sets both the corruption and the initialisation**, so seed-to-seed spread mixes the two.
3. **The Gothic gold is automatic**, with 2.2% known error. It means "cognates according to Wiktionary".
4. **The Ugaritic "noise" words are not all noise.** 154 of the 514 have a cognate in the full file (the `train_other` split).
5. **What we did not run.**
   - **Gothic noisy** is run only at zero corruption (deferred, D43).
   - **Segmentation** has three seeds per cell so far, and Gothic gold chunks at 0% of spaces has no results yet. The level that also removes line breaks is not run.
   - The **LLM arm**, the memorisation probe and pairwise axis combinations were not built.
   - **Latin** was dropped from relatedness: only 177 of 717 words have a Latin cognate (D34).
6. **MATCHER-specific.**
   - **Scope** is Ugaritic noiseless only.
   - The **restart budget** of 200 is a choice. In damaged cells fewer restarts reach a good optimum, so part of the drop may be the budget, not the model. It is fixed across cells, so comparisons between cells are fair, but absolute numbers depend on it.
   - **Ranking** is by the learned distance, not the paper's matching.
   - The **`caps()` change** affects one cell.
   - It uses greedy linking, as the paper did on Ugaritic.
   - **Reproduction**: 87.5% against the published 90.4% from a good start.
7. **Old-protocol runs are not results.** The 153 sweep runs and 12 pilot runs on the old protocol (train and score the small file) are in `results/damage_pilot`, `results/pilot_axes` and elsewhere. They are not reported (D39), and the progress report's numbers came from them.
8. **Segmentation is scored on its own terms.** It trains and scores on the same running text, counts tokens rather than types, and ranks against pools of cognates only (2,767 Hebrew, 1,093 Old Norse). Compare its cells with each other, not with the word-list numbers. The headline rule credits a token only when it starts its chunk. This is our word-list approximation of Luo et al. (2021)'s span rule, not their method.

---

## 9. How to run MATCHER

### 9.1 One run, anywhere

```bash
cd harness-prototype
python -m harness.cli corrupt --cog data/raw/ugaritic_hebrew/uga-heb.small.pairs_only.cog \
    --score-cog data/raw/ugaritic_hebrew/uga-heb.no_spe.cog --lost uga-no_spe --known heb-no_spe --seed 1 --out runs/bkk_try
python adapters/bkk_matcher.py --run-dir runs/bkk_try --score-run-dir runs/bkk_try/eval \
    --pred-out runs/bkk_try/bkk_preds.tsv --restarts 200 --seed 1 --workers 8
python -m harness.cli evaluate --run-dir runs/bkk_try/eval --pred runs/bkk_try/bkk_preds.tsv --by-split
```

You need SciPy: `pip install -r envs/requirements.txt` pins `scipy==1.10.1`.

- **Expected output**: training matching accuracy 0.937, objective 13.3756, A@1 0.619.
- **To corrupt the data**, add `--apply <axis> <params>` to the `corrupt` line, for example `--apply damage rate=0.1,pattern=contiguous,marked=true`.
- **Other options**:
  - `--restarts N`;
  - `--matching hungarian` (only when τ = 1);
  - `--num-cognates K` (overrides the oracle count);
  - `--workers N` (parallelism only; it does not change the result).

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
- A task whose result already exists is skipped. `FORCE=1 sbatch --array=<tasks> slurm/bkk_sweep.sbatch` redoes it.
- Set `export SBATCH_ACCOUNT=<yours>` if your account is not `cse` (Vivek's is `mgt`).
- To find failed tasks: `sacct -j <job> --format=JobID%18,State,ExitCode -n | grep -v COMPLETED`, then read `runs/slurm/bkk-sweep_<job>_<task>.out`.

### 9.3 What a MATCHER result contains

`results/bkk/d27_sweep/uga_noiseless_contiguous_marked_0.1_seed3/` holds:

- **`result.json`**:
  - the sweep, cell, axis, params, seed, `code_version` and `bkk_version`;
  - `methods.bkk_matcher`: A@1, A@10, MRR, A@1 per split, `train_matching_accuracy`, `objective`, `best_restart`, `tau`, the learned `alphabet_matching`, and all 200 restart objectives.
- **`bkk_eval.json`** and **`bkk_eval_train.json`**: the full evaluations.
- **`manifest.json`**: the corruption that was applied.

---

## 10. How to regenerate every table

```bash
cd harness-prototype
python3 scripts/results_table.py          # writes runs/tables/all_runs.csv: one row per run and method
```

**What the CSV holds.** It has 1,530 rows, one per run and method:

- `neurodecipher`, `edit_distance` and `bkk_matcher`;
- columns including `version`, `cell`, `seed`, `A@1`, `A@10`, `MRR`, the per-split scores, `words_changed`, `training_pairs`, `gpu` and `seconds`;
- for segmentation rows only: `any_A@1`, `any_A@10`, `any_MRR` (the any-position rule), `type_A@1`, `type_A@10` (the word-list score of the chunk types) and `initial_share`. Their `noise` is `text` (all chunks) or `text_gold` (gold chunks), and `training_pairs` is empty.

**What feeds it.**

- Sections 6.1–6.5, 6.7 and 6.8 use the `zero_corruption`, `d27_sweep`, `gothic_size` and `relatedness` sweeps (1,430 rows). The MATCHER rows come from `results/bkk/` under the run name of their NeuroDecipher twin.
- Section 6.6 uses `--sweep segmentation` (90 rows).
- The other 10 rows are `fullscore`, the clean-cell check, which is left out of every table.

**How to rebuild a table.** Group by (`version`, `cell`, `method`) and take the mean, median and min–max over seeds; the interval is 2.776 × sd / √5.

**Figures.** `python report/make_figures.py` rebuilds the report's two figures from the same rows.

---

## 11. Files

| File | What it is |
|---|---|
| `harness-prototype/harness/corruption.py` | The corruption axes |
| `harness-prototype/harness/evaluate.py` | Scoring: A@1, A@10, MRR, splits, chance floor |
| `harness-prototype/harness/baselines.py` | The edit-distance reference (Levenshtein) |
| `harness-prototype/adapters/` | NeuroDecipher adapter, and `bkk_matcher.py` (MATCHER) |
| `harness-prototype/scripts/team_runs.py` | The seed split (D42): `status` and `submit --person` |
| `harness-prototype/scripts/results_table.py` | Every result as one CSV |
| `harness-prototype/tests/test_bkk_matcher.py` | 8 MATCHER tests: edit distance against a plain dynamic program, linear-program constraints, caps, greedy linking, a toy cipher, grid twins, the `result.json` layout, and the results-table rows |
| `harness-prototype/scripts/make_bkk_grid.py`, `slurm/bkk_grid.tsv`, `slurm/bkk_sweep.sbatch`, `scripts/bkk_runs.py`, `scripts/write_bkk_result.py` | MATCHER grid, job and bookkeeping |
| `harness-prototype/harness/text_wordlist.py` | Segmentation front-end: running text to a chunk word list (`build`), and token scoring (`score --rule initial\|any`) |
| `harness-prototype/scripts/make_segmentation_grid.py`, `slurm/segmentation_grid.tsv`, `slurm/segmentation.sbatch`, `scripts/segmentation_runs.py`, `scripts/write_segmentation_result.py`, `scripts/stage_text_inputs.sh` | Segmentation grid, job and bookkeeping |
| `harness-prototype/results/` | All results: `zero_corruption/`, `d27_sweep/`, `gothic_size/`, `relatedness/`, `bkk/`, `segmentation/`, and the superseded span matcher in `segmentation_ref/` |
| `docs/DECISIONS.md` | Every design decision (D-numbers cited above) |
| `report/` | The final report and its figure script |

---

## 12. Open items

- **Optional: separate the restart budget from the model under damage.** Run descent from the identity alphabet on a few damaged cells. If it reaches much better objectives than the 200 restarts did, part of MATCHER's damage drop is the budget.
- **Optional: Gothic MATCHER with a different search**, such as more restarts with a better starting distribution. That would no longer be the paper's method, and would have to be reported as a variant.
- **Segmentation seeds 4 and 5, and Gothic gold chunks at 0%** (35 runs): `python3 scripts/segmentation_runs.py submit --max-seed 5`. With three seeds and frequent collapses, the 75% and 25% Ugaritic means can still move a lot.
- **Optional: the deferred Gothic noisy sweeps** (225 runs, about 82 GPU-hours): `team_runs.py --include-deferred`.
