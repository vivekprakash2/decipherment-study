# Project notes

> **CS 7650 Group 23: What Actually Breaks Decipherment?** Exported from Notion on 2026-11-14 (page last edited 2026-11-10, Week 10).
> **This file is now the source of truth. The Notion pages are no longer maintained.** Edit these files and open a pull request.
> Code and detailed docs: `harness-prototype/docs/STATUS.md`. Related pages in this folder: [progress-report.md](progress-report.md), [gothic-build-log.md](gothic-build-log.md), [gothic-meeting-note.md](gothic-meeting-note.md), [DECISIONS.md](DECISIONS.md).

## Decisions of 2026-11-13/14 (after the export)

- **Source of truth:** these markdown files in the team repo (`vivekprakash2/decipherment-study`, `docs/`). Notion is not updated any more.
- **Five axes.** Size is its own axis: sign values, damage, size, relatedness, segmentation. The proposal's Table 1 groups relatedness and size in one row (four axes); the harness, the grid and the report count five.
- **Gothic: both files.** The noiseless pairs-only file and the noisy file are both used, as a comparison of two noise levels. The noisy pilot is at the floor, so a noisy relatedness curve is expected to be flat. The matching Ugaritic pairs-only control is built (2026-11-14, PR 17), so both languages have a noisy and a noiseless version.
- **Protocol: train on the small file (10%), score on the full file, for all axes.** Training on the full file is not planned: the flow matrix is about 95 times larger (2,182 x 39,451 against 221 x 4,103), run time and checkpoint size grow with it, the schedule was tuned on the small file, and the paper reports that the 10% subset was beneficial. Not built yet. The adapter scores only the training file; scoring the full file needs a new scoring path (trie, vocabulary and character sets are built from the training file), and the existing 153 runs were scored on the small file. A "train on the full file" cell is a possible extra size-axis level.
- **Run counts, corrected.** The sign-value and damage sweeps cover **33 cells with 5 seeds each**: 29 cells ran seeds 1 to 3 (87 runs, `slurm/pilot_axes_grid.tsv`) and all 33 ran seeds 4 and 5 (66 runs, `slurm/pilot_axes_seeds45_grid.tsv`). The other 4 cells (contiguous marked damage at 10, 20, 30, 50%) have seeds 1 to 3 from the damage pilot (12 runs). That is 153 sweep runs, 165 with the pilot. The clean cell has 3 seeds. Not run: size (12 runs) and relatedness with the Finnish control (12 runs). An earlier line of this page gave the cell count as 29, which is wrong: 29 x 5 is 145, not 153.
- **Gothic pilots, corrected.** Both Gothic pilots are clean runs (no corruption axis) with 3 seeds each (see [gothic-build-log.md](gothic-build-log.md)).
- **Owners (2026-11-14):** Vivek takes the 50-pair Gothic gold check, the LLM arm and the non-neural baseline. Colin is researching the segmentation method (reported by Ting Ya).
- **Decided 2026-11-14 (later):**
  - **Gothic running text:** score only tokens written as their lemma for the segmentation curve; report the all-token score as a harder secondary result.
  - **Size axis:** run both definitions, thinning the word list (built) and thinning the running text (Gothic only; not built). Ugaritic–Hebrew has no treebank, so there only the word-list version applies.
  - **Noise by language pair:** four versions, run in full: Ugaritic noisy, Ugaritic noiseless (the 221 true pairs), Gothic noisy, Gothic noiseless. Zero-corruption runs of all four first (5 seeds), then the axes.
  - **Consistency:** one representation across both language pairs. Lemma, the level of the released Ugaritic–Hebrew data, for the sweeps. Stems only as a secondary experiment run on both pairs, which needs a Ugaritic and Hebrew stemmer. A threshold written down before the pilot decides whether a representation gets sweeps; if one pair clears it and the other does not, both representations run on both pairs in a reduced grid.
  - **Latin:** downloaded the Proto-Indo-European extract (12.6 MB, SHA-256 in `gothic-dataset/raw.sha256`) and measured it: 177 of the 717 common Gothic words (25%) have a Latin cognate, and the Latin sets are root-level (see open question 12).
- **Decided 2026-11-14 (third batch):**
  - **Latin is dropped completely** (D25 stands). The final report must say so: the proposal's relatedness ladder has Latin, ours does not, and why (only 177 of the 717 common Gothic words have a Latin cognate through the Proto-Indo-European extract, and the Latin cognates are root-level, so the gold would be looser than for the other languages). Proto-Germanic is the addition.
  - **Stem threshold (confirmed 2026-11-15):** a representation gets sweeps for a language pair if its mean zero-corruption A@1 over 5 seeds is at least 0.10. The first wording, A@1 at least 3 times the chance floor, was dropped as too weak: chance A@1 is about 1 over the number of candidates (0.001 on the Gothic noiseless file, 0.00003 on the Ugaritic full file), so any model that learns anything clears it. Gothic noisy (A@1 0.065 in the pilot) is below 0.10 and the other three versions above it; the Gothic noisy sweep runs anyway (next bullet), so the threshold only decides which representation a pair uses. If one pair clears it and the other does not, both representations run on both pairs in a reduced grid.
  - **Gothic noisy gets the full sweep**, like the other three versions, even though its pilot is at the floor (A@1 0.065). Expect flat curves; that is a result.
  - **Zero-corruption runs built** (PR 18): the four versions, 5 seeds each, 20 tasks.
- **Decided 2026-11-15:** Gothic follows the Ugaritic protocol. Both noise versions train on a small file (the noisy 250 pairs, or the same 250 pairs without noise) and are scored on one full noisy file of 866 pairs. Built in PR 16 (`got-non.lemma.full_noisy.cog`, `got-non.lemma.small_pairs_only.cog`): the Gothic side has the small Ugaritic file's paired share (30%); the Old Norse noise is capped by the available dictionary entries, so the pool is 4,637 words against 3,886 in training (1.2 times, Ugaritic about 10 times); 29% of the scored words are in the training file (Ugaritic 10%). The 866-pair setup stays as a reference version.
- **Confirmed 2026-11-15:** no Ugaritic or Hebrew stemmer is built. Lemma only for all sweeps; the Gothic stem pilot (lemma 0.529, stem 0.398, zero corruption) is reported as a side result with its limitation (our rough rule-based stemmers, no stemming of Ugaritic or Hebrew).
- **Review of 2026-11-15:** the decisions log (`docs/DECISIONS.md`, PR 18) now holds rows D28 to D38 for these decisions, marks D1, D3, D7 and D9 as superseded and has a section 4 of what the final report must state; the project notes remain the narrative. The Gothic running text has a lemma-only file as the primary variant (`out/got_text.lemma.*`, PR 16). `scripts/stage_sweep_inputs.sh` (PR 18) copies and checks the 68 Gothic input files of the new sweeps.
- **Built 2026-11-15 (PR 18):** the D27 rerun of the sign-value, damage and size sweeps for all four versions: `slurm/d27_sweep.sbatch` with `slurm/d27_sweep_grid.tsv` (700 grid rows, seeds 1 to 5: sign values 7 cells and damage 26 cells for each version, size 4 cells for the two Ugaritic versions; blocks of tasks 0 to 184 `uga_noisy`, 185 to 369 `uga_noiseless`, 370 to 534 `got_noisy`, 535 to 699 `got_noiseless`). Each run trains on the small file and is scored on the full file; the result files hold the split and old-protocol scores and feed `summarize_sweep.py`, with the zero-corruption runs as the clean row. The default array is the first block only. Cost, our estimate at about 20 minutes a run: about 62 GPU-hours per block of 185, about 230 for all of it. Not run. The old `pilot_axes.sbatch` stays for relatedness and the Finnish control.
- **Decided 2026-11-15 (relatedness):** the relatedness axis and the Finnish control also follow train small, score full. Built in PR 16 and PR 18: files in `gothic-dataset/out/relatedness/` (`got-<lang>.rel.{full_noisy,noisy,small_pairs_only}.cog`; Proto-Germanic, Old Norse, Old English, and Finnish with one random pairing per seed 1 to 5), a grid `slurm/relatedness_grid.tsv` of 40 grid rows and `slurm/relatedness.sbatch`. Each run trains on 250 of the 717 Gothic words with a cognate in all three languages and is scored on all 717, with equal candidate pools for every language (4,232 scoring, 3,765 training, set by the 3,544 unpaired Old Norse dictionary entries) and one cognate per Gothic word. The Old Norse cell is a sibling of the zero-corruption Gothic runs, not the same run (717 words against 866). Not run. The Finnish control's expected score is chance.
- **Built 2026-11-15 (PR 18):** the Gothic size sweep: `slurm/gothic_size.sbatch`, `slurm/gothic_size_grid.tsv` (80 grid rows: noisy and noiseless x thin the word list or the corpus text x keep 50, 25, 10, 5% x seeds 1 to 5), `scripts/summarize_gothic_size.py`. The 40 text-thinned training files are in PR 16 (`gothic-dataset/out/size_text/`; mean pairs kept over five seeds 201, 155, 101 and 71 of 250, against about 125, 62, 25 and 12 for the word list). Trained on a thinned small file, scored on the full noisy file (866 words). Not run. `MAX_SEED=3` runs seeds 1 to 3 first.
- **Built 2026-11-15 (PR 16):** `thin_by_text.py`, the running-text size axis for Gothic: keep a fraction of the corpus sentences and only the training words whose lemma occurs in them; the Old Norse vocabulary stays complete; the scoring file stays the full file. On the noisy file (seed 1) 50, 25, 10 and 5% of the sentences keep 191, 148, 101 and 64 of the 250 pairs. The runs (a grid and a Slurm script) are not built.
- **Decided 2026-11-15 (what the report presents):** only results from the D27 protocol (train on the small file, score on the full file). The 153 sweep runs and 12 pilot runs on the old protocol are not reported as results (`docs/DECISIONS.md`, D39), so the D27 runs must finish: no old-protocol sweep is left as a fallback. Open: whether the Luo reproduction (0.642, 0.681 with flow, against the published 0.659) is mentioned as a check of the training code; our recommendation is yes, labelled as such.
- **Segmentation and the Ugaritic running text (2026-11-15):** the Ugaritic curve (Copenhagen corpus) comes from the edit-distance span matcher, so it shows how a lexical-matching method degrades without word boundaries, not how NeuroDecipher or Luo 2021's method does; the report states that. It belongs to the same question as Colin's research on the segmentation method. If that finds nothing usable, a fallback is to corrupt word boundaries at graded rates and feed the resulting words to NeuroDecipher (feasible, not built or tested). A date from Colin is still needed.
- **Reviewer points (2026-11-15; table in `docs/DECISIONS.md` section 5):** defensible with a stated limitation: relatedness gold of one cognate per word, noiseless versions scored on the noisy pool, noise words that are really cognates, 5% thinning leaving about 12 pairs, seed spread. Weak, with the handling decided: Gothic and Ugaritic differ in pool ratio (1.2 vs about 10) and seen share (29% vs 10%), so compare drops from each version's own baseline and report by split; the 0.10 threshold was set after the Gothic pilot, so it is a descriptive flag, not a gate; the Gothic gold check should sample about 35 pairs from the 717 and about 15 from the 149 outside them.
- **Where to run (2026-11-15):** no interactive session is needed. Log in to a PACE login node (GT VPN and Duo), use a clone of the team repo (not the older personal checkout), do the one-time setup, and submit with `sbatch`; Claude cannot log in to PACE, so a team member submits the jobs (`harness-prototype/docs/RUNNING.md`, section 6).
- **Built 2026-11-14 (PR 17):** the noiseless Ugaritic control file (`uga-heb.small.pairs_only.cog`: 221 pairs, 221 Ugaritic and 303 Hebrew words), written by `harness-prototype/scripts/make_pairs_only.py`. Not run.
- **Built 2026-11-14 (PR 16 in the team repo):** the Gothic running text (`gothic-dataset/out/got_text.jsonl`: 5,401 sentences, 55,336 words, 20,363 scored tokens, 3,207 scored types, known pool 1,093 Old Norse words) and the noisy relatedness files (`got-{non,ang,pgmc}.common.noisy.cog`: 250 pairs and 581 Gothic noise words in each; 4,375, 7,829 and 4,054 rows). Neither has been run with any method. How they are built and what to state when using them is in `gothic-dataset/README.md`.

