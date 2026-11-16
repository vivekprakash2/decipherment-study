# Progress report draft (due 2026-11-13)

Draft text for the report, in the guideline's format: 1 to 2 pages in the ACL template, added to the proposal and the literature review. It covers the plan up to Week 9 plus the Week 10 pilot. The results of the 153-run sign-value and damage sweeps (5 seeds per cell) are in Report 3. The checklist for the report (format, scope, assignments, timeline) is below this draft. The decisions behind the plan changes are in the team repo as `docs/DECISIONS.md` (D1 to D26); its section 1 is the full table of differences from the proposal, and Report 4 below lists them for the report.

> Exported from Notion on 2026-11-14 (last edited 2026-11-10). The markdown is now the source of truth. Figures are in `harness-prototype/results/figures/`. Reply threads from the Notion comments were not exported.

## Report 1. Progress update and adherence to plan

The proposal planned Weeks 6 to 9 as data, harness, axes, reproduction and controls, then a pilot sweep in Week 10. We have the data, the harness, all five corruption types and one reproduced method. The pilot sweep ran on one axis (damage), and the sign-value and damage sweeps on Ugaritic–Hebrew (153 runs, 5 seeds per cell) have now finished, together with the segmentation sweep (Report 3). Size, relatedness on Gothic and the Finnish control come next.

