# Design decisions for the corruption study

Written 2026-11-09 by Letitia, for the whole team. These are the decisions needed to freeze the experimental design, with the reasoning behind each. If you disagree with one, comment on the pull request that adds this file, before the sweep results are produced: a changed decision invalidates the runs that depend on it.

Each decision is labelled with its basis:

- **Proposal**: it follows the project proposal or a paper it cites.
- **Data**: the data we have forces it, and it is the best we can do.
- **Judgment**: our own reasoned choice, where the proposal is silent.

## 1. Differences from the proposal (to state in the progress report)

| # | What the proposal says | What we do | Why |
|---|---|---|---|
| 1 | Relatedness is one of the four Core axes on Ugaritic–Hebrew | Relatedness runs on Gothic only. Core on Ugaritic–Hebrew is sign values, segmentation, damage and size | The proposal's ladder (Old Norse, Old English, Latin, unrelated) is for Gothic. We found no ready cognate data for Aramaic, Arabic or Akkadian, and Wiktionary has no Proto-Semitic extract, so the method we used for Gothic does not carry over (D16) |
| 2 | Ladder: Old Norse, Old English, Latin, unrelated | Old Norse, Old English, Proto-Germanic, Finnish | Latin needs one more download, and the common Gothic set across four languages would shrink by an amount we cannot know in advance (D25) |
| 3 | Segmentation: remove spaces, then all line and punctuation divisions | Luo et al. (2021)'s graded whitespace ratio (100, 75, 50, 25, 0% of spaces kept), plus one level that also removes line breaks | Finer levels, comparable to Luo 2021's published numbers; the last level is the proposal's second step (D23) |
| 4 | Sign values: no levels given | The bijective control plus many-to-one and one-to-many mappings at 25, 50, 75% of the signs | Our choice; the proposal does not specify levels (D21) |
| 5 | Zero corruption: not specified for Ugaritic | Train and score on the small file, as in Luo et al. (2019)'s released config | The ceiling we reproduced is for that protocol. The paper's own protocol (train small, test on the full file) has not been run (D9) |
| 6 | Gothic data "released with Luo et al. (2021)" | We rebuilt Gothic–Old Norse from Wiktionary and UD Gothic-PROIEL | The Gothic data was never released (D1, D4) |
| 7 | Five seeds per cell | Five seeds in the final sweeps; three in the pilot | Three keeps the pilot cheap (D10) |

## 2. The decisions