## Project in one paragraph

Cognate-based decipherment methods report accuracy on single, favorable language pairs. We take pairs that are already fully read, corrupt the lost-language side along independent axes (sign values, segmentation, damage, relatedness and corpus size), and measure how accuracy degrades. Gold cognates are known at every severity, so scoring is exact. Deliverables: comparative degradation curves and a reusable harness. Methods: Luo et al. 2019 (NeuroDecipher, primary), a non-neural baseline, and LLMs prompted zero-shot.

## Status this week (Week 10, Nov 9 to 15)

- **Done:** corruption harness with all five axes (sign values, segmentation, damage, size, relatedness), scoring script, NeuroDecipher adapter, Ugaritic–Hebrew data audit, dependency audit, clean repo on GitHub, PACE-ICE environment working (49 tests passing in the repo).
- **Done (2026-11-09 and 11-10):** the sign-value and damage sweeps on Ugaritic–Hebrew with NeuroDecipher and the edit-distance reference: 33 cells with 5 seeds each (87 runs in seeds 1 to 3 on 29 cells, 66 more in seeds 4 and 5 on all 33; the other 4 cells have seeds 1 to 3 from the damage pilot), all on Tesla V100, all from code version 613fa728. The segmentation sweep ran with a stand-in method (18 CPU runs). Results are in Findings below and in the Progress Report page.
- **Done:** the Luo 2019 baseline reproduces within seed variation under the released protocol (5 seeds: flow True mean 0.681, mle mean 0.642, against the published 65.9%). Still to do: the paper's train-small, test-full protocol.
- **Still missing:** size, relatedness on Gothic and the Finnish control have not been run with NeuroDecipher (24 runs, built on the old protocol; superseded by the train-small, score-full grids of 2026-11-15: size 80 and relatedness 40 grid rows for Gothic, the Ugaritic size cells in the D27 grid); a non-neural baseline (Tier 2, owner Vivek); a method that reads unbroken text for a real segmentation result. The Gothic gold pairs are built automatically and not yet checked by hand (50 pairs shared out). The Slurm job scripts and the grid are done.
- **Result 2026-11-15/16 (clean-cell check of the full-file path, `docs/DECISIONS.md` D40): passed.** Five seeds, trained on the small Ugaritic file and scored on the full file (pool 39,451), Tesla V100, about 26 minutes each. NeuroDecipher, all 2,182 scored words: A@1 0.508 (sd 0.052), A@10 0.688, MRR 0.563; by split A@1 train_cognate 0.583, train_other 0.462, unseen 0.502. Old-protocol score of the same models: 0.636 (sd 0.032), against 0.642 earlier and 0.659 published, so the Luo reproduction holds. Edit-distance reference on the full file: A@1 0.564, A@10 0.731, MRR 0.611 (Levenshtein, corrected 2026-11-22 in D46; first reported as 0.509 / 0.776 / 0.589). So NeuroDecipher trained on the noisy file is below edit distance at zero corruption; the report shows the reference next to every curve. Seen words help little (0.583 vs 0.502), so the full-file score is mostly generalization.
- **Week 6 deliverables** (data in hand, one published method reproduced): Ugaritic–Hebrew in hand and the reproduction confirmed under the released protocol. Gothic–Old Norse was rebuilt because Luo 2021's data was never released.

## Plan and timeline

Week dates are inferred from the original Progress Report due date of Nov 28 (Week 12); the report was moved to Nov 13. Plan text is from the submitted proposal.