| Week | Planned (proposal Table 2) | Status | Where we stand |
| --- | --- | --- | --- |
| 6 | Data, environment, one published method run unmodified | Done | Ugaritic–Hebrew prepared. Gothic–Old Norse rebuilt (Luo 2021's Gothic data was never released). PACE-ICE environment working. Luo 2019 reproduced with 5 seeds |
| 7 | Harness with sign values and segmentation; scorer; scoring convention | Mostly done | Harness, sign values, scorer (A@1, A@10, MRR, chance floor) and the scoring convention are done. Segmentation was built later, on Ugaritic running text. It runs only with a stand-in method, because NeuroDecipher cannot read unbroken text |
| 8 | Damage, relatedness, corpus size; relatedness ordering | Mostly done | Damage and corpus size done. Relatedness runs by swapping the known-language file; files built for Old Norse, Old English and Proto-Germanic on 717 shared Gothic words. Latin dropped (Report 4) |
| 9 | Reproduce baselines at zero corruption; chance floor; Finnish control | Mostly done | Luo 2019 reproduced and the chance floor is in the scorer. The Finnish control is built and not yet run with NeuroDecipher. Only the neural method is reproduced; the non-neural baseline belongs to Tier 2 (Week 12) |
| 10 | Pilot one full axis sweep; calibrate levels and seeds; freeze the design | Pilot done, design not frozen | Damage pilot ran (15 runs, 3 seeds, 95% intervals). The sign-value and damage sweeps finished on 2026-11-09 (87 runs, seeds 1 to 3) and 2026-11-10 (66 more runs, seeds 4 and 5): 153 runs in all (Report 3). The rest of the all-axes grid (size, relatedness on Gothic, the Finnish control: 24 runs) is built and moves after 11/11. Levels are calibrated after the sweeps |

## Report 2. Method description

**Setup.** We take language pairs that are already fully read, corrupt the lost-language side along one of five axes at a time (the proposal's Table 1 groups relatedness and size in one row; we count them separately), and measure how far each method degrades. Gold cognates are known at every severity, so evaluation is exact. Every corruption is applied to the data before any method-specific step, so it means the same thing to every method. A method that cannot accept a corrupted input fails at that severity.

**Harness (prototype, 49 tests).** A run folder holds the corrupted data and the answer key. The corruptions are: sign values (a bijective relabelling as the control, many-to-one and one-to-many merges of signs); damage (uniform, contiguous and edge deletion, lacunae marked or unmarked); corpus size (a random fraction of word types); relatedness (the known-language file is swapped); and segmentation (a fraction of the spaces between words is kept, on running text). The scorer reports A@1, A@10 and MRR against a chance floor. Only words with a gold cognate are scored; a word erased by damage counts as a miss; a hit is any gold cognate. We score the ranking by the model's own likelihood and not Luo's flow ranking, because the flow ranking solves an assignment over the answer key. NeuroDecipher is told the number of surviving cognate words, as published; we state this as a limitation.

**Methods so far.** NeuroDecipher (Luo et al., 2019), unmodified, with its published schedule. An edit-distance reference that needs no training; it is a stand-in, not the proposal's non-neural baseline. For unbroken text, an edit-distance span matcher (spans of 2 to 8 letters).

**Data.**

- Ugaritic–Hebrew (Luo 2019 release): the small file has 221 scored Ugaritic words against 4,103 Hebrew candidates. The full file has 2,182 distinct Ugaritic words with a cognate. "Zero corruption" means train and score on the small file.
- Gothic–Old Norse, rebuilt from UD Gothic-PROIEL lemmas and Wiktionary descendant trees ([kaikki.org](http://kaikki.org)): lemma and stem versions, noisy and noiseless. The sweeps use the noiseless lemma file (866 pairs). The gold was built automatically and has not been checked by hand yet.
- Relatedness files: Old Norse, Old English and Proto-Germanic on the same 717 Gothic words, one cognate each.
- Finnish control (the unrelated language): the 717 Gothic words are paired at random with 717 Finnish lemmas from UD Finnish-TDT, after removing Germanic loans. There is no gold, so the expected score is chance.
- Ugaritic running text from the Copenhagen Ugaritic Corpus (CC BY-NC 4.0), matched to the cognate file: 7,465 lines in 334 tablet columns, 27,060 words, 11,409 scored words.

**Difficulties and how we handle them.**

- Luo 2021's Gothic data was never released, so we rebuilt it. The noisy Gothic file sits at chance for NeuroDecipher, so the Gothic sweeps use the noiseless file and each curve is compared with its own zero-corruption score.
- The Ugaritic–Hebrew file is a word list, so it has no word boundaries to remove. We found running Ugaritic text that matches the cognate list and built segmentation on it.
- NeuroDecipher cannot read unbroken text. We report it as failing once words merge and use a stand-in method for the curve.
- The released code targets PyTorch 1.3. We run it on PACE-ICE with `torch==1.12.1+cu113` and two small patches.

## Report 3. Experimental results and analysis

**Reproduction of Luo et al. (2019), unmodified Ugaritic–Hebrew config, 5 seeds, top-1 on the 221 words.** Leak-free ranking 0.642 (sd 0.058); flow ranking 0.681 (sd 0.071); published 0.659. The published figure is inside the 95% interval of the five-seed mean for both rankings, so the result is reproduced within seed variation. We have not run the paper's other protocol (train on the small file, score on the full file).

**Gothic pilot, NeuroDecipher, no corruption, mean of 3 seeds (A@1 / A@10).**

| File | NeuroDecipher | Edit-distance reference |
| --- | --- | --- |
| Lemma, noisy | 0.065 / 0.184 | 0.156 / 0.388 |
| Stem, noisy | 0.050 / 0.185 | 0.181 / 0.416 |
| Lemma, noiseless | 0.529 / 0.648 | 0.264 / 0.566 |
| Stem, noiseless | 0.398 / 0.583 | 0.283 / 0.565 |

The pair is learnable when the file is noiseless. The unpaired words make the noisy file too hard (plain edit distance beats NeuroDecipher). Lemma beats stem in our pilot, which tests our rough rule-based stemmers, not stemming in general.

**Damage pilot, Ugaritic–Hebrew small file, contiguous damage with lacunae marked, 3 seeds (mean, sd). Chance A@10 is 0.0034.**

| Damage | NeuroDecipher A@1 | NeuroDecipher A@10 | Edit distance A@1 | Edit distance A@10 |
| --- | --- | --- | --- | --- |
| none | 0.636 (0.038) | 0.808 (0.007) | 0.679 | 0.891 |
| 10% | 0.421 (0.020) | 0.633 (0.040) | 0.591 (0.015) | 0.816 (0.023) |
| 20% | 0.056 (0.030) | 0.178 (0.060) | 0.520 (0.009) | 0.744 (0.007) |
| 30% | 0.008 (0.007) | 0.048 (0.030) | 0.419 (0.016) | 0.682 (0.010) |
| 50% | 0.006 (0.005) | 0.032 (0.018) | 0.208 (0.016) | 0.540 (0.005) |

**Damage sweep, Ugaritic–Hebrew small file, 5 seeds: A@1, as mean ± 95% interval for NeuroDecipher / mean for the edit-distance reference.** Six variants (pattern, lacunae marked or not) at 10, 20, 30 and 50%. Chance A@10 is 0.0034. Every cell has 5 seeds (for contiguous marked, the 3 pilot seeds plus seeds 4 and 5); the clean score has 3 seeds. Contiguous marked at 5% and 15% is in the repo's summary tables (0.449 ± 0.102 and 0.132 ± 0.143).

| Variant | 10% | 20% | 30% | 50% |
| --- | --- | --- | --- | --- |
| Contiguous, marked | 0.428 ± 0.023 / 0.597 | 0.062 ± 0.041 / 0.519 | 0.008 ± 0.010 / 0.429 | 0.005 ± 0.005 / 0.205 |
| Contiguous, unmarked | 0.024 ± 0.028 / 0.443 | 0.005 ± 0.004 / 0.204 | 0.004 ± 0.005 / 0.072 | 0.003 ± 0.003 / 0.017 |
| Uniform, marked | 0.426 ± 0.103 / 0.609 | 0.130 ± 0.102 / 0.505 | 0.048 ± 0.036 / 0.414 | 0.012 ± 0.012 / 0.247 |
| Uniform, unmarked | 0.158 ± 0.126 / 0.481 | 0.005 ± 0.009 / 0.304 | 0.001 ± 0.003 / 0.185 | 0.005 ± 0.008 / 0.059 |
| Edge, marked | 0.225 ± 0.158 / 0.595 | 0.051 ± 0.065 / 0.507 | 0.025 ± 0.008 / 0.414 | 0.005 ± 0.007 / 0.224 |
| Edge, unmarked | 0.137 ± 0.176 / 0.443 | 0.006 ± 0.009 / 0.202 | 0.005 ± 0.008 / 0.075 | 0.001 ± 0.003 / 0.015 |

![damage_a1_5seeds.png](../harness-prototype/results/figures/damage_a1.png)

Figure 1: A@1 against the share of characters deleted, one line per variant (colour = pattern; solid = lacunae marked, dashed = unmarked). Bars are 95% intervals over 5 seeds (3 for the clean point).

- With the lacunae marked, NeuroDecipher falls from 0.64 clean to 0.43 at 10% (contiguous 0.428, uniform 0.426; edge 0.225) and is near chance by 30 to 50%. The edit-distance reference declines gradually (A@1 0.60 to 0.61 at 10%, 0.21 to 0.25 at 50%) and is above NeuroDecipher at every level.
- Marking the lacunae matters. At 10% contiguous damage NeuroDecipher scores 0.428 ± 0.023 marked and 0.024 ± 0.028 unmarked (all 5 seeds find the alignment when marked, none when unmarked). Uniform damage shows the same effect (0.426 ± 0.103 against 0.158 ± 0.126; 5 of 5 seeds against 2 of 5, and the intervals do not overlap). Edge damage shows no difference we can establish (0.225 ± 0.158 against 0.137 ± 0.176). The edit-distance reference loses more when unmarked for every pattern (contiguous at 10%: 0.60 to 0.44).
- With the lacunae marked at 10%, contiguous and uniform damage are not distinguishable (0.428 and 0.426). Edge damage is lower (0.225 ± 0.158; 3 of 5 seeds find the alignment) and its interval only just separates from the contiguous one, so we call it suggestive. NeuroDecipher either finds the alignment or does not, so the intervals are widest at the cliff. For contiguous marked damage the cliff lies between 10% (0.428, 5 of 5 seeds) and 15% (0.132, 1 of 5 seeds).
- This is the cliff-versus-gradual difference the proposal asks about. Caveats: one dataset and 5 seeds (the clean score has 3), so the intervals are still wide at the cliff, and the differences between 20%, 30% and 50% are not distinguishable. The cause of the cliff is not investigated: training may fail to find the alignment, not lose information gradually. The realized damage rate is slightly below the nominal one at small rates (0.089 for 10% uniform).
- The clean NeuroDecipher score matches the reproduction, so the pipeline is consistent.

**Segmentation, edit-distance span matcher on Ugaritic running text, 3 seeds (A@1 / A@10).** Fraction of spaces kept: 100% 0.677 / 0.860; 75% 0.660 / 0.851; 50% 0.645 / 0.842; 25% 0.627 / 0.832; 0% 0.610 / 0.821; 0% with line breaks removed 0.585 / 0.810. The stand-in method declines gently. This shows that the pipeline works; it says nothing yet about NeuroDecipher or Luo et al. (2021)'s model. The matcher uses spelling only and needs no word boundaries, so its gentle decline is a floor for how much the axis can matter, not a result for a decipherment method. NeuroDecipher cannot take unbroken text, so under the proposal's rule it fails at every level below 100%. A real segmentation result needs a method that reads unbroken text (Report 4).

![segmentation.png](../harness-prototype/results/figures/segmentation.png)

Figure 2: edit-distance span matcher on Ugaritic running text against the fraction of spaces kept (circles); squares are the level that also removes line breaks. Dotted line: chance A@10. The bars are 95% intervals over 3 seeds and are almost zero because the matcher is deterministic.

**Sign values, Ugaritic–Hebrew, NeuroDecipher, 5 seeds: A@1 ± 95% interval / A@10, by share of signs changed.**

| Mapping | 25% | 50% | 75% |
| --- | --- | --- | --- |
| Many-to-one | 0.499 ± 0.086 / 0.702 | 0.206 ± 0.183 / 0.390 | 0.088 ± 0.112 / 0.259 |
| One-to-many | 0.625 ± 0.093 / 0.774 | 0.553 ± 0.099 / 0.767 | 0.417 ± 0.196 / 0.637 |

Bijective control (every sign relabelled one-to-one): 0.636 ± 0.040 / 0.808. Clean (3 seeds): 0.636 / 0.808.

![sign_values_a1_5seeds.png](../harness-prototype/results/figures/sign_values_a1.png)

Figure 3: NeuroDecipher A@1 against the share of signs changed; the dash-dot line is the bijective control. Bars are 95% intervals over 5 seeds.

- A bijective relabelling costs nothing (0.636 against 0.636), so only merging or splitting signs can hurt.
- Many-to-one falls steeply (0.499, 0.206, 0.088). One-to-many holds close to the control to 50% (0.625, 0.553) and falls at 75% (0.417). Many-to-one is harder than one-to-many at 50% and 75% (the intervals do not overlap, the 75% pair only just) and not distinguishable at 25%. Seeds still split at the cliff: at 50% many-to-one, 2 of 5 seeds find the alignment; at 75% one-to-many, 4 of 5.
- The edit-distance reference is left out. Relabelling removes the letters it matches, so it scores A@1 0.000 and A@10 0.036 in every cell, whatever the mapping. That is a property of the reference, not of the corruption.

**Not yet run:** size, relatedness on Gothic and the Finnish control (24 runs, built).

**Run counts.** The sign-value and damage sweeps cover 33 cells with 5 seeds each: 153 sweep runs (87 in seeds 1 to 3, 66 in seeds 4 and 5), plus 12 earlier damage-pilot runs for the four contiguous-marked cells at 10, 20, 30 and 50%. The clean cell has 3 seeds.

## Report 4. Next steps and changes to the milestones

**Next steps.**

1. Run size, relatedness on Gothic and the Finnish control (24 runs), then calibrate the severity levels and fix the cell list. Seeds 4 and 5 are done for every sign-value and damage cell; the cliff cells (contiguous marked 15%, edge at 10%, uniform at 10 to 20%, many-to-one 50%, one-to-many 75%) still have wide intervals, so finer levels around the cliff (for example 12.5% for contiguous marked) are the next candidate.
2. Core sweep: sign values, segmentation, damage and size on Ugaritic–Hebrew, about 20 cells at 5 seeds (about 100 runs).
3. Check 50 Gothic gold pairs by hand and build the Ugaritic pairs-only control file. Use both Gothic files (noisy and noiseless) as a comparison of two noise levels. Score every axis on the full Ugaritic file while keeping the 10% training file (the paper's protocol; needs a new scoring path in the adapter, then a rerun).
4. A real segmentation result, with a method that reads unbroken text: Luo et al. (2021)'s model on Gothic running text (UD Gothic-PROIEL) with our known-language lists, if its code can be made to run, or the LLM arm.
5. Tier 2: non-neural baseline (Week 12) and the relatedness ladder on Gothic. Tier 3: LLM arm and memorization probe.

**Changes to the milestones, with reasons.**

- Relatedness runs on Gothic only, not Ugaritic–Hebrew. The proposal's ladder is for Gothic, and we found no cognate data for Aramaic, Arabic or Akkadian and no Proto-Semitic file in Wiktionary.
- The ladder is Old Norse, Old English, Proto-Germanic and Finnish. Latin is dropped: it needs a further download, and the common Gothic set across four languages would shrink by an amount we cannot know in advance. Proto-Germanic is added as the closest rung; it is a reconstructed ancestor, not a sibling.
- Segmentation follows Luo et al. (2021)'s graded whitespace ratio (100, 75, 50, 25, 0% of spaces kept) plus a level without line breaks, instead of the proposal's two steps.
- Segmentation is run with a stand-in method. The proposal's rule is that a method that cannot accept the corrupted input fails at that severity, so NeuroDecipher, which reads word lists, fails once spaces are removed and gives no curve. We added an edit-distance span matcher on Ugaritic running text (data the proposal does not mention) so that the axis produces a curve and the pipeline is tested. It is our addition and not a result for a decipherment method; a real segmentation result is next step 4.
- Damage has two levels the proposal does not list: 5% and 15% for contiguous marked damage, added around the cliff the pilot found (the proposal's levels are 10, 20, 30 and 50%).
- Sign-value levels (25, 50, 75% of the signs) are our choice; the proposal gives none.
- "Zero corruption" for Ugaritic–Hebrew is the small file (Luo 2019's released config). The paper's protocol (train small, test full) is not run.
- The Gothic data is rebuilt, because Luo 2021's data was not released.
- Five seeds per cell in the sweeps (seeds 1 to 3, then 4 and 5 for every cell); three in the pilot. The clean cell has 3 seeds.
- The progress report moved from 28 November to 13 November, so it covers Weeks 6 to 9 plus the pilot.

## Report 5. Contributions

| Member | Contribution |
| --- | --- |
| Ting Ya Chang (Letitia) | Luo 2019 reproduction; corruption harness prototype and scorer; Gothic–Old Norse dataset; relatedness files and Finnish control; Ugaritic running text and the segmentation axis; damage pilot, all-axes pilot grid and the 153-run sign-value and damage sweeps (5 seeds); design decisions |
| Colin H Vu | To be filled in |
| Vivek Prakash | To be filled in |
| Soham Pradhan | To be filled in |

---

# Report checklist: format, scope, assignments and timeline

## Format (from the guideline)

- **Length and template:** 1 to 2 pages in the ACL template, added to the earlier documents. The submitted PDF is the proposal, plus the literature review, plus these 1 to 2 pages. Template changes break the rules.
- **Submission:** one person submits on Gradescope and adds all members.
- **Deadline:** 11/13, 11:59 PM EST (confirmed). Printed copies in class on 11/11.
- **Sections:** (1) Progress update and adherence to plan: what we planned, what we did, where we stand. (2) Method description: methods, dataset analysis, experiments so far, difficulties and how we handle them. (3) Experimental results and analysis: initial results with tables or plots, and what they mean. (4) Next steps: concrete steps to the next checkpoint, and any change to the milestones with the reason. (5) Contribution table (optional if the work is equal).
- **Grading (5 points):** progress 1, method description 1.5, results and analysis 1.5, next steps 1.

## Scope before 11/11

- **Must:** the sign-value and damage sweeps on Ugaritic–Hebrew (153 runs, 5 seeds), the segmentation sweep (stand-in method, done), and the report with the plan-versus-reality account, the reproduction, the Gothic dataset and its pilot, the sweep figures and the next steps.
- **Should:** seeds 4 and 5 for the sign-value and damage cells (done 2026-11-10, all cells); the result of the 50-pair Gothic gold check, if it is done (the report says the gold is not hand-checked yet).
- **Not before 11/11:** size, relatedness on Gothic and the Finnish control (24 runs, built); the full Core sweep at 5 seeds; the non-neural baseline; the LLM arm; Gothic running text; the Ugaritic pairs-only control.

## Assignments

| Task | Owner | State |
|---|---|---|
| Smoke test (6 tasks), then post the commit to use in the group chat | Ting-Ya | Passed 2026-11-09 (six tasks, V100) |
| Seed 1 of every cell (29 runs, array `9-29:3,42-107:3`) | Ting-Ya | Done 2026-11-09 (29 of 29, V100) |
| Seed 2 of every cell (29 runs, array `10-29:3,43-107:3`) | Ting-Ya | Done 2026-11-09 (29 of 29, V100); no runs needed from Colin |
| Seed 3 of every cell (29 runs, array `11-29:3,44-107:3`) | Ting-Ya | Done 2026-11-09 (29 of 29, V100); no runs needed from Soham |
| Collect results (`scripts/collect_results.py`), check them (`scripts/sweep_status.py`), summarize and make the figures (`scripts/plot_sweep.py`) | Ting-Ya | Done 2026-11-09 for seeds 1 to 3 (87 results merged); seeds 4 and 5 (66 results) done 2026-11-10, in pull request 13 of the team repo, tables and figures remade |
| Report 1 and 2: progress update and method description | Vivek |  |
| Report 3: results and analysis, with the figures | Vivek | Sweep tables and figures are in the draft (Report 3, updated to 5 seeds on 2026-11-10); check and edit |
| Report 4 and 5: next steps and contribution table | Vivek | Each member fills in their own contribution row |
| 50-pair Gothic gold check (all 50 rows, about 2 to 3 hours, after the draft is assembled; reports back to Ting-Ya; file in `gothic-dataset/out/spotcheck/`) |  | Optional for the draft |
| Assemble the PDF (proposal, literature review, new pages) and print copies for 11/11 |  | Unassigned |
| Gradescope submission |  | Unassigned |

## Timeline

- **Mon 11/9:** smoke test passed; seeds 1 to 3 of the sign-value and damage sweeps (87 runs) run and collected.
- **Tue 11/10:** seeds 4 and 5 (66 runs) run and added; Report 3 updated to 5 seeds; report sections drafted.
- **Wed 11/11:** results collected, figures made, full draft assembled and printed for class.
- **Fri 11/13:** final report submitted.