| # | Decision | Answer | Reasoning | Basis |
|---|---|---|---|---|
| D1 | Which Gothic file do the sweeps use? | The noiseless lemma file (866 pairs) | The noisy file sits near the floor (A@1 0.065), so there is nothing left to degrade. The noiseless file starts at 0.53 with a small seed spread (sd 0.008 to 0.018) | Data |
| D2 | Noiseless Gothic next to noisy Ugaritic | Compare each pair's curve against its own zero-corruption score, and add one matched control: Ugaritic with only its 221 true pairs, on one or two axes | The proposal reports each method against its own ceiling, and the question is the shape of the decline, not the absolute score. The control removes the noise difference for the cases we run. We state the remaining pair-and-noise difference as a limitation | Proposal |
| D3 | Improving noisy Gothic | The report says the Gothic runs use the noiseless file. Improving noisy Gothic is a side experiment, reported only if it finishes (intermediate-noise file first) | We have no evidence that any option lifts it to a usable level | Judgment |
| D4 | Stem-level files | Do not run them; keep the files | In our pilot lemma beat stem (A@1 0.529 against 0.398), but that tests our rough rule-based stemmers, not stemming in general. Luo 2021 matches stems because his Gothic side is inflected running text; ours is a list of dictionary forms on both sides | Data |
| D5 | Minimum word length | 3 letters | At 4 we would keep 762 pairs instead of 866. Luo's 4 applies to stems, which are shorter than lemmas, so no lemma cutoff matches his exactly. At 3 we drop only two-letter function words | Judgment |
| D6 | Check the gold | Check 50 Gothic words by hand, about 12 each, using `gothic-dataset/out/got-common.spotcheck.tsv`. Mark `correct (y/n)` for each row after looking up the word on Wiktionary: a pair is wrong if a listed form is a loan or is not from the same root. If more than about 10% are wrong, tighten the filters (for example direct inheritance only) | The Gothic cognates were built automatically. The proposal's claim that evaluation is exact depends on the gold being right. Needed before we quote final Gothic numbers, not for the progress report | Judgment |
| D7 | Relatedness files, Gothic running text | Relatedness files for Old Norse, Old English and Proto-Germanic are built on 717 shared Gothic words, and so is the Finnish control. Gothic running text and Latin come after the report, if at all | Neither is needed for the report | Data |
| D8 | Merge the first two pull requests | Done (2026-11-09) | | Judgment |
| D9 | What "zero corruption" means for Ugaritic–Hebrew | Train and score on the small file (Luo 2019's released config) | The proposal requires a verified ceiling, the published figure reproduced at zero corruption. Our reproduction (5 seeds, top-1 0.642 leak-free, 0.681 with Luo's flow ranking) is on this protocol, and the published 0.659 is inside the seed variation. The paper's other protocol (train small, test full) is not run; we state that | Proposal |
| D10 | Seeds per cell | Three in the pilot, five for every cell of the final sweeps; extra seeds only by a rule written down beforehand | The proposal says five per cell. Luo 2021 reports the best of five runs. Berg-Kirkpatrick and Klein (2013) found that restart count alone moves results, so we hold it fixed across levels. Three seeds give a 95% interval about 2.5 standard deviations wide on each side | Proposal |
| D11 | Pilot sweep | Damage on Ugaritic–Hebrew (done: 15 runs, 3 seeds), then the all-axes grid | The proposal's Week 10 is a pilot sweep and calibration | Proposal |
| D12 | What the report says about the plan | Section 1 above | The guideline asks us to indicate any change to the milestones, with the reason | Proposal |
| D13 | Lemmas or stems across axes | One representation per curve. Every word-list axis uses lemmas. Stems only if we use running text, as its own dataset with its own starting point | Mixing representations inside one comparison makes curves differ for two reasons at once | Data |
| D14 | Segmentation in Core | Keep it in Core, on Ugaritic running text from the Copenhagen Ugaritic Corpus (CC BY-NC 4.0). Also run it on Gothic in Tier 2 if running text is built | The proposal puts four axes in Core. The corpus matches our cognate file: 7,465 lines, 11,409 scored words. The proposal accepts that a method may fail at a severity | Proposal |
| D15 | Unrelated control language | Finnish only (Germanic loans excluded) | The proposal names Finnish, and we found no better option. Finnish has old Germanic loanwords, so we remove them | Proposal |
| D16 | Relatedness on Ugaritic–Hebrew | Gothic only | See section 1, row 1. Revisit only if a data source turns up | Data |
| D17 | Scoring conventions | Only words with a gold cognate are scored. Words erased by damage count as misses. Words removed by subsampling are not scored. A hit means any gold cognate | This is how the published P@10 is computed. Counting erased words as misses keeps severities comparable. The proposal asks us to fix this convention | Proposal |
| D18 | Which ranking is scored | The model's own likelihood (`mle`), not the flow ranking | The flow ranking solves an assignment over the words that have a cognate, which is the answer key, so it leaks labels. Both rankings are inside the published range in our reproduction, and we report both for the reproduction | Judgment |
| D19 | The cognate count NeuroDecipher is told | Keep it as published (the number of scored words that survive corruption); state it as a limitation | Needed to reproduce the published ceiling, and it is the same for every cell | Proposal |
| D20 | Cap damage for short words? | No cap; report the share of words erased in each cell | A cap changes the manipulation, and the proposal has none. For example, uniform unmarked damage at 50% erases 8.8% of Ugaritic words | Proposal |
| D21 | Severity levels | Damage 10, 20, 30, 50% and size 50, 25, 10, 5% (the proposal's Table 1). Add 5% and 15% damage around the cliff. Sign values and segmentation as in section 1, rows 3 and 4 | In the damage pilot NeuroDecipher falls from A@1 0.42 at 10% to 0.06 at 20% and is near chance from 30%, so levels around the cliff carry the information. The all-axes pilot runs all six damage variants at the proposal's four levels so the variants can be compared at the same levels. The proposal lists calibrating levels as a Week 10 task, so the final list of about 20 cells for the Core sweep (100 runs at 5 seeds) is fixed after the pilot | Proposal and judgment |
| D22 | Sweep framework | Use the prototype's pipeline, grid and summarizer as the working framework. If someone has a working framework, we compare the two and keep one | The prototype already ran 15 runs end to end, and the 111-run grid is ready. Waiting would only cost time | Judgment |
| D23 | Segmentation protocol | Luo 2021's levels plus one level without line breaks. Built and run with an edit-distance span matcher as a stand-in, because NeuroDecipher cannot read unbroken text. Report NeuroDecipher as failing once words merge. Add a front-end for it only if time allows | The proposal says a method unable to accept a corrupted input fails at that severity. A front-end would measure the segmenter and NeuroDecipher together, so it must be the same for every method that needs one | Proposal |
| D24 | Pilot first, or straight to the full sweep? | Treat the all-axes run as the first stage of the final sweep: smoke test, the grid at 3 seeds, then seeds 4 and 5 where the intervals need them. Rerun a cell only if the design changes | Seeds are independent, so the pilot runs are seeds 1 to 3 of the final sweep. D9 and D17 to D21 are frozen before the grid, because changing them invalidates the runs | Judgment |
| D25 | Relatedness ladder without Latin | Old Norse, Old English, Proto-Germanic, Finnish. State Latin as a discrepancy and Proto-Germanic as an addition. Optional after the report: the Proto-Indo-European extract (12.6 MB), to see how many Gothic words survive | The common Gothic set would shrink by an amount we cannot know in advance, and every file would need rebuilding. By subgrouping Old Norse and Old English are equally distant from Gothic, so the proposal's order between them is not supported. Proto-Germanic is a reconstructed ancestor, not a sibling; Luo 2021 found it much easier than Old Norse, so it is a defensible closest rung. Without Latin there is no intermediate Indo-European, non-Germanic step | Data |

## 3. Open items

- Run the all-axes grid on PACE: a five-run smoke test first (tasks 0, 12, 39, 51, 108), then the 111 runs. See `harness-prototype/docs/PACE.md`.
- The 50-pair gold check (D6).
- The Ugaritic pairs-only control file (D2).
- The non-neural baseline and the LLM arm have no owner and no code yet. They start after the progress report.