| Week | Dates | Plan | Status |
| --- | --- | --- | --- |
| 6 | Oct 12 to 18 | Acquire and normalize Ugaritic–Hebrew and Gothic–Old Norse data; stand up the environment; one published method run end to end | Ugaritic–Hebrew and environment done. Gothic data not available. |
| 7 | Oct 19 to 25 | Build the corruption harness, axes 1 and 2, scoring convention, A@1, A@10, MRR | Done. Harness, scorer and convention built; segmentation built later (2026-11-09) on Ugaritic running text. |
| 8 | Oct 26 to Nov 1 | All four axes, ordinal relatedness scale | Mostly done. All axes built; relatedness files built for Old Norse, Old English and Proto-Germanic (Latin dropped); not yet run. |
| 9 | Nov 2 to 8 | Reproduce published baselines at zero corruption; chance floor; Finnish control | Released-protocol reproduction done; paper protocol (train small, test full) still open |
| 10 | Nov 9 to 15 | Pilot one axis sweep, calibrate severities and seeds, freeze the design | Pilot done and the sign-value and damage sweeps finished (5 seeds). Levels not yet calibrated; design not frozen. |
| 11 | Nov 16 to 22 | Core tier: four axes on the primary method (the proposal's wording; we count five, size separately), five seeds per cell (about 100 runs) | Sign values and damage already have 5 seeds; size and relatedness remain. |
| 12 | Nov 23 to 29 | Progress Report due Nov 28; begin Tier 2 |  |
| 13 | Nov 30 to Dec 6 | Tier 2: non-neural baseline, Gothic–Old Norse |  |
| 14 | Dec 7 to 13 | Tier 3: LLM arm, memorization probe, pairwise interactions |  |
| 15 | Dec 14 to 20 | Headline claim, final report, harness release, presentation |  |

## Progress log

### 2026-11-10

- Ran seeds 4 and 5 of every sign-value and damage cell (66 runs, 33 cells, Tesla V100, about 18 minutes each). All 66 finished and the results are pushed (own repo, and PR 13 in the team repo). Every cell now has 5 seeds, except the clean cell (3 seeds; the bijective control at 0.636 matches it).
- Summary tables and figures remade with 5 seeds; the summary table gained two columns (median A@1 and the number of seeds with A@1 above 0.2), because NeuroDecipher either finds the alignment or does not. Progress Report page updated to the 5-seed numbers.
- With 5 seeds the picture sharpened: contiguous marked 10% is 0.428 ± 0.023 against 0.024 ± 0.028 unmarked; many-to-one is now clearly harder than one-to-many at 50 and 75% (intervals do not overlap); the contiguous marked cliff lies between 10% (5 of 5 seeds find the alignment) and 15% (1 of 5). Edge damage remains unclear (0.225 ± 0.158 marked, 0.137 ± 0.176 unmarked).

### 2026-11-09

- Built and tested the all-axes pilot grid (111 runs, tasks 0 to 110), the sweep status, collect, summarize and plot scripts, and the Slurm job script. Smoke test passed (six tasks). Ran the segmentation sweep with an edit-distance span matcher on Ugaritic running text (18 CPU runs).
- Ran seeds 1 to 3 of the sign-value and damage cells myself on PACE-ICE (87 runs, about 8.75 GPU-hours per seed), so Colin and Soham did not need to run anything. Ran into the PACE-ICE limit of 50 submitted jobs at once (each array task counts) and a pending reason that only means the queue is busy.
- Wrote the progress report draft (Progress Report page) including the list of differences from the proposal.

### 2026-10-23

- The five-seed Slurm rerun of the unmodified Luo 2019 config finished (one A40 per seed, about 23.7 minutes each). Top-1 at epoch 1500: `mle` mean 0.642 (std 0.058), `flow True` mean 0.681 (std 0.071). The published 65.9% sits inside both ranges, so the result reproduces within seed variation under the released protocol. The earlier 57.0% was a low draw.
- Downloaded the four Wiktionary extracts (about 295 MB) to a local gitignored folder and confirmed they contain what the Gothic dataset needs (see Findings).
- Noiseless Gothic diagnostic finished (one seed each, see the Gothic dataset build log page): without unpaired words NeuroDecipher scores A@1 0.53 and A@10 0.65 at lemma level (0.41 and 0.60 at stem level), against 0.07 and 0.18 with them, and clearly beats the edit-distance reference (A@1 0.26). So the pair is learnable and the noise was the problem. Lemma beat stem. Next: more seeds, and choose the Gothic file for the sweeps (noiseless or an intermediate noise level).
- Gothic pilot finished (see the Gothic dataset build log page): clean NeuroDecipher scores A@10 about 0.18 on both the lemma-level and stem-level noisy files (A@1 0.05 to 0.07), well above chance but below a naive edit-distance ranking (A@10 0.39 to 0.42). Lemma and stem do not differ clearly. A run takes about 22 minutes. The Gothic and Old Norse baseline is low, so we need to check the gold pairs and possibly use Proto-Germanic as the known language.
- Team split decided: Colin builds the test framework and assigns sweep batches; Ting Ya builds the Gothic dataset; baseline and LLM owners to be assigned.
- The 5-seed run of the unmodified Luo 2019 config was cut off together at epoch 650 to 680 of 1500 (most likely the session ended), so its numbers are interim only. See Findings.

### 2026-10-22

- Audited every dependency in the proposal: code and data for Luo 2019, Luo 2021, Berg-Kirkpatrick and Klein 2011, Gothic and Old Norse data. Results are under Findings.
- Rebuilt the project as one clean git repo with pinned third-party code, two small patches, checksummed data, setup scripts and docs. Pushed to a private GitHub repo.
- Set up the repo on PACE-ICE with a read-only deploy key. The environment setup ran and all 20 tests pass there.
- Started this Notion page.
- Found where scratch space goes: our project uses about 4 GB; the rest is other coursework and research data. Made the NeuroDecipher adapter delete its checkpoints after each run, because each one holds the whole lost by known flow matrix and a 100-run sweep would otherwise fill scratch.
- Wrote a script to run the published config with several seeds at once on one GPU, and a summarizer that reports each run's final scores plus mean and spread. Not yet run on PACE. Tests are now 24.

### 2026-10-16

- Built the corruption harness (sign values, damage, size), the scoring script, and a NeuroDecipher adapter.
- Installed NeuroDecipher on a Mac (CPU) and then on a PACE-ICE A40 GPU. It needed a one-line patch for newer PyTorch.
- Ran the published small Ugaritic–Hebrew config unmodified on the A40 (seed 1234): 57.0% top-1.
- Audited the Ugaritic–Hebrew files against the paper's Table 1.

## Findings so far

### Sign-value and damage sweeps, Ugaritic–Hebrew, 5 seeds (2026-11-10)

A@1 as mean ± 95% interval over seeds (the full tables are in the repo, `harness-prototype/results/sweep_summary.md`, and the Progress Report page).

- **Damage, lacunae marked.** NeuroDecipher falls from 0.64 clean to 0.43 at 10% (contiguous 0.428, uniform 0.426, edge 0.225) and is near chance from 30%. The edit-distance reference declines gradually (0.60 to 0.61 at 10%, 0.21 to 0.25 at 50%) and is above NeuroDecipher at every level.
- **Marking the lacunae matters** for contiguous damage (0.428 marked against 0.024 unmarked at 10%) and for uniform damage (0.426 against 0.158, intervals apart); not established for edge damage.
- **Cliff.** NeuroDecipher either finds the alignment or does not, so the mean hides a split. Contiguous marked: 10% finds it in 5 of 5 seeds, 15% in 1 of 5. The cause of the cliff is not investigated (training may fail to find the alignment, not lose information gradually).
- **Sign values.** A bijective relabelling costs nothing (0.636). Many-to-one falls steeply (0.499, 0.206, 0.088 at 25, 50, 75%); one-to-many holds near the control to 50% (0.625, 0.553) and falls at 75% (0.417). Many-to-one is harder at 50 and 75%.
- **Segmentation** (stand-in span matcher, not a decipherment method): declines gently from 0.677 to 0.610 as spaces are removed. NeuroDecipher cannot read unbroken text.
- Caveats: one dataset; the clean cell has 3 seeds; the intervals are still wide at the cliff cells; the differences between 20, 30 and 50% damage are not distinguishable.

### Luo 2019 reproduction (reproduced within seed variation, released protocol)

- Unmodified `UgaHebSmallNoSpe`, seed 1234, A40: **57.0%** top-1 (flow with edit), 55.2% for the maximum-likelihood ranking, on 221 cognates. Published: **65.9%**.
- **Different test set.** The paper trains on a random 10% subset and tests on the full dataset. The released config trains and scores on the 10% subset only, and the repo's evaluator cannot score the full file as shipped.
- **Seed variation (now measured, see below).** The method has local optima, and Berg-Kirkpatrick and Klein 2013 and Tamburini 2025 both note published numbers may be best-of-many-restarts.
- **Oracle input.** NeuroDecipher is told how many cognates exist. Tamburini 2025 removed that input when reproducing it and got 87.6% on his own, much less noisy, construction of the noisy setting, so his numbers are not comparable either.
- **Speed.** About 0.7 s per epoch on the A40, versus about 25 s on one CPU core. A full 1,500-epoch run should take roughly 20 to 30 minutes (extrapolated, full-run time not recorded).
- **Final 5-seed result (epoch 1500, 221 words of the small file).** `mle`: 0.656, 0.548, 0.629, 0.697, 0.679, mean 0.642, std 0.058. `flow True`: 0.715, 0.588, 0.624, 0.751, 0.729, mean 0.681, std 0.071. The published 65.9% is inside the 95% interval of the mean for both (0.570 to 0.714 and 0.593 to 0.769). The default-seed run's 57.0% (`flow True`) was a low draw. Which score row the paper reports is unknown.
- **What the spread means for the sweeps.** With a standard deviation of about 0.06 to 0.07 and 5 seeds, a cell's mean has a 95% interval of about plus or minus 0.07 to 0.09, so two cells need to differ by roughly 0.12 or more to be told apart. Ten seeds per cell would roughly halve the interval at twice the cost (about 280 runs, 110 GPU-hours at 24 minutes each, less if the adapter turns out faster).
- **Still open:** the paper's own protocol (train on the 10% subset, test on the full file) has not been run, so this is a reproduction under the released protocol only. Details are in `results/luo2019_repro_unmodified/summary.md` in the repo.

### Ugaritic–Hebrew data audit

- Clean UTF-8, tab-separated, Latin transliteration in ASCII. Symbols match the paper exactly (30 Ugaritic, 23 Hebrew). Cognate rows match (2,214).
- Token counts are 1.2% (Ugaritic) and 3.9% (Hebrew) below the paper's. Cause unconfirmed.
- 32 Ugaritic words appear in two rows, so the full file has **2,182 distinct scored words**, not 2,214.
- About 24% of cognate rows have two or more Hebrew cognates, so a hit means any one of them.
- Both files are word lists, not running text, so the segmentation axis cannot use them.
- The small file is a random 10.3% sample, but **154 of its 514 "non-cognate" Ugaritic words have a cognate in the full file**. The 221 gold items are unaffected, but the small file's noise is not purely non-cognates.
- Word length: median 4, mean 3.8. At 50% unmarked deletion, uniform damage erases 8.8% of scored words outright, while contiguous or edge damage erases under 0.2%. The mean characters left is the same, so the uniform versus contiguous contrast is partly an erasure-rate contrast.

### Dependency audit: what exists and what we build

| Item | Status |
| --- | --- |
| Luo 2019 code and Ugaritic–Hebrew data | Available (NeuroDecipher repo). Runs on A40. |
| Luo 2021 training code | Research snapshot in `xib` (branch `tacl` for training, `dev` for Gothic data prep). No data. Not needed: it is not a method under test in the proposal. |
| Luo 2021 release repo | Pretrained embeddings and Iberian data only. Issue asking for the code has been open since March 2021. |
| Gothic–Old Norse, Proto-Germanic, Old English cognate data | Not released anywhere we found. Must be built. |
| Berg-Kirkpatrick and Klein 2011 | No code found. Candidate substitute: Tamburini 2025 CSA\_OptMatcher (GPL-3.0, same data format, includes Ugaritic–Hebrew files, needs his EditDistanceWild package). |
| LLM arm | New code. |

**What we build, with rough estimates (not measurements):** Gothic data pipeline 2 to 4 days; known-language wordlists for relatedness 1 to 2 days; baseline adapter 1 to 3 days; segmentation and relatedness axes 1 to 2 days each; paper-protocol evaluation about 1 day; sweep driver and curves 2 to 3 days; LLM arm several days.

**Data sources for the Gothic build:** [UD Gothic-PROIEL](https://github.com/UniversalDependencies/UD_Gothic-PROIEL) (text with lemmas), Wiktionary extracts from [kaikki.org](http://kaikki.org) (Gothic 45.2 MB, Proto-Germanic 64.7 MB; these per-language files are marked deprecated and will be removed, so archive them soon), and the Luo 2021 appendix for the recipe (stems of at least four characters from Wiktionary descendant trees). Verified 2026-10-23: the extracts do include a descendants field (5,561 of 5,764 Proto-Germanic entries). Walking those trees gives 1,238 Proto-Germanic sets with both a Gothic and an Old Norse descendant (1,421 with Gothic and Old English, 1,061 with all three), about 2,082 distinct Gothic words and 5,286 Old Norse words across the sets. Gothic headwords are in Gothic script, and nearly all have a Latin romanization form.

### Inconsistency in the proposal

The Core tier says four axes on Ugaritic–Hebrew. Only three are runnable there: sign values, damage, and corpus size. Segmentation needs running text and relatedness needs other known languages with gold cognates. Both were moved to Tier 2 on Gothic, but that rested on our data audit, not on a search for other data: Ugaritic running text exists (Copenhagen Ugaritic Corpus) and Semitic cognate data might be buildable. To be checked.

### Compute

- PACE-ICE Slurm settings (read from a running job): account `cse`, partition `coc-gpu`, QOS `coc-ice`, request `gpu:a40:1`. The partition allows up to 16 hours per job. The OnDemand form's default is 2 hours, and the session kills everything started in it.
- Five seeds run at once on one A40 gave no speedup: about 1.1 s per epoch in total, versus 0.7 s for one alone, and the first attempt was killed at about an hour. Rerun as a Slurm job array, one seed per job.
- NeuroDecipher needs a CUDA 11 build of PyTorch on the A40 (`torch 1.12.1+cu113`). The default Linux wheel does not support it.
- Two patches carried in the repo: CPU lengths for `pack_padded_sequence`, and a lazy `tensorflow` import in `dev_misc`.
- Measured: one full 1,500-epoch run on an A40 took 23 min 43 s (Slurm accounting). About 100 core runs is therefore about 40 GPU-hours, feasible as a Slurm job array. Wall-clock time depends on how many A40s the queue gives us at once. On CPU it would have been about 1,000 hours.

## Study notes: NeuroDecipher (Luo et al. 2019) and our reproduction

Written from our Oct 23 discussion. Plain-language notes. Anything we have not confirmed is marked as unverified.

### The task

NeuroDecipher takes two word lists with no translations between them: words of a lost language (Ugaritic) and words of a known, related language (Hebrew). For each lost word it must decide which known word is its cognate, meaning a word that descends from the same ancestor, like English night and German Nacht. It is scored by accuracy: the share of lost words that have a cognate and whose top choice is a correct cognate. The answers are never used in training. They are used only to score the result.

### The model: a character-level sequence-to-sequence network

A sequence-to-sequence model reads one sequence and writes another. Here it reads a Ugaritic word and writes a Hebrew word. Character-level means the units are single letters, not whole words, which suits cognates because related words differ by regular sound changes (one letter becomes another, a letter drops out). The reader half, the encoder, is a bidirectional LSTM. An LSTM is a recurrent network with gated memory that carries information along a sequence. Running one left to right and another right to left gives every letter a vector that summarizes it in the context of the whole word. The writer half, the decoder, is a one-direction LSTM that produces the Hebrew word letter by letter. At each step it uses attention: it scores every encoder vector for relevance and takes a weighted mix of them, a soft pointer to the Ugaritic letters that matter for the letter it is about to write. The paper adds a monotonic regularizer that pushes the pointer to move left to right without jumping around, because sound change mostly preserves letter order. Sizes in the config: 250-dimensional embeddings and hidden states, one layer.

### How it learns without answers

The model can give a probability to any Hebrew word given a Ugaritic word, by multiplying its letter probabilities. Training is a loop of two steps. In the pairing step, every Ugaritic and Hebrew word pair gets a cost: early on the negative log probability, and from round 6 an expected edit distance between words the model would write and the real Hebrew word. A minimum-cost flow solver then picks the cheapest set of pairs overall, under global constraints. In the training step, the model is trained to produce the chosen pairs. The bet is that related languages share regular sound correspondences, so even partly right pairs teach the model something, which improves the next pairing. The constraints stop a degenerate solution such as every word matching the same word. Round 1 treats all pairs as equally possible. The number of pairs trusted grows by 50 each round up to the cognate count (221 for the small file), and the model weights and optimizer are reset every round (10 rounds of 150 epochs).

### The capacity setting

In the flow graph each Ugaritic word can be used once, and capacity limits how many Ugaritic words may map to one Hebrew word. Strict one-to-one is capacity 1. The paper says the Ugaritic data often has several cognates for the same word and that relaxing the capacity to 3 gave a better result. So it was an empirical choice by the authors, not derived. The released config uses 3, and we keep it because we are replicating.

### Noiseless versus noisy

In the noiseless setting only true cognate pairs are given (every Ugaritic word has a Hebrew partner). That is the easy case and the one Berg-Kirkpatrick and Klein (2011) used. In the noisy setting the word lists also contain unpaired words in both languages, which is the realistic case from Snyder et al. (2010). The paper reports 93.5% noiseless and 65.9% noisy for Ugaritic and Hebrew. We are working on the noisy setting: the small file has 514 Ugaritic words with no cognate and 3,800 Hebrew words with no partner. The paper also reports Linear B to Greek (84.7% and 67.3%) and Romance cognate detection (91.6% average).

### What the repo gives us, and what is unverified

We have the code (model, flow solver, training, evaluation), the full Ugaritic and Hebrew file, the 10% subset the author says he trained on, and one config. The config matches the paper on several settings: 250-dimensional sizes, a universal character inventory of 50, capacity 3, flow momentum 0.25, and the norm-control ratio 0.2. One setting looks different: the paper says the alignment regularization weight is 0.5, while the config uses the code default of 1.0 (unverified whether these are the same quantity). The repo was published in 2021 and the paper is from 2019, so we cannot confirm it is the exact code that produced 65.9%. It ships only this one config: no noiseless Ugaritic config and no Linear B config.

### Why our scores differ so much between seeds

A seed fixes the random starting point: initial weights, the order of training batches, and dropout. The loop feeds each round's chosen pairs into the next round, so a small difference early can lock the model into a better or worse alignment, and that compounds over 10 rounds. Berg-Kirkpatrick and Klein (2013) describe the same sensitivity. Our first run (seed 1234, the code default) scored 57.0%. Seed 1 scored 71.5%. A five-seed rerun then finished with flow True scores from 0.588 to 0.751 (mean 0.681, std 0.071) and mle scores from 0.548 to 0.697 (mean 0.642, std 0.058), so the 57.0% was a low draw. The seed numbers themselves mean nothing. What matters is the spread, which also tells us how many seeds each experiment needs.

### Paper protocol versus ours

The paper says it trained on a random 10% subset of the corpus and tested on the full dataset, so the trained model is applied to all Ugaritic words against all 41,000 Hebrew words, including words it never saw. We do not do that. We train on the small file and score the 221 cognates from that same file against its 4,103 Hebrew words. That is unsupervised, since answers are never used in training, but the test words are the training words and the candidate list is ten times shorter, which is probably easier. This is not a compute limit. The released code builds one vocabulary from one file and uses it for training and scoring, and the decoder's word-scoring structure is built from that Hebrew list when the model is created. The model weights themselves depend only on letters, not on the word lists, so the trained model can be applied to a larger list. Doing that needs new code (rebuild the vocabulary and scoring structure for the full file, then rank), which we estimate at about a day and have not written yet. Some details of the paper's procedure are unspecified, so part of it would be our best guess.

## Study notes: how each corruption axis is built and scored

Written 2026-11-09 from our discussion. Plain-language notes. What is built is described from the code (`harness/corruption.py`, `harness/evaluate.py`); what is planned is marked as proposed and still needs team agreement.

### How an axis is built, and how all axes are scored

An axis is a function that takes the clean dataset, a severity and a seed, and returns a damaged copy of the lost-language side. The answer key never changes and the known side is untouched. The same seed gives the same result, the function records what it did (for example how many words now look identical), and several axes can be applied in turn. A method then reads the corrupted run folder and writes a ranked list of known-language words for each lost word.

The scorer is the same for every axis. A lost word is scored only if it has at least one gold cognate. A hit at rank k means any gold cognate is among the first k candidates. We report A@1, A@10 and MRR, and the chance floor (what a random ranking would score). Words that corruption erased entirely count as misses by default, so severities stay comparable. What changes from axis to axis is what the method sees, not how it is scored. The exceptions are the unrelated-language control and segmentation, described below.

### Axis 1: sign values (built)

It changes the labels of the lost language's signs, which imitates not knowing what each sign stands for, or a method relying on remembered spellings. The function collects the signs used on the lost side, builds a table from each sign to a new label (taken from a private Unicode range, so labels cannot clash with real letters), and rewrites every word through the table. Severity is the fraction of signs affected. There are three modes:

- **Bijective.** Every sign gets a fresh label. No information is lost, so a method that treats characters as opaque symbols (NeuroDecipher) should be unaffected. This is a control. An LLM that relies on memorized spellings should break, which is the memorization probe.
- **Many-to-one.** A fraction of the signs are merged in pairs, so two different signs share one label. Information is lost, the inventory shrinks, and some words become identical.
- **One-to-many.** A fraction of the signs are split into two variant labels, picked at random for each occurrence (like handwriting variants of one letter). One sign then has several surface forms.

**How to test the modes (proposed).** Run them as separate curves, not mixed: bijective once at 100% as the control, many-to-one at 25, 50 and 75% of the signs, and one-to-many at 25, 50 and 75%. That is 7 cells, so the mode and the severity are not confounded. Mixing the two modes is the pairwise combination the proposal plans for Week 14, done by applying the axis twice. **Scoring** is the standard scorer against the original cognates. The one effect to watch is that words which become identical receive identical rankings, so at most one of them can be right when their gold differs. The stats record how many words collided.

### Axis 3: damage (built)

It deletes characters from lost-side words, which imitates broken inscriptions. The severity is the rate of characters deleted. The pattern decides which characters:

- **Uniform:** each character is deleted independently with probability equal to the rate.
- **Contiguous:** one stretch per word, anywhere in it, of about rate times the word length (a short word at a low rate may lose a character only some of the time, so the average matches the rate).
- **Edge:** one stretch anchored at the start or the end of the word, like a broken edge. The proposal's Table 1 says "uniform vs. contiguous spans with edge loss", which we read as these three patterns.

The second switch is **marked** or **unmarked**. Marked puts a lacuna symbol where each character was, so the method knows a character is missing. Unmarked silently removes it, which also corrupts the word length. Real output of the code at rate 0.3 on three Gothic words (seed 4):

| Pattern | Marked | Unmarked |
| --- | --- | --- |
| Original | frijonds, hlaifs, gudjis | frijonds, hlaifs, gudjis |
| Uniform | f░ijonds, hl░ifs, ░ud░is | fijonds, hlifs, udis |
| Contiguous | f░░jonds, ░░aifs, gudji░ | fjonds, aifs, gudji |
| Edge | ░░ijonds, hlaif░, gudji░ | ijonds, hlaif, gudji |

The proposal's damage axis is 3 patterns times 2 modes, 6 variants, at 10, 20, 30 and 50% (our reading of Table 1). Each variant is its own curve over several rates. **Scoring** is the standard scorer against the original cognates. A word erased completely (possible only when unmarked) is removed from the corpus and counts as a miss, so the damage curve includes the cost of erasure. The harness can also score only the surviving words.

### Axis 4, size half: corpus size (built)

It keeps a random fraction of the lost-language words. Words removed this way are not scored, so they do not count as misses. The curve shows how accuracy depends on the amount of text. The proposal's levels are 50, 25, 10 and 5% of the corpus.

### Axis 4, relatedness half: which known language (data built, axis not yet in the harness)

This axis does not damage the lost side. The lost-language words stay the same and the known language changes, from close to distant, so the harness needs no new corruption: the sweep just picks a different known-language file. For Gothic we have the files: Proto-Germanic (the ancestor), Old Norse, Old English, all on the same 717 Gothic words. The proposal's order is Old Norse, Old English, Latin, unrelated (Finnish), fixed from attested subgrouping so we do not use Luo 2021's own closeness measure. Latin needs one more download (not yet approved): the Proto-Indo-European extract is 12.6 MB, and the Latin words come from its descendant trees, so the 1.25 GB Latin extract is not needed. A Finnish word list needs a source: the Wiktionary Finnish extract is 4.7 GB (it includes every inflected form), so a smaller source is needed (for example lemmas of a Finnish treebank, with Germanic loans removed using a Wiktionary category list).

**Ugaritic–Hebrew.** The proposal's ladder (Old Norse, Old English, Latin, unrelated) and its Finnish control are for Gothic, and it names no ladder for Ugaritic, although its Core tier lists four axes on Ugaritic–Hebrew. Our data audit found only Hebrew for Ugaritic, so we had been planning relatedness on Gothic only. That conclusion came from the audit, not from a search for other data. A quick web search on 2026-11-09 found no ready dataset pairing Ugaritic with Arabic, Aramaic or Akkadian cognates (not exhaustive: there are scholarly articles on such cognates, and Akkadian and Ugaritic texts exist in parallel). A Semitic ladder would have to be built, and we have not checked whether Wiktionary supports it.

**Scoring** is the standard scorer, once per known language, against that language's gold cognates.

**Equalizing the vocabularies (agreed to follow Luo).** Luo 2021 chose the number of known stems to be about the same as for the real close relative (600, since Proto-Germanic has 613), to remove the effect of vocabulary size. Our three files have 924 (Old Norse), 1,487 (Old English) and 724 (Proto-Germanic) known words, and 1.35, 2.13 and 1.03 cognates per Gothic word. Checked with the harness: the chance floor for A@10 is already almost the same for all three (0.0146, 0.0142, 0.0142), because the larger pools come from more spellings of the same word. To equalize anyway, one option is to keep one randomly chosen cognate per Gothic word, which gives pools of 688, 698 and 705 words and the same floor. That changes the rule that any listed cognate counts as a hit, so it is a choice to confirm. The Finnish word list would be cut to the same size.

**Finnish control: built 2026-11-09.** 717 Finnish lemmas (nouns, verbs and adjectives of UD Finnish-TDT, most frequent first), with 862 candidates removed as Germanic loans using four Wiktionary category lists (4,413 titles). Three files, one random pairing per seed, in the local folder `finnish-control/out/`. With the edit-distance reference on one seed the control scores A@10 0.014 against a chance floor of 0.0139, as it should. It is tasks 108 to 110 of the pilot grid. The design below is what was implemented.

**Scoring Finnish.** Finnish has no cognates, so there is no gold. The control should show what a method does when there is nothing to find. Proposal: pair each Gothic word with a random Finnish word (fixed seed, several draws) and score normally. The expected A@k then equals the chance floor, which checks the floor under the method's own behaviour (NeuroDecipher is told to find a fixed number of matches, so it will output wrong ones). Also record the method's own confidence in its best matches, to compare with the related languages. Finnish words that are loans from Germanic must be excluded, since they are not unrelated.

**Which unrelated language (proposed).** The proposal names Finnish. Luo 2021 used six languages for its closeness experiments: Spanish, Arabic, Hungarian, Turkish, Latin and Basque, taken from the Book of Genesis (most frequent stems). Basque is a true isolate with no Germanic loans (it has Latin and Romance ones). Hungarian and Finnish are both Uralic, and Finnish has ancient Germanic loanwords. Turkish and Arabic belong to unrelated families. Decision: Finnish only, as in the proposal, excluding Germanic loans. No second control. Each needs a word list sized like the equalized Gothic files; the source is not chosen and downloading needs approval.

### Axis 2: segmentation (built 2026-11-09 for Ugaritic running text, with a reference method)

**Discrepancy between the proposal and the implementation.** The proposal's Table 1 describes two steps, "remove spaces, then all line and punctuation divisions". We implemented Luo et al. 2021's graded whitespace ratio instead (the fraction of word boundaries kept: 100, 75, 50, 25, 0%), plus one extra level that also removes the line breaks, which is the proposal's second step. Reason: Luo's levels give a finer curve and are comparable to his published numbers. The report must state this change.

This imitates running text whose word boundaries are unknown. The model is Luo 2021: Gothic running text (Wulfila Bible, 40,518 unsegmented words), with each true word space kept with a probability of 0, 25, 50 or 75% (the whitespace ratio) and the rest removed. The proposal's Table 1 describes the manipulation as "remove spaces, then all line and punctuation divisions"; Luo's graded whitespace ratio is a finer version of the same idea, and we can use both. Our plan is to apply them to UD Gothic-PROIEL, which gives running text with true boundaries, and to Ugaritic if its running text can be obtained (see below). Each sentence becomes a string of words, and for each gap we keep the space with the chosen probability, so low settings give long unbroken chunks. Keeping all spaces is the zero-corruption case. The ground truth for each scored word is its position in the chunk and its known-language cognate.

**Inflected forms, and why that leads to stems.** A dictionary list holds each word once in its base form: Gothic *dags* (day). In running text a word appears with endings that depend on grammar: *dags*, *dag*, *daga*, *dagis*, *dagos*, *dagans*. The known-language list holds one form, Old Norse *dagr*. To match any of those tokens to *dagr*, a method has to see that the shared part is *dag*, the stem, and ignore the ending. That is why Luo matches stems: he gives the known side as stems and the model estimates the stem and its span on the Gothic side. Our word-list axes avoid the problem because both sides are base forms. Running text is a different kind of data, with its own zero-corruption starting point.

**How Luo handles chunks.** NeuroDecipher (Luo 2019) reads word lists and cannot take unbroken chunks. Luo 2021 is a different model that learns the segmentation and the cognate alignment together: it considers spans of 4 to 10 characters of the text, matches each against known-language stems with a learned phonetic edit model, and uses a coverage regularizer. He compared against NeuroDecipher only at full whitespace, where NeuroDecipher can run. We cannot assume his code runs: it is a research snapshot, never cleaned, and untested on our side.

**Scoring (follow Luo).** A prediction is a stem and a span. It counts as correct only if the stem is correct and the predicted span starts at the word's first letter and is a prefix of the true span. He reports P@10. The harness would need a new scorer for this, and the known-side stems (we have rough rules) must be provided.

**Which part is Tier 2.** The proposal lists segmentation among the four Core axes on Ugaritic–Hebrew. The Ugaritic file we have is a list of words, so we moved the axis to Gothic, which is Tier 2. That was not researched properly. A free Ugaritic running-text corpus exists: the Copenhagen Ugaritic Corpus (GitHub DT-UCPH/cuc, version 0.3.0: 342 KTU texts, with word nodes and boundary nodes for breaks and rulings; a Hugging Face mirror, AlexWalhai/CUC, has a 0.56 MB parquet file with one row per line, in scholarly Latin transliteration with word dividers and also in cuneiform; the licence is CC BY-NC 4.0 on both, checked 2026-11-09, which is fine for coursework with attribution). If its words can be matched to the Snyder word list (transliteration conventions differ and the words are inflected), segmentation could stay in Core, with NeuroDecipher expected to fail at some severity, which the proposal accepts as a result ("a method unable to accept a corrupted input fails at that severity"). Not checked yet; downloading needs approval. It needs three things: the running-text file, the span scorer above, and a method that accepts chunks. The candidates are Luo 2021's model (if its code can be made to run) and the LLM arm (Tier 3). So realistic results for this axis come late, and it is the first thing at risk if time runs out.

### Severity levels per axis: the proposal and our pilot (2026-11-09)

| Axis | Levels in the proposal (Table 1) | Our pilot | Issue |
| --- | --- | --- | --- |
| Sign values | None given: "relabel via a novel inventory; add many-to-one and one-to-many mappings" | Bijective 100% (control); many-to-one and one-to-many at 25, 50, 75% of the signs | The levels are ours. Many-to-one at 100% merges every sign in pairs (30 signs become 15) |
| Segmentation | Remove spaces, then all line and punctuation divisions (two steps) | Not in the pilot. Plan: words separated (zero), spaces removed, all divisions removed; Luo's graded ratio optional | Luo's levels (0, 25, 50, 75% of the spaces kept) are finer than the proposal's |
| Damage | 10, 20, 30, 50%; uniform vs contiguous spans with edge loss; marked vs unmarked | Contiguous marked at 5, 10, 15, 20, 30, 50%; the other five variants at 10 and 20% only | Inconsistent: the variants are not compared at the same levels, and their cliffs may not lie between 10 and 20% |
| Relatedness | Known languages at increasing distance to an unrelated control; ladder Old Norse, Old English, Latin, unrelated | Proto-Germanic, Old Norse, Old English (Latin and Finnish later) | By subgrouping, Gothic is East Germanic and both Old Norse (North) and Old English (West) belong to the other branch, so the Old Norse before Old English order is not supported by subgrouping |
| Size | 50, 25, 10, 5% of the corpus | The same | On the small Ugaritic file (221 gold words) the cells hold about 111, 55, 22 and 11 gold words, too few to measure well |

Levels should not be tuned to one method: NeuroDecipher is at the floor from 30% damage, but the edit-distance reference is still declining at 50%, and the study is about comparing methods. That is why the proposal's levels stay and the cliff region is added on top.

### Pilot sweep for all axes, built up by axis (2026-11-09)

| Axis | Cells in the pilot | New cells | New runs (3 seeds) | Status |
| --- | --- | --- | --- | --- |
| 1. Sign values (Ugaritic) | bijective 100% (control); many-to-one 25, 50, 75%; one-to-many 25, 50, 75% | 7 | 21 | Built, tasks 9 to 29 |
| 2. Segmentation (Ugaritic running text) | Luo's levels: fraction of spaces kept 100, 75, 50, 25, 0%, plus 0% with line breaks removed. Not in the Slurm grid: it has its own CPU sweep with an edit-distance span matcher (NeuroDecipher cannot read unbroken text) | 6 | 18 (CPU, about 15 minutes) | Built and run, see the result below |
| 3. Damage (Ugaritic) | Done earlier: clean plus contiguous marked at 10, 20, 30, 50% (5 cells, 15 runs). New: contiguous marked 5 and 15%; then all five other variants (contiguous unmarked, uniform marked, uniform unmarked, edge marked, edge unmarked) at 10, 20, 30, 50% | 22 | 66 (plus the 15 done) | Built, tasks 42 to 107 |
| 4. Relatedness and size | Relatedness on Gothic: Proto-Germanic, Old Norse, Old English (3 cells, 9 runs) and the Finnish control (1 cell, 3 runs). Size on Ugaritic: keep 50, 25, 10, 5% (4 cells, 12 runs) | 8 | 24 | Built, tasks 0 to 8, 30 to 41 and 108 to 110 |
| Total |  | 37 | **111** (126 with the damage pilot), plus 18 CPU runs for segmentation |  |

The earlier 78-run plan by run type, with GPU-hour estimates (superseded by the 111-run grid above):

Goal: one reduced sweep of every axis that a method can run now, 3 seeds per cell. The numbers are estimates.

| Axis | Cells | Runs | GPU-hours (estimate) |
| --- | --- | --- | --- |
| Sign values (Ugaritic) | bijective 100%; many-to-one 25, 50, 75%; one-to-many 25, 50, 75% | 21 | about 7 |
| Damage (Ugaritic) | already done: contiguous marked at 10, 20, 30, 50%. Add 5% and 15% contiguous marked, and contiguous unmarked, uniform marked, uniform unmarked, edge marked, edge unmarked at 10 and 20% | 36 | about 12 |
| Size (Ugaritic) | keep 50, 25, 10, 5% of the words (the proposal's levels; the 5% cells score only 10 to 20 words) | 12 | up to 4 |
| Relatedness (Gothic, noiseless, equalized) | Proto-Germanic, Old Norse, Old English; Finnish later | 9 | about 2 |
| Segmentation | not in the pilot: needs the running-text file, the span scorer and a method that accepts chunks | none | none |

About 111 runs and about 36 GPU-hours, the same size as the array that just ran on seven GPUs at once. **Built 2026-11-09, CPU steps tested locally, not yet run on a GPU:** `slurm/pilot_axes.sbatch` with the checked-in grid `slurm/pilot_axes_grid.tsv` (111 runs: relatedness tasks 0 to 8 and 108 to 110, sign values 9 to 29, size 30 to 41, damage 42 to 107), and the equalized Gothic files `got-{pgmc,non,ang}.common.single.pairs_only.cog` (705, 688 and 697 known words, one cognate per Gothic word). The summarizer now reads several result folders. Two things seen in the local test: the edit-distance reference scores at the floor on every sign-value cell, because the axis relabels all signs and the reference compares spellings, so only NeuroDecipher is informative for that axis; and keeping 10% of the words leaves only 29 scored words, so those cells will be noisy. Gothic relatedness with the edit-distance reference alone already orders the languages as expected (A@1 0.53 Proto-Germanic, 0.27 Old Norse, 0.29 Old English; one seed).

## Study notes: can all four axes run on Ugaritic–Hebrew? (feasibility, 2026-11-09)

The proposal's Core tier puts four axes on Ugaritic–Hebrew. What each needs:

| Axis | Status on Ugaritic–Hebrew | What it needs |
| --- | --- | --- |
| Sign values | Runs now | Nothing |
| Damage | Runs now | Nothing |
| Size | Runs now | Nothing; levels should be the proposal's 50, 25, 10 and 5% |
| Segmentation | Looks feasible: the corpus matches the cognate file (see the match result below) | The corpus (one 0.56 MB file, CC BY-NC 4.0); a mapping from its scholarly transliteration to the ASCII transliteration of our cognate file; matching its words to the 2,214 cognate rows; a scoring rule. Its word nodes and boundary nodes fit the proposal's "remove spaces, then all line and punctuation divisions" |
| Relatedness | No data. Building a Semitic ladder is a research-sized job | Gold cognates for Ugaritic with Aramaic, Arabic and Akkadian (Hebrew is Snyder's data) |

**Segmentation caveat.** NeuroDecipher reads word lists. Once words are merged into unbroken chunks it cannot produce a meaningful answer, so its curve on this axis would be a failure by construction. The proposal accepts that, but the informative segmentation curves come from methods that accept unbroken text (Luo 2021's model if it runs, the LLM arm, possibly the non-neural baseline).

**Relatedness on Ugaritic.** By the standard classification, Hebrew and Aramaic are Northwest Semitic like Ugaritic, Arabic is Central Semitic, and Akkadian is East Semitic, which gives a natural ladder. The data is the problem. Wiktionary has extracts for Ugaritic (1,271 senses), Akkadian, Arabic and Aramaic, but kaikki has no Proto-Semitic file, so the descendants-tree method we used for Gothic is not available. Cognates would have to be read out of the etymology text, where they are written in several scripts, or taken from a scholarly lexicon that is not open. The Starostin Semitic database (Militarev and Kogan) is not among the downloads on that site. A quick search found nothing else. Unlikely before the progress report, so relatedness stays on Gothic, where the proposal's ladder exists.

### Ugaritic corpus match result (2026-11-09)

Downloaded with your approval: `data/cuc.parquet` from Hugging Face AlexWalhai/CUC (574,013 bytes, SHA-256 77100700b4179edadab48202a0d572463b267fda65566b73b66098182140844c, CC BY-NC 4.0) into the local folder `Team Project/ugaritic-corpus/raw/`, which is not in any repo. The script `scripts/match_cuc.py` there converts the corpus transliteration to the cognate file's ASCII symbols and counts matches. Results:

- The corpus has 7,616 lines, 279 tablets and 27,060 word tokens (5,291 word types). 92.7% of tokens contain only readable signs.
- The cognate file has 7,235 Ugaritic word types, 2,182 of them with a Hebrew cognate (the gold).
- **77.1% of readable tokens are words of the cognate file, and 12,131 tokens (48.3%) are words that have a Hebrew cognate.** That is usable gold running text.
- 1,183 of the 2,182 gold words (54%) occur in the corpus, including 115 of the 221 gold words of the small file. 274 of the 279 tablets contain at least one gold token.
- Mapping caveat: 23 of the 30 symbols are the same or obvious. The other seven were assigned by trying all 5,040 permutations and keeping the one that matches the most word types (3,294, against 3,250 for the runner-up). The rare letters (ḏ, ṡ, ġ and ẓ) are therefore not pinned down; the differences between the best mappings affect few words.
- Matches are by spelling only, so some are spurious. Several of the most frequent gold tokens are one letter long (for example "d", "u", "p", and "\$", which is š). Some are real particles and some may be fragments of damaged text. A minimum length or a check of the one-letter cases is needed before using them.
- The corpus separates words with a dot (the divider in the script) or a space (editorial). The proposal's manipulation, "remove spaces, then all line and punctuation divisions", can be applied directly.

What remains for a segmentation axis on Ugaritic: filter the matches, decide the protocol and levels, a scorer for running text, and a way for each method to read unbroken text (see the next section).

### Segmentation sweep result (2026-11-09, reference method)

Built and run: `harness/text.py` (dataset and boundary corruption), `harness/evaluate_text.py` (Luo's span rule), `harness/text_baselines.py` (edit-distance span matcher) and `scripts/segmentation_ref_sweep.py` in the harness repo; the running-text dataset (7,465 lines, 334 tablet columns, 27,060 words, 11,409 scored words, known pool 2,767 Hebrew words) comes from `ugaritic-corpus/scripts/build_text.py`. Six levels at 3 seeds, mean A@1 / A@10:

| Level | Meaning | A@1 | A@10 |
| --- | --- | --- | --- |
| 1.0 | words separated (zero corruption) | 0.677 | 0.860 |
| 0.75 | 75% of the spaces kept | 0.660 | 0.851 |
| 0.5 | 50% kept | 0.645 | 0.842 |
| 0.25 | 25% kept | 0.627 | 0.832 |
| 0.0 | no spaces | 0.610 | 0.821 |
| 0.0 and lines joined | no spaces and no line breaks | 0.585 | 0.810 |

The drop is gradual and small for this method, which works on letters and does not need boundaries. It says little about NeuroDecipher (which cannot read unbroken text) or Luo's model. The intervals are almost zero because the matcher is deterministic. Details in `results/segmentation_ref/summary.md`.

### Segmentation harness: what we would build (proposed, 2026-11-09)

The harness is our own code, so we can build the segmentation axis into it. It needs four pieces:

1. **A running-text dataset type:** lines of words, each word with its gold cognates (from the corpus match above).
2. **The corruption:** zero is the fully segmented text; then remove the spaces (dividers and editorial spaces); then remove the line and punctuation divisions as well (the proposal's manipulation). Luo's graded whitespace ratios (keep a fraction of the spaces) can be added as extra levels.
3. **A scorer for running text, following Luo:** a prediction is a known word and a span; it counts only if the word is a gold cognate and the span starts at the word's first letter and is a prefix of it. Report A@1 and A@10.
4. **One adapter per method** that turns unbroken text into predictions.

**Does this solve the NeuroDecipher problem?** Only half. The harness can create and score the corrupted text, but NeuroDecipher still cannot read it. There are two ways to handle that: (a) put a simple documented segmenter in front of it and run it on the guessed words, which measures the segmenter and NeuroDecipher together, so the segmenter must be the same for every method that needs one; (b) report NeuroDecipher as failing at the first severity, which the proposal allows, and take the informative curves from methods that read unbroken text (Luo 2021's model if it runs, the LLM arm). The choice is a team decision. Earlier rough estimate for the corruption, dataset type and scorer: 1 to 2 days (not measured); the front-end is extra.

## Study notes: what "zero corruption" means for Ugaritic–Hebrew

Every degradation curve starts at the untouched dataset (severity 0), and every other point is read against it, so we must fix once what "untouched" means.

**The facts.** Decipherment is unsupervised: the method sees both word lists, never the answer key (except the number of cognates). So scoring on the same words it was run on is normal here and does not leak answers. This differs from supervised learning, where a held-out test set is needed. The released code trains and scores on the small file (221 cognate words). The paper's text says it trains on that 10% subset and tests on the full file. So the code and the paper's description differ, and the "full file" test measures something else: whether the trained model also matches words it never saw.

| Option | For | Against |
| --- | --- | --- |
| A. Small file for both (proposed) | Matches the released code, already reproduced, cheapest, the same for every method | Not the paper's described test set |
| B. Train small, score on the full file | Matches the paper's wording | The shipped code cannot do it, and we would need a rule for corrupting training versus test words |
| C. Full file for both | Less noise | Much longer runs; not what the paper reports |

**How to decide.** The study needs a baseline that is identical for every cell and every method, and that we can afford. Choose A, state the ceiling we measured (0.64 plus or minus 0.06), and list B as a limitation. If time allows after the pilot sweep, also run option B at zero corruption only (5 seeds): train on the small file and score on the full file. That measures how well the model matches words it never saw, and it tells us whether the published 65.9% came from that protocol. It needs new scoring code and does not extend to the corruption sweeps, so it is an extra, not a requirement. Related choices: the harness ranks by the model's own likelihood, which does not use the answer key, while the published flow ranking does; and NeuroDecipher is told how many cognates exist, which we keep as published and report.

## Study notes: seeds per cell

A **cell** is one setting of the experiment, for example damage at 20% with NeuroDecipher on Ugaritic. A **seed** is one repeat of that cell with different randomness (the model's start and the random corruption). The mean over seeds is the point on the curve, and the spread gives its error bar.

**Why not 10 by default.** Each run takes about 24 GPU-minutes. About 20 cells at 5 seeds is about 100 runs, about 40 GPU-hours, and 10 seeds doubles it to about 80, before the baseline and the LLM arm repeat the sweep. Ten seeds shrink the 95% interval by about 40%, not half. On noisy Ugaritic (sd about 0.06 to 0.07) two 5-seed cells must differ by about 0.12 to be told apart, and with 10 seeds by about 0.07.

**Proposed rule.** Use the same number everywhere so the paper has one rule: 3 seeds in the pilot, then 5 for every cell of the final sweeps, as the proposal says. Start small and add seeds only where the pilot shows it matters, under a rule fixed in advance (for example: add seeds to a cell when the intervals of two neighbouring cells overlap), and give any two cells that are compared the same number. Report the final number per cell. The pilot's spread then tells us whether 5 is enough.

**Update 2026-11-10.** The sign-value and damage sweeps ran with 3 seeds first (87 runs), then seeds 4 and 5 were added for every cell (66 runs, no selection by interval, because a run costs only about 18 minutes), so every cell has 5 seeds. The clean cell stayed at 3 seeds.

**Where the number 3 comes from.** It is not from the proposal or from the papers. The proposal says five seeds per cell for the Core sweep, and it lists "calibrate severity levels and seed count" as a Week 10 task. Luo 2021 reports the best of five random runs per setting. We use 3 in the pilot only to keep the cost down. The price is a wide interval: the 95% interval is about 2.5 standard deviations either side with 3 seeds, 1.2 with 5 and 0.7 with 10. With a spread of 0.06 that is plus or minus 0.15, 0.07 and 0.04. So the pilot can show large effects like the cliff, but not small differences.

## Open decisions for the team

1. Which protocol defines "zero corruption" for Ugaritic–Hebrew: small file only, or train small and test on the full file?
2. Scoring conventions. Currently: only words with a gold cognate are scored; words erased by damage count as misses; words removed by subsampling are not scored; a hit means any gold cognate.
3. Report NeuroDecipher's oracle cognate count, or follow Tamburini and remove it?
4. Non-neural baseline: use CSA\_OptMatcher, or reimplement Berg-Kirkpatrick and Klein?
5. Move the segmentation and relatedness axes to Tier 2 on Gothic?
6. Cap damage so very short words are not erased (affects the uniform versus contiguous comparison)?

Added 2026-11-14. These are questions, not decisions; the recommendation after each is Claude's and the team has not agreed to it.

7. **Gothic running text: what is scored.** Decided: lemma-only tokens (5,099 tokens, 455 types) for the segmentation curve, all tokens (20,363, of which only 25% are written as their lemma) as a harder secondary result. The lemma-only subset favors forms that look like dictionary forms (such as nominative singular). A stem version only if stems are run under item 8.
8. **One representation across language pairs.** Decided: lemma for all sweeps, threshold A@1 at least 0.10, no stemmer (see the 2026-11-14 and 2026-11-15 decisions above). Closed.
9. **Noise by language pair.** Decided: four versions, each with the full sweep. Cost: a full grid is about 50 GPU-hours (the 153 sweep runs at about 20 minutes each, our estimate), so all four versions on all axes is about 200.
10. **The same protocol for Gothic.** Decided 2026-11-15 (see above). Built.
11. **What the size axis thins.** Decided: both. Word list (built): lost-side word types of the training file, uniformly at random. Running text (Gothic only): the training files and the Gothic sweep (80 grid rows) are built (PR 16, PR 18), not run. Measured on our Gothic text, keeping 50, 25, 10 and 5% of the sentences keeps about 66, 42, 22 and 13% of the word types, and 70, 48, 27 and 17% of the scored types. Built with random sentences, 5 thinning seeds per level. The Ugaritic–Hebrew size cells under D27 are in the D27 grid (word-list thinning only; Ugaritic has no treebank).
12. **Latin on the relatedness ladder.** Decided: dropped (see the 2026-11-14 decisions above; measurement in `gothic-dataset/out/latin_shrink.md`). To state in the final report.
13. **Segmentation method** (Colin's research; the Ugaritic running-text curve is part of the same question): NeuroDecipher cannot read unbroken text and Luo 2021's code is not released. Options: keep the stand-in; segment first and then run NeuroDecipher on the guessed words, on Gothic text; corrupt word boundaries at graded rates and run NeuroDecipher on the result; get the code from the authors.
14. **What is rerun under D27**, and whether the 153 small-file runs stay as a secondary protocol. Decided 2026-11-15 (D39): only D27-protocol results are reported; the 153 sweep runs are not. Gothic axes and segmentation need no rerun (no separate full file; no NeuroDecipher run).
15. **Ceiling in the report:** D9 is marked superseded by D27 in `docs/DECISIONS.md`; the ceiling is the zero-corruption run under D27 (the clean-cell check passed on 2026-11-15, D40). Whether the old-protocol reproduction is mentioned is open (see the 2026-11-15 bullet on what the report presents).
16. **Relatedness and the Finnish control under D27.** Decided 2026-11-15: build them under the same protocol (see above). Built.

## Next steps

- [x] Run the sign-value and damage sweeps with 3 seeds, then seeds 4 and 5 (done 2026-11-09 and 11-10, 153 runs)
- [x] Merge PR 13 (seeds 4 and 5 results, figures and summary) and PR 12 in the team repo (done 2026-11-10)
- [ ] Finish the progress report (due 2026-11-13; printed copies 11/11): trim the Progress Report page to 1 to 2 ACL pages, fill in contribution rows, assemble the PDF, submit on Gradescope
- [x] Clean-cell check of the full-file path on PACE (done 2026-11-15, passed; D40)
- [x] Run the zero-corruption runs (20 tasks, plus 5 reference tasks); done 2026-11-16 (D41)
- [x] Check the Gothic gold by hand (Vivek, done 2026-11-18; D45): 2.2% of the 866 scored pairs wrong, under the 10% threshold, so no rebuild and the runs stand
- [ ] Run the 595 remaining grid rows (D27 sweep, Gothic size, relatedness; Gothic noisy deferred, D43), split by seed among the four of us (D42; `harness-prototype/docs/RUNNING.md` section 11): each person `team_runs.py submit`, then `push_results.sh`
- [ ] Rerun the sign-value, damage and size sweeps under D27 for the four versions (PR 18, 700 grid rows, one block of 185 at a time, seeds 1 to 3 first), after the clean-cell check and the zero-corruption runs
- [ ] Run the relatedness sweep and the Finnish control (PR 18, 40 grid rows, seeds 1 to 3 first) after the clean-cell check of the full-file path
- [ ] Run size, relatedness on Gothic and the Finnish control with NeuroDecipher (the old 24 runs are superseded; see the grids of 2026-11-15 above), then calibrate severity levels
- [ ] Optional: finer damage levels around the cliff (for example 12.5% contiguous marked), a convergence-rate analysis
- [x] Build the Gothic running text and the noisy relatedness files (done 2026-11-14, PR 16)
- [ ] A real segmentation result with a method that reads unbroken text (Luo 2021 model on Gothic running text, or the LLM arm)
- [ ] Send the PACE package-version file (`pip freeze`) back to be committed
- [ ] Clean up the old manual setup on PACE
- [x] Run 5 seeds of the unmodified published config and record the spread (done 2026-10-23 via a Slurm array)
- [ ] Get the exact Slurm GPU settings for ICE from a running session, then write job arrays for the real sweeps
- [ ] Team meeting: settle the open decisions above
- [ ] Add teammates as collaborators on the repo and have each set up their own PACE key
- [ ] Split the work: Gothic data build, baseline adapter, LLM arm design
- [ ] Archive the [kaikki.org](http://kaikki.org) Gothic and Proto-Germanic files (about 110 MB) and check they include descendants
- [ ] Implement the paper-protocol evaluation (train 10%, test full)
- [ ] Build the sweep driver, aggregation and degradation curves
- [ ] Delete the old 939 MB Mac virtual environment

## Team assignments

Decided in the Oct 23 discussion. To be confirmed at the team meeting. Update 2026-11-10: Ting Ya ran all five seeds of the sign-value and damage sweeps herself, so no sweep runs are needed from Colin or Soham. For the progress report, Vivek assembles and trims the draft, each member fills in their own contribution row, and printing (11/11) and Gradescope submission (11/13) are unassigned.

- **Colin:** build the test framework on top of the existing harness in the repo (sweep runner, per-run results format, scoring, aggregation and graphs), and assign each member batches of the sweep to run. The framework stays method-agnostic: a method reads a corrupted run directory and writes ranked predictions, so Gothic data, the non-neural baseline and the LLM arm plug in without changing it.
- **Ting Ya:** build the Gothic dataset (Gothic–Old Norse, plus Old English and Proto-Germanic if feasible, a Gothic running-text corpus, and wordlists for the relatedness axis).
- **Vivek (2026-11-14):** the 50-pair Gothic gold check, the LLM arm and the non-neural baseline.
- **Colin (2026-11-14, reported by Ting Ya):** researching the segmentation method.
- **Reproduction:** done for the released protocol (see Findings), so it does not need repeating. Still open: the paper's train-small, test-full evaluation (owner to be decided).

## Conclusions (to date)

No final conclusions yet. Provisional ones:

- The Ugaritic–Hebrew data and the Luo 2019 code are usable and run fast enough on PACE for the planned sweeps.
- The Luo 2019 ceiling is established under the released protocol (flow True mean 0.681, mle mean 0.642; published 0.659 is inside the range). Under the paper's train-small, test-full protocol it is still open.
- Tier 2 depends on data we have to build ourselves and on a baseline we do not yet have.
- Luo 2021's code is not required by the proposal as written.
- With 5 seeds on Ugaritic–Hebrew, NeuroDecipher shows a cliff under damage (lost between 10 and 15% for contiguous marked damage) while the edit-distance reference declines gradually, and it is hurt much more by merging signs (many-to-one) than by splitting them (one-to-many). Marking the lacunae is worth about 0.4 A@1 at 10% contiguous damage. These are results for one dataset and one neural method.

## Child pages

- [Progress report](progress-report.md)
- [Gothic dataset build log](gothic-build-log.md)
- [Meeting note: Gothic dataset build](gothic-meeting-note.md)
